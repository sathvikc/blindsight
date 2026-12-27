"""Explicit main-IFD selection, not a general TIFF parser or a page renderer.

Bound the classic directory prefix before opening with Pillow. A private
in-memory copy only redirects the first-IFD and selected next-IFD pointers.
The existing decoder still owns all sample decoding and orientation.
"""
from __future__ import annotations

from io import BytesIO
import os
import stat
import struct
import warnings
from PIL import Image

MAX_PAGE_INDEX = 511
MAX_PAGE_SOURCE_BYTES = 32 * 1024 * 1024
MAX_PAGE_PIXELS = 16_000_000
MAX_IFD_ENTRIES = 512
MAX_TOTAL_ENTRIES = 32_768
MAX_TAG_BYTES = 8 * 1024 * 1024
MAX_ASCII_TAG_BYTES = 4096
MAX_STRIPS = 4096
MAX_TOTAL_STRIPS = 65_536
# Baseline strip-based monochrome, RGB and unassociated alpha. No nested
# IFDs, private tags, tiles, ICC, opaque application payloads or thumbnails.
_TAG_TYPES = {
    254:{4},256:{3,4},257:{3,4},258:{3},259:{3},262:{3},266:{3},
    270:{2},271:{2},272:{2},273:{3,4},274:{3},277:{3},278:{3,4},279:{3,4},
    282:{5},283:{5},284:{3},285:{2},293:{4},296:{3},297:{3},305:{2},306:{2},
    315:{2},317:{3},318:{5},319:{5},338:{3},339:{3},33432:{2},
}
_TYPE_BYTES = {2:1,3:2,4:4,5:8}

def validate_page_index(value, frame_index=0, coordinate_frame="native", color_mode="decoded"):
    if value is None:
        return
    if type(value) is not int or not 0 <= value <= MAX_PAGE_INDEX:
        raise ValueError(f"page_index must be an integer from 0 to {MAX_PAGE_INDEX}")
    if frame_index or coordinate_frame != "native" or color_mode != "decoded":
        raise ValueError("TIFF page selection requires native decoded coordinates and no later animation frame")

def _overlap(a,b):
    return a[0] < b[1] and b[0] < a[1]

def _main_directory(raw: bytearray, index: int):
    size=len(raw)
    if size < 8 or raw[:2] not in (b"II",b"MM"):
        raise ValueError("page selection requires a classic TIFF header")
    endian="<" if raw[:2] == b"II" else ">"
    magic, offset=struct.unpack_from(endian+"HI",raw,2)
    if magic != 42:
        raise ValueError("page selection requires classic TIFF, not BigTIFF")
    seen=set()
    # Every checked main IFD table, out-of-line value and strip must be
    # disjoint, even across pages. Inline values stay inside their IFD.
    # The supported subset does not permit shared data ranges.
    checked_ranges=[(0,8)]
    count_total=data_total=strip_total=0
    for step in range(index+1):
        if offset == 0:
            raise ValueError("page_index is outside the main TIFF directory chain")
        if offset in seen or offset < 8 or offset % 2 or offset+2 > size:
            raise ValueError("invalid or cyclic TIFF main directory offset")
        seen.add(offset)
        n=struct.unpack_from(endian+"H",raw,offset)[0]
        count_total += n
        end=offset+2+12*n
        if not 1 <= n <= MAX_IFD_ENTRIES or count_total > MAX_TOTAL_ENTRIES or end+4 > size:
            raise ValueError("TIFF main directory exceeds table bounds")
        directory=(offset,end+4)
        checked_ranges.append(directory)
        tags={}
        payloads=[]
        previous=-1
        for pos in range(offset+2,end,12):
            tag,kind,count=struct.unpack_from(endian+"HHI",raw,pos)
            if tag<=previous or kind not in _TAG_TYPES.get(tag,()) or count<1:
                raise ValueError("unsupported, unordered or duplicate TIFF tag")
            previous=tag
            length=count*_TYPE_BYTES[kind]
            if kind==2 and length>MAX_ASCII_TAG_BYTES:
                raise ValueError("TIFF ASCII metadata cap exceeded")
            data_total+=length
            if data_total>MAX_TAG_BYTES or length>MAX_TAG_BYTES:
                raise ValueError("TIFF tag payload cap exceeded")
            at=pos+8 if length<=4 else struct.unpack_from(endian+"I",raw,pos+8)[0]
            if length>4:
                if at<8 or at%2 or at+length>size or _overlap((at,at+length),(offset,end+4)):
                    raise ValueError("TIFF tag payload outside supported bounds")
                payloads.append((at,at+length))
                checked_ranges.append((at,at+length))
            tags[tag]=(kind,count,at)

        def values(tag, default=None, cap=MAX_STRIPS):
            if tag not in tags:
                if default is None: raise ValueError(f"required TIFF tag {tag} missing")
                return default
            kind,count,at=tags[tag]
            if kind not in (3,4) or count>cap:
                raise ValueError(f"unsupported TIFF tag {tag} array")
            return struct.unpack_from(endian+str(count)+("H" if kind==3 else "I"),raw,at)

        def scalar(tag, default=None):
            v=values(tag,None if default is None else (default,),cap=1)
            return v[0]

        w,h=scalar(256),scalar(257)
        if w<1 or h<1 or w*h>MAX_PAGE_PIXELS:
            raise ValueError("TIFF page pixel cap exceeded")
        subfile=scalar(254,0)
        orientation=scalar(274,1)
        if subfile not in (0,2) or orientation not in range(1,9) or scalar(284,1)!=1:
            raise ValueError("unsupported TIFF page layout or orientation")
        samples=scalar(277,1)
        if samples not in (1,3,4):
            raise ValueError("unsupported TIFF samples per pixel")
        bits=values(258,(1,),cap=4)
        photo=scalar(262)
        compression=scalar(259,1)
        fill=scalar(266,1)
        extra=values(338,(),cap=1)
        sample_format=values(339,(1,)*samples,cap=4) if samples in (1,3,4) else ()
        if (len(bits)!=samples or sample_format!=(1,)*samples or fill!=1
                or not ((samples==1 and photo in (0,1) and bits in ((1,),(8,)) and not extra)
                        or (samples==3 and photo==2 and bits==(8,8,8) and not extra)
                        or (samples==4 and photo==2 and bits==(8,8,8,8) and extra==(2,)))):
            raise ValueError("unsupported TIFF sample layout")
        if compression not in (1,4,5,8,32946,32773) or (compression==4 and (samples!=1 or bits!=(1,))):
            raise ValueError("unsupported TIFF page compression")
        if 293 in tags and (compression!=4 or scalar(293)!=0):
            raise ValueError("unsupported TIFF Group 4 options")
        predictor=scalar(317,1)
        if predictor not in (1,2) or (predictor==2 and (bits[0]!=8 or compression not in (5,8,32946))):
            raise ValueError("unsupported TIFF predictor")
        rows=scalar(278,h)
        if rows<1:raise ValueError("invalid TIFF strip height")
        strips=values(273);lengths=values(279)
        needed=(h+rows-1)//rows
        strip_total += needed
        if not 1 <= needed <= MAX_STRIPS or strip_total>MAX_TOTAL_STRIPS or len(strips)!=needed or len(lengths)!=needed:
            raise ValueError("unsupported TIFF strip count")
        spans=[]
        row_bytes=(w*sum(bits)+7)//8
        for j,(at,length) in enumerate(zip(strips,lengths)):
            span=(at,at+length)
            if (at<8 or length<1 or span[1]>size
                    or _overlap(span,(offset,end+4))
                    or (compression==1 and length!=row_bytes*min(rows,h-j*rows))):
                raise ValueError("TIFF strip outside supported bounds")
            # TIFF 6.0 section 11 requires the 24-bit T.6 EOFB marker
            # followed only by zero bits to the byte boundary. Pillow/libtiff
            # can otherwise silently return pixels for a one-byte strip.
            # Check selected G4 strips only; this is not a full fax decoder.
            if step==index and compression==4:
                tail=int.from_bytes(raw[max(at,span[1]-4):span[1]],"big")
                if not any(24+pad<=8*length and
                           tail&((1<<(24+pad))-1)==0x001001<<pad for pad in range(8)):
                    raise ValueError("selected TIFF Group 4 strip lacks EOFB terminator")
            spans.append(span)
            checked_ranges.append(span)
        following=struct.unpack_from(endian+"I",raw,end)[0]
        if following and (following in seen or following<8 or following%2 or following+2>size
                          or any(_overlap((following,following+2),p) for p in [directory,*payloads,*spans])):
            raise ValueError("invalid or cyclic TIFF next-directory offset")
        if step==index:
            # A single bounded sort covers all checked pages (rather than
            # comparing every strip with every other interval). Adjacent
            # nonoverlapping half-open ranges imply global disjointness.
            checked_ranges.sort()
            if any(_overlap(a,b) for a,b in zip(checked_ranges,checked_ranges[1:])):
                raise ValueError("overlapping TIFF checked-prefix directory, tag payload or strip ranges")
            if following and any(_overlap((following,following+2),p) for p in checked_ranges):
                raise ValueError("TIFF next-directory pointer overlaps a checked-prefix range")
            # Redirect only these pointers after all checked payloads,
            # directory tables and strips are known not to overlap them.
            struct.pack_into(endian+"I",raw,4,offset)
            struct.pack_into(endian+"I",raw,end,0)
            return (w,h),orientation,274 in tags, bool(following), ("RGBA" if samples==4 else "RGB" if samples==3 else "1" if bits==(1,) else "L")
        offset=following
    raise AssertionError("unreachable")

def open_tiff_page(path, index):
    """Return a decoder limited to the selected classic main IFD and its scope."""
    validate_page_index(index)
    info=os.stat(path)
    if not stat.S_ISREG(info.st_mode) or info.st_size>MAX_PAGE_SOURCE_BYTES:
        raise ValueError("TIFF page source requires a bounded regular file")
    with open(path,"rb") as stream:
        raw=bytearray(stream.read(MAX_PAGE_SOURCE_BYTES+1))
    if len(raw)>MAX_PAGE_SOURCE_BYTES:
        raise ValueError("TIFF page source byte cap exceeded")
    encoded,orientation,has_orientation,following,mode=_main_directory(raw,index)
    scope={"format":"TIFF","ifd_index":index,"next_ifd_present":following,
           "coordinate_frame":"page-local-decoder-normalized"}
    image=None
    try:
        with warnings.catch_warnings(record=True) as recorded:
            warnings.simplefilter("always")
            image=Image.open(BytesIO(raw))
            if (image.format!="TIFF" or image.tell()!=0 or image.is_animated
                    or image.mode!=mode or (image.tag_v2.get(256),image.tag_v2.get(257))!=encoded
                    or image.tag_v2.get(274)!=(orientation if has_orientation else None)):
                raise ValueError("selected TIFF directory disagrees with decoder")
        if recorded:
            raise ValueError("selected TIFF decoder reported a warning")
        return image,scope,encoded,orientation if has_orientation else None,mode
    except Exception:
        if image is not None:image.close()
        raise
