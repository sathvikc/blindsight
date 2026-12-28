"""Check one wheel's Python, CLI and stdio MCP results without installing anything."""
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, features
from blindsight import extract
from blindsight.context import load_context
from blindsight.mcp_server import _extract_from_source


def request(command, cwd, *, stdin=None):
    return subprocess.run([sys.executable, "-I", "-m", *command], cwd=cwd, input=stdin,
                          text=True, capture_output=True, timeout=30)


def check(path, *, tagged, mode, crop, truth, has_lcms):
    source = str(path)
    options = dict(modules=["stats", "colors"], color_mode=mode)
    arguments = dict(source=source, format="json", **options)
    name = "describe_image"
    if crop:
        name = "inspect_region"
        source = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
        arguments.update(source=source, x0=.25, y0=0, x1=.75, y1=.5)
    packet = dict(jsonrpc="2.0", id=1, method="tools/call",
                  params=dict(name=name, arguments=arguments))
    mcp = request(["blindsight.mcp_server"], path.parent, stdin=json.dumps(packet) + "\n")
    assert mcp.returncode == 0, mcp.stderr
    reply = json.loads(mcp.stdout)["result"]

    error = None
    if mode == "icc-srgb" and not tagged:
        error = "icc-srgb requires an embedded ICC profile"
    elif mode == "icc-srgb" and not has_lcms:
        error = "icc-srgb requires Pillow ImageCms with LittleCMS"
    try:
        measured = (_extract_from_source(str(path), crop=(.25, 0, .75, .5), **options)
                    if crop else extract(str(path), **options)).to_json()
    except (ValueError, OSError) as exc:
        assert error is not None and str(exc) == error, str(exc)
    else:
        assert error is None
        assert not reply["isError"]
        assert json.loads(reply["content"][0]["text"])["modules"] == measured["modules"]
        if crop:
            assert measured["region"]["box_pixels"] == [6, 0, 18, 8]
            channels = measured["modules"]["stats"]["data"]["channels"]
            np.testing.assert_allclose([channels[c]["mean"] for c in "rgb"],
                                       truth[:8, 6:18].mean(axis=(0, 1)), atol=.051)
        else:
            context = load_context(str(path), composite_alpha=True, color_mode=mode)
            try:
                np.testing.assert_array_equal(context.rgb, truth)
            finally:
                context.pil.close()
    if error:
        assert reply["isError"] and "structuredContent" not in reply
        assert error in reply["content"][0]["text"]

    # This CLI has no standalone crop option. Test overview only, not a simulated crop.
    if not crop:
        cli = request(["blindsight", str(path), "-m", "stats,colors", "-f", "json",
                       "--color-mode", mode], path.parent)
        if error:
            assert cli.returncode == 1 and not cli.stdout and "Traceback" not in cli.stderr
            assert error in cli.stderr
        else:
            assert cli.returncode == 0 and json.loads(cli.stdout)["modules"] == measured["modules"]
    return dict(profile="tagged" if tagged else "untagged", mode=mode,
                operation="crop" if crop else "overview", result=error or "exact")


def main():
    fixture = Path(__file__).resolve().parents[4] / "tests/fixtures/icc/tagged-rgb.png"
    x, y = np.meshgrid(np.arange(24), np.arange(16))
    truth = np.stack([x * 10, y * 16, (x * 23 + y * 9) % 256], axis=-1).astype(np.uint8)
    has_lcms = features.check("littlecms2")
    with tempfile.TemporaryDirectory() as folder:
        tagged = Path(folder, "tagged.png")
        plain = Path(folder, "untagged.png")
        shutil.copyfile(fixture, tagged)
        Image.fromarray(truth).save(plain)
        rows = [check(path, tagged=present, mode=mode, crop=crop, truth=truth, has_lcms=has_lcms)
                for path, present in [(tagged, True), (plain, False)]
                for mode in ["decoded", "icc-srgb"] for crop in [False, True]]
    print(json.dumps(dict(littlecms=has_lcms, outcomes=rows), indent=2))


if __name__ == "__main__":
    main()
