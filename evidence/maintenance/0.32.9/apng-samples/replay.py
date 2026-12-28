"""Check generated frame pixels with FFmpeg, a wheel's CLI and its MCP command."""
from __future__ import annotations

import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def main(cli, server, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT))
    fixture = runpy.run_path(str(ROOT / "tests/test_apng_sample_modes.py"))
    report = []
    preview = Image.new("RGB", (720, 360), "#fafafa")
    draw = ImageDraw.Draw(preview)
    font = ImageFont.truetype("DejaVuSans.ttf", 16)
    heading = ImageFont.truetype("DejaVuSans.ttf", 22)
    draw.text((18, 12), "Selected APNG frame on a white background", font=heading, fill="#202020")
    draw.text((186, 54), "Expected", font=font, fill="#333333")
    draw.text((447, 54), "Blindsight", font=font, fill="#333333")
    with tempfile.TemporaryDirectory() as d:
        for row, (mode, _, key, samples, colors) in enumerate(fixture["CASES"]):
            path = Path(d) / (mode + ".png")
            fixture["encode"](path, mode, key, samples)
            raster = np.tile(np.repeat(np.array(colors, dtype=np.uint8), 6, axis=0)[None], (16,1,1))
            raw = subprocess.run(["ffmpeg", "-v","error","-threads","1","-i",str(path),"-frames:v","2",
                                  "-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgba","-"],
                                 capture_output=True, timeout=20, check=True).stdout
            frames = np.frombuffer(raw, dtype=np.uint8).reshape(2,16,24,4).astype(np.uint32)
            rgb, alpha = frames[1,:,:,:3], frames[1,:,:,3:]
            white = ((rgb*alpha + 255*(255-alpha) + 127)//255).astype(np.uint8)
            np.testing.assert_array_equal(white,raster)
            ctx = fixture["load_context"](str(path), composite_alpha=True,frame_index=1)
            try:
                measured = ctx.rgb.copy()
            finally:
                ctx.pil.close()
            np.testing.assert_array_equal(measured,raster)
            desc = json.loads(subprocess.run([cli,str(path),"-m","stats","--frame-index","1","-f","json"],
                                              capture_output=True,text=True,check=True,timeout=20).stdout)
            requests = []
            for i in range(4):
                requests.append({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":"inspect_region","arguments":{
                    "source":str(path),"x0":i/4,"x1":(i+1)/4,"y0":0,"y1":1,"frame_index":1,
                    "format":"json","modules":["stats"]}}})
            proc = subprocess.run([server],input="".join(json.dumps(r)+"\n" for r in requests),text=True,
                                  capture_output=True,timeout=20,check=True)
            replies = [json.loads(line) for line in proc.stdout.splitlines()]
            assert [r["id"] for r in replies] == list(range(4))
            for i, resp in enumerate(replies):
                assert not resp["result"]["isError"]
                crop = json.loads(resp["result"]["content"][0]["text"])
                assert crop["source_frame"] == desc["source_frame"]
                assert crop["region"]["box_pixels"] == [i*6,0,(i+1)*6,16]
                channels = crop["modules"]["stats"]["data"]["channels"]
                assert [channels[c]["mean"] for c in "rgb"] == list(colors[i])
            stats = desc["modules"]["stats"]["data"]["channels"]
            assert np.allclose([stats[c]["mean"] for c in "rgb"], raster.mean(axis=(0,1)), atol=0.051)
            y = 92 + 60*row
            draw.text((18, y+12), {"L":"Gray key","RGB":"RGB key","P":"Palette + alpha","LA":"Gray + alpha"}[mode], font=font, fill="#333333")
            for x, pic in [(186, raster), (447, measured)]:
                preview.paste(Image.fromarray(pic).resize((220, 42),Image.Resampling.NEAREST),(x,y))
                draw.rectangle((x-1,y-1,x+220,y+42),outline="#888888")
            report.append({"input_mode":mode,"displayed_rgb":colors,"selected_frame_pixels_checked":384,
                           "pillow_encoded_frame_index":1,"ffmpeg_white_matte_exact":True,
                           "blindsight_white_matte_exact":True,"installed_cli_statistics_match":True,
                           "exact_installed_mcp_crops":4})
    draw.text((18, 335), "Four synthetic files. No claim about other bit depths or blend modes.", font=font, fill="#555555")
    preview.save(out/"frames.png")
    (out/"results.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
