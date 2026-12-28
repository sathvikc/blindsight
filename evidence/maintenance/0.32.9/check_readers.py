"""Compare four local reader setups, using installed MCP commands and generated images."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont


def run(exe, work, system_ocr):
    requests = [("capabilities", {}),
                ("describe_image", {"source": str(work / "grid.png"), "modules": ["stats", "ocr", "tables"], "format": "json"}),
                ("read_text", {"source": str(work / "grid.png")}),
                ("read_text", {"source": str(work / "blank.png")})]
    messages = []
    for n, (name, args) in enumerate(requests):
        messages.append(json.dumps({"jsonrpc": "2.0", "id": n + 1, "method": "tools/call",
                                    "params": {"name": name, "arguments": args}}))
    env = dict(os.environ)
    if not system_ocr:
        env["PATH"] = str(work / "empty-bin")
    outcome = subprocess.run([exe], cwd=work, text=True, input="\n".join(messages) + "\n",
                             capture_output=True, env=env, check=True, timeout=90)
    replies = [json.loads(line) for line in outcome.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2, 3, 4] and not any(r["result"]["isError"] for r in replies)
    return [r["result"]["content"][0]["text"] for r in replies]


def module_rows(cap):
    section = cap.split("modules:\n", 1)[1].split("\n\n", 1)[0]
    return {row.split()[0]: row.strip() for row in section.splitlines()}


def compare(old_base, new_base, old_ocr, new_ocr):
    rows = []
    with TemporaryDirectory() as d:
        work = Path(d)
        (work / "empty-bin").mkdir()
        im = Image.new("L", (400, 220), 255)
        im.save(work / "blank.png")
        draw = ImageDraw.Draw(im)
        for x in (30, 180, 330):
            draw.line((x, 25, x, 185), fill=0, width=2)
        for y in (25, 105, 185):
            draw.line((30, y, 330, y), fill=0, width=2)
        font = ImageFont.truetype("DejaVuSans.ttf", 26)
        for x, y, value in [(48, 48, "SUN"), (198, 48, "MOON"), (48, 128, "DAY"), (198, 128, "NIGHT")]:
            draw.text((x, y), value, fill=0, font=font)
        im.save(work / "grid.png")
        for wrapper, before, after in [("absent", old_base, new_base), ("installed", old_ocr, new_ocr)]:
            for system in [False, True]:
                old, new = [run(exe, work, system) for exe in (before, after)]
                assert old[1:] == new[1:], "Image extraction or text output changed"
                a, b = [module_rows(results[0]) for results in (old, new)]
                assert {k: v for k, v in a.items() if k not in {"ocr", "tables"}} == {k: v for k,v in b.items() if k not in {"ocr", "tables"}}
                assert "grid geometry" in b["tables"]
                data = json.loads(new[1])["modules"]
                table, = data["tables"]["data"]["tables"]
                assert data["stats"]["available"] and (table["rows"], table["cols"]) == (2, 2)
                if wrapper == "absent":
                    assert "blindsight[ocr]" in b["ocr"] and "needs the tesseract binary" in a["ocr"]
                elif not system:
                    assert "could not run the Tesseract executable" in b["ocr"]
                else:
                    assert "available" in b["ocr"] and a["ocr"] == b["ocr"]
                readable = wrapper == "installed" and system
                assert data["ocr"]["available"] is readable
                assert ("No text detected." in new[3]) is readable
                assert ("OCR unavailable:" in new[2]) is not readable
                if readable:
                    assert table["cells"] == [["SUN", "MOON"], ["DAY", "NIGHT"]]
                else:
                    assert table["cells"] is None and "cells: text unavailable" in new[2]
                rows.append({"python_wrapper":wrapper, "system_tesseract_reachable":system,
                             "old_ocr_status":a["ocr"].replace(str(work), "<scratch>"),
                             "new_ocr_status":b["ocr"], "new_table_status":b["tables"],
                             "grid_rows":table["rows"], "grid_columns":table["cols"], "cell_text":table["cells"],
                             "blank_result":"no text detected" if readable else "OCR unavailable",
                             "descriptor_and_both_read_text_outputs_unchanged":True})
    return rows


if __name__ == "__main__":
    print(json.dumps(compare(*[str(Path(x).resolve()) for x in sys.argv[1:]]), indent=2))
