"""Replay the additional cross-format diagnostic controls using repository fixtures."""
import argparse
import json
from pathlib import Path
import runpy
import struct
import subprocess
import zlib

from PIL import Image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("old_python", type=Path)
    parser.add_argument("new_python", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    repo = args.repo.resolve()
    ifd = runpy.run_path(str(repo / "tests/test_display_ifd0.py"))
    png = runpy.run_path(str(repo / "tests/test_display_png_exif.py"))
    for fmt in ("JPEG", "TIFF"):
        d = work / f"bad-{fmt.lower()}"
        d.mkdir(exist_ok=True)
        entries = [(3, 1, 6), (3, 1, 8)]
        if fmt == "TIFF":
            p, _ = ifd["raw_tiff"](d, "<", entries)
        else:
            p = ifd["embedded"](d, fmt, "<", entries)
        p.replace(d / "source.png")
    for name, variant, code in (("invalid-tag", "early", 9), ("no-exif", "no-exif", 6)):
        d = work / name
        d.mkdir(exist_ok=True)
        png["_file"](d, variant, code)
    d = work / "duplicate-alpha"
    d.mkdir(exist_ok=True)
    chunk = png["_chunk"]
    head = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", 16, 16, 8, 0, 0, 0, 0))
    key = chunk(b"tRNS", struct.pack(">H", 1))
    data = chunk(b"IDAT", zlib.compress((b"\0" + b"\1" * 16) * 16))
    (d / "source.png").write_bytes(head + key + key + data + chunk(b"IEND", b""))
    d = work / "unsupported-gif"
    d.mkdir(exist_ok=True)
    Image.new("RGB", (16, 16), "white").save(d / "source.png", format="GIF")
    pythons = (args.old_python.absolute(), args.new_python.absolute())

    def cli(python, source, crop, extra=()):
        argv = [str(python), "-m", "blindsight", source, "-m", "stats", "-f", "json",
                "--coordinate-frame", "display", *extra]
        if crop:
            argv += ["--crop", "0", "0", "1", "1"]
        response = subprocess.run(argv, cwd=work, text=True, capture_output=True)
        assert response.returncode == 1 and not response.stdout
        return response.stderr.strip()

    def mcp(python, source, crop):
        req = dict(jsonrpc="2.0", id=1, method="tools/call",
                   params=dict(name="inspect_region" if crop else "describe_image",
                               arguments=dict(source=source, modules=["stats"], format="json",
                                              coordinate_frame="display",
                                              **({"x0": 0, "y0": 0, "x1": 1, "y1": 1} if crop else {}))))
        r = subprocess.run([str(python), "-m", "blindsight.mcp_server"], cwd=work,
                           input=json.dumps(req) + "\n", text=True, capture_output=True, check=True)
        result = json.loads(r.stdout)["result"]
        assert result["isError"] and "structuredContent" not in result
        return result["content"][0]["text"]

    rows = []
    for name in ("bad-jpeg", "bad-tiff", "invalid-tag", "duplicate-alpha", "unsupported-gif"):
        for crop in (False, True):
            source = f"{name}/source.png"
            result = []
            for python in pythons:
                error = cli(python, source, crop)
                assert error == mcp(python, source, crop)
                result.append(error)
            before, after = result
            if name in ("duplicate-alpha", "unsupported-gif"):
                assert before == after and "decoder-native pixels" not in after
            else:
                assert ("decoder-native pixels" in after) == (name != "bad-tiff")
                assert "[display_coordinates:" in after
            rows.append(dict(case=name, crop=crop, before=before, after=after))
    before, after = [cli(python, "no-exif/source.png", False, ("--color-mode", "icc-srgb"))
                     for python in pythons]
    assert before == after and "decoder-native pixels" not in after
    rows.append(dict(case="missing-icc", before=before, after=after))
    (work / "additional.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(len(rows), "additional controls verified")


if __name__ == "__main__":
    main()
