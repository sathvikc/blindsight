"""Original deterministic diagrams with known isolated geometry, plus negative controls."""
from pathlib import Path
import argparse
import hashlib
import json
import random
from PIL import Image, ImageDraw

# Labels are created from author-defined geometry, never detector outputs.
ROWS = ("top", "middle", "bottom")
COLS = ("left", "center", "right")

def position(x, y, w, h):
    row, col = ROWS[min(2, int(y * 3 / h))], COLS[min(2, int(x * 3 / w))]
    return col if row == "middle" else row + "-" + col

def generate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in range(12):
        rng = random.Random(3920 + seed)
        split = "dev" if seed < 6 else "confirm"
        w, h = (630, 480) if seed % 2 == 0 else (480, 630)
        mode = seed % 6
        im = Image.new("RGB", (w, h), (245,245,245))
        draw = ImageDraw.Draw(im)
        truth = []
        if mode < 3:
            # Three isolated and deliberately large, well-separated geometric symbols.
            # A cell-center offset avoids positions on 1/3 boundaries.
            cells = rng.sample(list(range(9)), 3)
            kinds = ["rectangle", "circle", "triangle"]
            rng.shuffle(kinds)
            for cell, kind in zip(cells, kinds):
                cx = round((cell % 3 + .5)*w/3)
                cy = round((cell // 3 + .5)*h/3)
                x, y = 50, 33
                color = rng.choice([(35, 35, 35), (40,75,135), (145, 45, 35)])
                if kind == "rectangle":
                    draw.rectangle((cx-x,cy-y,cx+x,cy+y), fill=color)
                elif kind == "circle":
                    draw.ellipse((cx-45,cy-45,cx+45,cy+45), fill=color)
                else:
                    draw.polygon([(cx,cy-52),(cx-47,cy+26),(cx+47,cy+26)], fill=color)
                truth.append([kind, position(cx,cy,w,h)])
        elif mode == 3:
            # No geometric symbol whatsoever.
            im = Image.new("RGB", (w, h), rng.choice([(30,30,30),(200,200,200)]))
        elif mode == 4:
            # Open thin strokes have no authored filled/closed symbols.
            for k in range(3):
                y = h // 5 * (k+1)
                draw.line((50,y,w-50,y), fill=(35,35,35), width=3)
        else:
            # Touching shapes: explicitly ambiguous, not a positive/negative score.
            draw.ellipse((w//2-88,h//2-50,w//2+12,h//2+50),fill=(40,40,40))
            draw.rectangle((w//2,h//2-50,w//2+100,h//2+50),fill=(40,40,40))
        key = f"diagram_{seed:02}"
        file = folder / (key+".png")
        im.save(file)
        rows.append({"id":key,"split":split,"group":"diagram", "kind":
                     "isolated" if mode<3 else "ambiguous" if mode==5 else "negative",
                     "size":[w,h],"truth":truth,"sha256":hashlib.sha256(file.read_bytes()).hexdigest()})
    return rows

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(generate(args.folder),indent=2))
