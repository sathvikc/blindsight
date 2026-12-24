"""Original rasters and manually annotated public diagrams; ground truth never enters extraction."""
from pathlib import Path
import hashlib, json, sys
from PIL import Image, ImageDraw, ImageOps

HERE = Path(__file__).parent

def build(root):
    root.mkdir(exist_ok=True)
    cases = {}
    def record(name, split, im, boxes, parents, **extra):
        im = im.convert('RGB')
        im.save(root / (name + '.png'))
        cases[name] = dict(split=split, size=list(im.size), boxes=boxes, parents=parents,
                           rgb=hashlib.sha256(im.tobytes()).hexdigest(), **extra)

    def draw(name, split, frames, parents, *, bg=255, width=2, extras=(), erase=(),
             scale=1, public=False, ambiguity=None):
        im = Image.new('L', (640,480), bg)
        d = ImageDraw.Draw(im)
        for box, color in frames:
            d.rectangle((box[0],box[1],box[2]-1,box[3]-1),outline=color,width=width)
        for kind, *args in extras:
            if kind == 'line':
                points,color,thick=args
                d.line(points,fill=color,width=thick)
            elif kind == 'fill':
                box,color=args
                d.rectangle(box,fill=color)
            elif kind == 'ellipse':
                box,color=args
                d.ellipse(box,outline=color,width=2)
            elif kind == 'text':
                pos,label,color=args
                d.text(pos,label,fill=color)
        for box in erase:
            d.rectangle(box,fill=bg)
        if scale != 1:
            im = im.resize(tuple(round(x*scale) for x in im.size),Image.Resampling.LANCZOS)
        boxes = [[round(v*scale) for v in b] for b,_ in frames]
        record(name,split,im,boxes,parents, ambiguity=ambiguity)

    a=(25,25,610,450); b=(50,64,315,410); c=(75,100,282,190); d=(89,120,211,164)
    e=(345,75,570,410); f=(360,120,533,160)
    draw('dev_dark', 'dev', [(a,0),(b,0),(c,0),(d,0),(e,0),(f,0)],
         [None,0,1,2,0,4])
    draw('dev_gray', 'dev', [(a,190),(b,190),(c,190)], [None,0,1])
    draw('dev_internal_connection', 'dev', [(a,0),(b,0),(e,0)], [None,0,0],
         extras=[('line',[(315,220),(345,220)],0,2),('text',(72,80),'status',0)])
    draw('dev_light_dark', 'dev', [(a,215),(b,250),(c,220)], [None,0,1],bg=26)
    draw('dev_blank', 'dev', [], [])
    # Frozen confirmation independently varies canvas polarity, widths, frame
    # contrast, indentation, nesting depth, and distractors. No test truth enters API.
    draw('nested_controls', 'confirm', [(a,35),(b,35),(c,35),(d,35),(e,35),(f,35)],
         [None,0,1,2,0,4], width=1,
         extras=[('text',(60,69),'Settings',35),('text',(365,125),'Save',35)])
    draw('rearranged_controls', 'confirm',
         [(a,35),(b,35),(c,35),((365,205,487,249),35),(e,35),(f,35)],
         [None,0,1,4,0,4],width=1)
    draw('removed_border', 'confirm', [(a,35),(c,35),(d,35),(e,35),(f,35)],
         [None,0,1,0,3],width=1,
         extras=[('line',[(50,64),(314,64),(314,409),(50,409)],35,1)])
    draw('quiet_outline', 'confirm', [(a,226),(b,201),(c,178),(e,195),(f,226)],
         [None,0,1,0,3],width=3)
    draw('muted_panel', 'confirm', [(a,184),(b,172),(c,150),(e,186)],
         [None,0,1,0],bg=233,width=2)
    draw('dark_mode', 'confirm', [(a,135),(b,206),(c,190),(d,245),(e,210),(f,242)],
         [None,0,1,2,0,4],bg=47,width=2)
    draw('light_mode_thin_scale', 'confirm', [(a,210),(b,110),(c,180),(e,170),(f,220)],
         [None,0,1,0,3],width=2,scale=1.18)
    draw('thicker_scale', 'confirm', [(a,80),(b,80),(c,80),(e,80),(f,80)],
         [None,0,1,0,3],width=4,scale=.82)
    draw('siblings_and_descendants', 'confirm',
         [((15,65,625,410),20),((30,90,210,300),20),((230,90,410,300),20),((430,90,610,300),20),
          ((65,140,175,240),20),((270,145,365,240),20),((470,145,580,240),20)],
         [None,0,0,0,1,2,3],width=3)
    draw('offset_nesting', 'confirm',
         [((30,25,600,440),45),((45,70,285,425),45),((55,85,270,250),45),
          ((65,98,257,155),45),((320,260,575,410),45),((355,275,535,375),45)],
         [None,0,1,2,0,4],width=2)
    draw('attached_diagonals', 'confirm',
         [(a,50),(b,50),(c,50),(e,50),(f,50)], [None,0,1,0,3],
         extras=[('line',[(310,64),(325,40),(450,75)],50,2),
                 ('line',[(190,90),(205,100)],50,2),
                 ('line',[(445,100),(445,120)],50,2)])
    draw('distractors', 'confirm', [(a,0),(b,0),(c,0),(e,0)],
         [None,0,1,0],extras=[('ellipse',(360,100,430,160),0),
                              ('fill',(360,182,430,252),0),
                              ('text',(365,290),'OOOO',0)])
    draw('open_parent', 'confirm', [(c,0),(d,0),(e,0)], [None,0,None],
         extras=[('line',[(25,25),(609,25),(609,449),(25,449)],0,2)])
    draw('blank_controls', 'confirm', [(a,230),(b,230),(c,230),(e,230)], [None,0,1,0])
    draw('white_blank', 'confirm', [], [])
    draw('black_blank', 'confirm', [], [], bg=0)
    draw('partial_border_occlusion', 'confirm', [(b,25),(c,25)], [None,0],
         extras=[('line',[(25,25),(609,25),(609,449),(25,449),(25,25)],25,2),
                 ('fill',(305,18,365,48),255)])
    # Two rectangles sharing edges and grid negatives: no independently
    # bounded frame is claimed for the joined interior cells.
    draw('joined_grid', 'confirm', [(a,0)], [None],
         extras=[('line',[(25,225),(609,225)],0,2),('line',[(320,25),(320,449)],0,2)])
    draw('negative_space', 'confirm', [], [],
         extras=[('line',[(50,70),(250,70),(250,400),(50,400),(50,70)],0,2),
                 ('line',[(390,70),(590,70),(590,400),(390,400),(390,70)],0,2),
                 ('line',[(250,150),(390,150)],0,2),('line',[(250,300),(390,300)],0,2)],
         ambiguity='same raster may be two boxes plus two links or three shared-edge boxes; semantic scoring excluded')
    draw('overlap', 'confirm', [], [],
         extras=[('line',[(40,40),(390,40),(390,300),(40,300),(40,40)],0,2),
                 ('line',[(220,160),(595,160),(595,450),(220,450),(220,160)],0,2)],
         ambiguity='crossing outlines have no unique semantic hierarchy; inspect geometric output only')
    draw('touching', 'confirm', [(a,0)], [None],
         extras=[('line',[(25,90),(280,90),(280,280),(25,280)],0,2)],
         ambiguity='child boundary shares edge with outer frame; parent assignment cannot be determined')
    # Public truth visually annotated on the actual 960px raster BEFORE candidate.
    public = [
        ('Nestedsets.svg', [(22,0,937,285),(43,80,585,268),(69,142,368,253),(97,203,209,233),
            (231,203,343,233),(389,142,553,252),(414,203,526,233),(614,79,906,187),
            (636,141,748,170),(771,141,884,170)], [None,0,1,2,2,1,5,0,7,7],
         'Daf-de', 'GFDL 1.2+ / CC BY-SA (see source page)'),
        ('Computer_structure.svg', [(13,0,564,363),(196,30,375,138),(78,221,257,328),
            (325,221,504,328),(731,117,960,224),(731,281,960,388)],
         [None,0,0,0,None,None], 'MesserWoland (based on Pierfranco)', 'CC BY-SA 2.5'),
        ('Computer_abstraction_layers-sat.svg', [(26,32,934,1330)], [None],
         'See source page', 'CC0'),
        ('Lattice_of_rectangles.svg', [(0,0,960,556)], [None],
         'See source page', 'CC0'),
    ]
    for name, boxes, parents, author, license in public:
        im = Image.open(root / (name + '.png'))
        source = root / name
        record(name, 'public', im, boxes, parents, author=author, license=license,
               source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
               source_url='https://commons.wikimedia.org/wiki/File:'+name)
    return cases

if __name__ == '__main__':
    root = Path(sys.argv[1])
    cases=build(root)
    out=HERE / 'cases.json'
    body=json.dumps(cases,indent=2)+'\n'
    if out.exists():
        assert out.read_text()==body, 'Fixture or annotation changed'
    else:
        out.write_text(body)
