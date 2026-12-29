"""Compare installed 0.32.13 and 0.33.0 crop entrypoints on fixed public inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import fitz
from PIL import Image


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_inputs(work, nist_pdf, fda_pdf):
    assert sha(nist_pdf) == "3065da61873d90ba44564deea2940cd036d5f3d883105ffce0c8d3a8e80d3172"
    assert sha(fda_pdf) == "1147d7c86bb002cba7fb9352ca8e3402524d8fa0236916b7bf7e5dcdcf88bf9c"
    for pdf, page, prefix, scales in [(nist_pdf, 125, "nist", (2, 4)), (fda_pdf, 0, "fda", (2,))]:
        with fitz.open(pdf) as document:
            for scale in scales:
                document[page].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(
                    work / f"{prefix}-full-{scale}.png"
                )
    Image.new("RGB", (40, 30), "red").save(
        work / "frames.gif", save_all=True, append_images=[Image.new("RGB", (40, 30), "blue")],
        duration=[50, 70],
    )
    Image.new("RGB", (20, 25), "red").save(
        work / "pages.tif", save_all=True, append_images=[Image.new("RGB", (37, 33), "blue")]
    )


def compare_cases(work, repo, old, new):
    def run(python, module, args=(), stdin=None):
        return subprocess.run([str(python), "-m", module, *args], input=stdin, text=True,
                              cwd=work, capture_output=True, check=True).stdout

    def mcp(python, args, name):
        req = [
            dict(jsonrpc="2.0", id=1, method="initialize",
                 params=dict(protocolVersion="2025-06-18", capabilities={},
                             clientInfo=dict(name="crop parity research", version="1"))),
            dict(jsonrpc="2.0", id=2, method="tools/call", params=dict(name=name, arguments=args)),
        ]
        result = json.loads(run(python, "blindsight.mcp_server",
                                stdin="".join(json.dumps(q) + "\n" for q in req)).splitlines()[-1])["result"]
        assert not result["isError"], result
        assert json.loads(result["content"][0]["text"]) == result["structuredContent"]
        return result["structuredContent"]

    def api(python, source, box, modules, options):
        code = "import json,sys; from blindsight import extract; print(json.dumps(extract(**json.loads(sys.argv[1])).to_json()))"
        args = json.dumps(dict(path=source, crop=box, modules=modules, **options))
        return json.loads(subprocess.check_output([str(python), "-c", code, args], cwd=work, text=True))

    nist_box = (163 / 612, 555 / 792, 449 / 612, 635 / 792)
    fda_box = (280 / 612, 400 / 792, 580 / 612, 520 / 792)
    crop_box = (.1, .15, .75, .85)
    cases = [
        ("nist-2", "nist-full-2.png", nist_box, ["ocr", "control_marks"], {}),
        ("nist-4", "nist-full-4.png", nist_box, ["ocr", "control_marks"], {}),
        ("fda-2", "fda-full-2.png", fda_box, ["ocr", "control_marks"], {}),
        ("display", "blindsight/examples/display-coordinates/order-encoded.jpg", crop_box,
         ["stats", "colors", "ocr"], {"coordinate_frame": "display"}),
        ("icc", "blindsight/examples/icc-color/swapped.png", crop_box,
         ["colors", "stats"], {"color_mode": "icc-srgb"}),
        ("photo", "blindsight/examples/showcase/waterfall-master.jpg", crop_box,
         ["stats", "colors", "regions"], {}),
        ("frame", "frames.gif", crop_box, ["stats", "colors"], {"frame_index": 1}),
        ("page", "pages.tif", crop_box, ["stats", "colors"], {"page_index": 1}),
    ]
    # Matching lexical source labels are part of the comparison; present the
    # checked-out examples through a local symlink rather than altering them.
    link = work / "blindsight"
    if not link.exists():
        link.symlink_to(repo, target_is_directory=True)
    assert link.resolve() == repo.resolve()
    receipts = []
    for name, source, crop, modules, options in cases:
        args = dict(source=source, modules=modules, format="json", **options)
        coords = dict(zip(("x0", "y0", "x1", "y1"), crop))
        fulls = [mcp(p, args, "describe_image") for p in (old, new)]
        crops = [mcp(p, {**args, **coords}, "inspect_region") for p in (old, new)]
        assert fulls[0] == fulls[1] and crops[0] == crops[1], name
        observed = api(new, source, crop, modules, options)
        flags = [v for key, value in options.items() for v in ("--" + key.replace("_", "-"), str(value))]
        cli = json.loads(run(new, "blindsight", [source, "--crop", *map(str, crop),
                                                 "-m", ",".join(modules), "-f", "json", *flags]))
        assert observed == cli == crops[0], name
        ordinary = [json.loads(run(p, "blindsight", [source, "-m", ",".join(modules), "-f", "json", *flags]))
                    for p in (old, new)]
        assert ordinary[0] == ordinary[1] == fulls[0], name
        receipts.append(dict(
            case=name, source=source, source_sha256=sha(work / source), crop=list(crop),
            modules=modules, options=options, baseline_full_sha256=digest(fulls[0]),
            candidate_full_sha256=digest(fulls[1]), baseline_crop_sha256=digest(crops[0]),
            candidate_crop_sha256=digest(crops[1]), candidate_python_sha256=digest(observed),
            candidate_cli_sha256=digest(cli), region=observed["region"],
            source_orientation=observed.get("source_orientation"), source_page=observed.get("source_page"),
            source_frame=observed.get("source_frame"), color_view=observed.get("color_view"),
            crop_ocr=observed["modules"].get("ocr", {}).get("data", {}).get("text"),
            full_ocr_excerpt=fulls[0]["modules"].get("ocr", {}).get("data", {}).get("text", "")[-600:],
            control_marks=observed["modules"].get("control_marks", {}).get("data"),
        ))
        print(name, "exact", flush=True)
    return receipts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("repo", type=Path)
    parser.add_argument("nist_pdf", type=Path)
    parser.add_argument("fda_pdf", type=Path)
    parser.add_argument("old_python", type=Path)
    parser.add_argument("new_python", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    render_inputs(work, args.nist_pdf, args.fda_pdf)
    records = compare_cases(work, args.repo.resolve(), args.old_python.absolute(), args.new_python.absolute())
    (work / "receipt.json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
