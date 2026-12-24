"""Follow a real observed route in a nested rectangular panel, then cut it."""
from pathlib import Path
import sys

from PIL import Image, ImageDraw
from blindsight import extract


def main(root):
    root.mkdir()  # do not overwrite an existing example directory
    image=Image.new("L",(760,360),255)
    draw=ImageDraw.Draw(image)
    for frame in ((10,10,749,349),(70,50,689,309)):
        draw.rectangle(frame,outline=0,width=2)
    for x in (115,335,555):
        draw.rectangle((x,125,x+90,215),outline=0,width=3)
    for x in (205,425):
        draw.line((x,170,x+130,170),fill=0,width=3)
        draw.polygon([(x+130,170),(x+113,163),(x+113,177)],fill=0)
    for name in ("whole","cut"):
        if name=="cut":
            draw.rectangle((260,160,270,180),fill=255)
        path=root/(name+".png")
        image.save(path)
        d=extract(str(path),modules=["scoped_diagram"])
        print(name)
        print(d.to_text())
        print("first to last:",d.scoped_diagram_path(1,0,2))
        print("second to last:",d.scoped_diagram_path(1,1,2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
