"""Measure salient appearance differences after conservative image location."""
from __future__ import annotations

import math
import os
from os import PathLike

import numpy as np

from .animation import frame_notice
from .image_relation import _load_working_image, _locate_loaded, _pixel_agreement, cv2

# Independent of location's acceptance thresholds. Compare blur-filtered
# RGB with a one-working-pixel positional tolerance in both directions.
_BLUR_SIGMA = 1.2
_LOCAL_RADIUS = 1
_CORE_THRESHOLD = 19.0
_GROW_THRESHOLD = 11.0
_MIN_AREA_FRACTION = .0015
_MIN_PIXELS = 64
_MIN_CORE_FRACTION = .30
_MAX_REGIONS = 32
_MIN_CHECKED_FRACTION = .93
_MAX_EXCLUDED_FRACTION = .075  # do not allow whole-image disagreement
_MAX_EXCLUDED_REGIONS = 8
_EXCLUSION_MARGIN = 4       # encompass strict pixel-check blur halo


def _working_matrix(location, qshape, rshape):
    """Normalized image-edge affine to working pixel-center coordinates."""
    h,w=qshape; rh,rw=rshape
    n=np.asarray(location["query_to_reference"],np.float64)
    a=np.diag([rw,rh])@n[:,:2]@np.diag([1/w,1/h])
    return np.column_stack((a,n[:,2]*[rw,rh]-.5+a@[.5,.5]))


def _near_difference(a,b):
    """Best local color agreement, without inventing a displacement field."""
    h,w=a.shape[:2]
    radius=_LOCAL_RADIUS
    padded=cv2.copyMakeBorder(b,radius,radius,radius,radius,cv2.BORDER_REPLICATE)
    best=np.full((h,w),np.inf,dtype=np.float32)
    for y in range(2*radius+1):
        for x in range(2*radius+1):
            error=np.abs(a-padded[y:y+h,x:x+w]).mean(axis=2)
            np.minimum(best,error,out=best)
    return best


def _residual(query, reference, M):
    h,w=query.shape[:2];rh,rw=reference.shape[:2]
    aligned=cv2.warpAffine(reference,M,(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    valid=cv2.warpAffine(np.ones((rh,rw),np.uint8),M,(w,h),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP)
    # Interpolation/blur/local-neighborhood pixels touching unchecked areas
    # cannot support a difference claim.
    margin=math.ceil(3*_BLUR_SIGMA)+_LOCAL_RADIUS+1
    valid=cv2.erode(valid,np.ones((2*margin+1,2*margin+1),np.uint8),
                    borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
    usable=float(valid.sum()/max(1,(w-2*margin)*(h-2*margin)))
    if not valid.any() or usable<_MIN_CHECKED_FRACTION:
        return None,"insufficient_checked_overlap"
    a=cv2.GaussianBlur(query,(0,0),_BLUR_SIGMA).astype(np.float32)
    b=cv2.GaussianBlur(aligned,(0,0),_BLUR_SIGMA).astype(np.float32)
    error=np.maximum(_near_difference(a,b),_near_difference(b,a))
    weak=(error>=_GROW_THRESHOLD)&valid
    strong=(error>=_CORE_THRESHOLD)&valid
    n,labels,stats,_=cv2.connectedComponentsWithStats(weak.astype(np.uint8),connectivity=8)
    min_area=max(_MIN_PIXELS,math.ceil(_MIN_AREA_FRACTION*w*h))
    regions=[]
    # Count core support by label in one pass rather than scanning the raster
    # for each speckle. Only local surviving boxes require masked statistics.
    counts=np.bincount(labels[strong],minlength=n)
    eligible=[i for i in range(1,n)
              if int(stats[i,cv2.CC_STAT_AREA])>=min_area
              and counts[i]>=int(stats[i,cv2.CC_STAT_AREA])*_MIN_CORE_FRACTION]
    eligible.sort(key=lambda i:(-int(stats[i,cv2.CC_STAT_AREA]),int(stats[i,0]),int(stats[i,1]),
                                int(stats[i,0]+stats[i,2]),int(stats[i,1]+stats[i,3])))
    # Output cap also caps per-component work on overlapping bounding boxes.
    for i in eligible[:_MAX_REGIONS]:
        x,y,ww,hh,area=map(int,stats[i])
        view=np.s_[y:y+hh,x:x+ww]
        member=labels[view]==i
        values=error[view][member]
        # Evidence is a deterministic actual sampled working pixel, not an
        # inferred object or a claim every pixel inside the box differs.
        local=np.where(member,error[view],-1)
        sy,sx=np.unravel_index(int(local.argmax()),local.shape)
        atx,aty=x+int(sx),y+int(sy)
        regions.append({"bbox_px":[x,y,x+ww,y+hh],
                        "sampled_pixels":area,"core_pixels":int(counts[i]),
                        "mean_local_rgb_residual":round(float(values.mean()),5),
                        "max_local_rgb_residual":round(float(values.max()),5),
                        "witness":{"query":[round((atx+.5)/w,8),round((aty+.5)/h,8)],
                                   "local_rgb_residual":round(float(error[aty,atx]),5),
                                   "query_smoothed_rgb":[int(v) for v in a[aty,atx]],
                                   "aligned_reference_smoothed_rgb":[int(v) for v in b[aty,atx]]}})
    regions.sort(key=lambda v:(-v["sampled_pixels"],v["bbox_px"]))
    return {"regions":regions,"region_count":len(eligible),
            "regions_truncated":len(eligible)>_MAX_REGIONS,
            "checked_query_fraction":round(float(valid.mean()),5),
            "minimum_region_pixels":min_area,
            "comparison_working_size":[w,h],
            "method":"symmetric_local_smoothed_rgb_residual"},None


def _comparison_pixel_check(matrix,query,reference):
    """Strict agreement first, or explicitly bounded measured-region exclusion."""
    pixels,reason=_pixel_agreement(matrix,query,reference)
    if pixels is not None:
        return {**pixels,"excluded_fraction":0.0,"excluded_regions":0},None
    if reason not in {"pixel_disagreement","localized_pixel_disagreement","edge_pixel_disagreement"}:
        return None,reason
    evidence,_=_residual(query,reference,matrix)
    if evidence is None or not 1<=evidence["region_count"]<=_MAX_EXCLUDED_REGIONS:
        return None,"no_bounded_local_change_explanation"
    h,w=query.shape[:2]
    exclusion=np.zeros((h,w),bool)
    for region in evidence["regions"]:
        x0,y0,x1,y1=region["bbox_px"]
        exclusion[max(0,y0-_EXCLUSION_MARGIN):min(h,y1+_EXCLUSION_MARGIN),
                  max(0,x0-_EXCLUSION_MARGIN):min(w,x1+_EXCLUSION_MARGIN)]=True
    fraction=float(exclusion.mean())
    if fraction>_MAX_EXCLUDED_FRACTION:
        return None,"local_change_exclusion_too_large"
    pixels,reason=_pixel_agreement(matrix,query,reference,exclusion=exclusion)
    if pixels is None:
        return None,reason
    return {**pixels,"excluded_fraction":fraction,"excluded_regions":evidence["region_count"]},None


def _measure(q,r,location):
    h,w=q.gray.shape
    M=_working_matrix(location,q.gray.shape,r.gray.shape)
    result,reason=_residual(q.rgb,r.rgb,M)
    if result is None:
        return None,reason
    nrm=np.asarray(location["query_to_reference"])
    regions=[]
    for region in result["regions"][:_MAX_REGIONS]:
        x0,y0,x1,y1=region["bbox_px"]
        bbox=[x0/w,y0/h,x1/w,y1/h]
        quad=np.array([[bbox[0],bbox[1]],[bbox[2],bbox[1]],[bbox[2],bbox[3]],[bbox[0],bbox[3]]])
        refquad=quad@nrm[:,:2].T+nrm[:,2]
        regions.append({"query_bbox":[round(v,8) for v in bbox],
                        "reference_quad":np.round(refquad,8).tolist(),
                        **{k:v for k,v in region.items() if k!="bbox_px"}})
    return {**result,"regions":regions},None


def compare_images(query: str | PathLike[str], reference: str | PathLike[str]) -> dict:
    """Report local appearance differences only after supported comparison positioning.

    Two existing local images, no EXIF transformation. No detected region is
    not evidence that the pixels are unchanged; small or subtle differences,
    unchecked borders, and location failures can hide differences.
    """
    if cv2 is None or not hasattr(cv2,"SIFT_create"):
        raise RuntimeError("image comparison requires OpenCV with SIFT")
    for name,path in (("query",query),("reference",reference)):
        if not os.path.isfile(path):
            raise ValueError(f"{name} must be an existing local image file")
    q=_load_working_image(query);r=_load_working_image(reference)
    location=_locate_loaded(q,r,pixel_check=_comparison_pixel_check,
                            method="sift_similarity_bounded_change_check")
    result={"status":"abstain","location":location}
    if location["status"]!="mapped":
        return {**result,"reason":"location_not_supported"}
    measured,reason=_measure(q,r,location)
    if measured is None:
        return {**result,"reason":reason}
    return {"status":"compared","location":location,**measured}


def render_changes(result: dict) -> str:
    lines=["=== ALIGNED IMAGE CHANGES ===",f"status: {result['status']}"]
    for name in ("query", "reference"):
        scope = result["location"].get(name + "_source_frame")
        if scope is not None:
            lines.append(name + " " + frame_notice(scope))
    if result["status"]!="compared":
        lines.append("reason: "+result["reason"])
        if result["location"]["status"]=="abstain":
            lines.append("location: "+result["location"]["reason"])
            if "exact_duplicate_boxes" in result["location"]:
                lines.append("Exact native reference RGB boxes (pixel edges): "+str(result["location"]["exact_duplicate_boxes"]))
        lines.append("No supported comparison; absence of differences is not established.")
    else:
        lines.append(f"checked query: {result['checked_query_fraction']:.1%}")
        pixels=result["location"]["evidence"]["pixels"]
        lines.append(f"alignment excluded {pixels['excluded_fraction']:.1%} of working area "
                     f"across {pixels['excluded_regions']} measured local regions; retained pixels checked")
        lines.append(f"salient local regions: {result['region_count']}")
        for i,region in enumerate(result["regions"],1):
            lines.append(f"{i}. query {region['query_bbox']}; reference quad {region['reference_quad']}; "
                         f"{region['sampled_pixels']} working pixels, local RGB residual {region['mean_local_rgb_residual']:.2f}")
        if result["regions_truncated"]:
            lines.append("Additional regions omitted by output cap.")
        lines.append("Measured appearance differences, not their cause or proof of unchanged content.")
    return "\n".join(lines)
