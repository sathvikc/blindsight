"""A local visual question whose answer changes when the raster changes."""
from pathlib import Path
import sys

from PIL import Image, ImageDraw
from blindsight import extract


def main(root: Path):
    root.mkdir()  # avoid overwriting an existing directory
    for name,x,outer in [('nested',75,True),('moved',275,True),('removed',75,False)]:
        image=Image.new("L",(440,320),255)
        draw=ImageDraw.Draw(image)
        # Faint outlines; no OCR or text labels are used to identify the geometry.
        if outer:
            draw.rectangle((20,20,419,299),outline=215,width=2)
        for box in ((40,50,205,280),(235,50,395,280),(x,100,x+99,169)):
            draw.rectangle(box,outline=215,width=2)
        path=root/(name+'.png')
        image.save(path)
        d=extract(str(path),modules=['containment'])
        print(name)
        print(d.to_text())
        # All IDs are from the returned raster frames. The same small
        # rectangle moves between side-by-side panels; removing the outer
        # border changes the measured root set.
        result=d.get('containment')
        frames=result.data['frames']
        print("roots:",[f['id'] for f in frames if f['parent'] is None])
        if outer:
            print("left-to-small:",d.containment_path(1,3))
            print("right-to-small:",d.containment_path(2,3))


if __name__=='__main__':
    main(Path(sys.argv[1]))
