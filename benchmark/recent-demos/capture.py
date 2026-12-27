"""Run before/after wheels in disposable folders; render two PNG readbacks.

Inputs are local paths to installed Python interpreters and the exact NASA TIFF.
No network, model, browser, or changes to library runtime are involved.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT = Path("/usr/share/fonts/truetype/dejavu")
W = 720
BG, PANEL, INK, MUTED, LINE = "#101923", "#1b2a38", "#f1f5f9", "#a9bdcd", "#385063"
BEFORE, AFTER = "#f6ba81", "#8ae3bd"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def font(size, face="Sans"):
    return ImageFont.truetype(str(FONT / f"DejaVu{face}.ttf"), size)


def write(draw, pos, value, size=22, color=INK, face="Sans"):
    draw.text(pos, value, font=font(size, face), fill=color)


def card(draw, box):
    draw.rounded_rectangle(box, radius=16, fill=PANEL, outline=LINE, width=2)


def top(title, subtitle, height):
    image = Image.new("RGB", (W, height), BG)
    d = ImageDraw.Draw(image)
    write(d, (28, 25), title, 34, INK, "Sans-Bold")
    write(d, (28, 72), subtitle, 21, MUTED)
    return image, d


def terminal(draw, stdout, x, y, width, size=24):
    """Wrap only for the visual layout; keep original stdout in receipts."""
    mono = font(size, "SansMono")
    chars = int(width / mono.getlength("M"))
    for line in stdout.splitlines():
        color = INK
        if line.startswith("TypeError:"):
            color = BEFORE
        elif line.startswith(("JSON serialization: OK", '{"source"')):
            color = AFTER
        for segment in textwrap.wrap(line, width=chars, replace_whitespace=False,
                                     drop_whitespace=True, break_long_words=False,
                                     break_on_hyphens=False) or [""]:
            assert mono.getlength(segment) <= width, segment
            write(draw, (x, y), segment, size, color, "SansMono")
            y += size + 9
    return y


def render_tiff(captures, output):
    image, d = top("16-bit TIFF: gray levels restored", "Measured pixels from the same NASA TIFF", 780)
    # Equal-size previews side by side. Nearest-neighbor retains original
    # individual RGB8 samples; no contrast adjustment or color conversion.
    for k, x, caption, color in [("tiff-before", 28, "Before", BEFORE), ("tiff-after", 376, "After", AFTER)]:
        rec = captures[k]
        write(d, (x, 120), caption, 25, color, "Sans-Bold")
        im = rec["preview"]
        d.rounded_rectangle((x - 1, 159, x + 317, 319), radius=4, outline=LINE, width=2)
        image.paste(im, (x, 160))
        write(d, (x, 330), "RGB8 proxy", 20, MUTED)
    for k, y, caption, color in [("tiff-before", 374, "Before", BEFORE), ("tiff-after", 558, "After", AFTER)]:
        card(d, (28, y, 692, y + 170))
        write(d, (44, y + 12), caption + "  |  $ python tiff_demo.py", 21, color, "SansMono")
        end = terminal(d, captures[k]["stdout"], 44, y + 42, 630, 22)
        assert end <= y + 170
    write(d, (28, 742), "Numeric sample proxy, not a scientific elevation rendering.", 17, MUTED)
    image.save(output / "tiff-before-after.png", optimize=True)


def render_path(captures, output):
    image, d = top("Path objects now serialize", "Actual Python output from isolated installs", 780)
    for k, y, h, caption, color in [("path-before", 117, 300, "Before", BEFORE), ("path-after", 433, 300, "After", AFTER)]:
        card(d, (28, y, 692, y+h))
        write(d, (44, y+14), caption + "  |  $ python path_demo.py", 22, color, "SansMono")
        end=terminal(d, captures[k]["stdout"], 44, y+52, 630, 24)
        assert end <= y+h+5, (k,end,y+h)
    write(d, (28, 747), "Full descriptor serialized; selected-page path read once.", 18, MUTED)
    image.save(output / "path-before-after.png", optimize=True)


def capture(args):
    source = args.tiff.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    cases = [
        ("tiff-before", args.old_tiff.absolute(), "tiff_demo.py", "0.32.1"),
        ("tiff-after", args.current.absolute(), "tiff_demo.py", "0.32.4"),
        ("path-before", args.old_path.absolute(), "path_demo.py", "0.32.2"),
        ("path-after", args.current.absolute(), "path_demo.py", "0.32.4"),
    ]
    records = {}
    with tempfile.TemporaryDirectory(prefix="blindsight-demo-") as tmp:
        for label, interpreter, script, version in cases:
            folder = Path(tmp) / label
            folder.mkdir()
            if label.startswith("tiff"):
                shutil.copyfile(source, folder / "ldem_4_uint.tif")
            else:
                shutil.copyfile(HERE.parents[1] / "examples/indexed-color/simple.png", folder / "sample.png")
            result = subprocess.run([str(interpreter), str(HERE / script)], cwd=folder,
                                    capture_output=True, text=True, check=True, timeout=30,
                                    env={**os.environ, "OMP_THREAD_LIMIT": "1"})
            assert result.stdout.startswith(f"Blindsight {version}\n")
            assert not result.stderr, result.stderr
            row = {"command": f"python {script}", "stdout": result.stdout, "stderr": result.stderr,
                   "version": version}
            if (folder / "descriptor.json").exists():
                row["descriptor"] = json.loads((folder / "descriptor.json").read_text())
            if label.startswith("tiff"):
                measured = folder / "measured.png"
                with Image.open(measured) as im:
                    row["rgb_sha256"] = sha(im.tobytes())
                    row["preview"] = im.resize((316, 158), Image.Resampling.NEAREST)
                    row["preview_rgb_sha256"] = sha(row["preview"].tobytes())
            records[label] = row
        assert records["tiff-before"]["rgb_sha256"] == "28f91e132843ba2f714e634f8103d5c9acb57b662f3b648efe540c3a1ddecf50"
        assert records["tiff-after"]["rgb_sha256"] == "dcf6a41b1cf4e65d2ca93fb3432295de40625fad20e5e6b5939f0eaac168c917"
        assert records["path-before"]["stdout"].endswith("Path lookups: 2\n")
        assert records["path-after"]["stdout"].endswith("Path lookups: 1\n")
        assert records["path-after"]["descriptor"]["source"] == "sample.png"
        render_tiff(records, out)
        render_path(records, out)
        for row in records.values():
            row.pop("preview", None)
    receipt = {"source_sha256": sha(source.read_bytes()),
               "sample_sha256": sha((HERE.parents[1] / "examples/indexed-color/simple.png").read_bytes()),
               "captures": records,
               "png": {f.name: {"sha256": sha(f.read_bytes()), "bytes": f.stat().st_size}
                       for f in (out/"tiff-before-after.png", out/"path-before-after.png")}}
    (out / "capture.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt["png"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("old-tiff", "old-path", "current", "tiff", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    capture(parser.parse_args())
