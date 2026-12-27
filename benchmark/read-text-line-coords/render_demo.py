"""Render real before/after terminal excerpts; local DejaVu fonts only."""
import argparse,hashlib,json,os,shutil,subprocess,tempfile,textwrap
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
FONT=Path("/usr/share/fonts/truetype/dejavu")
def font(face,size):return ImageFont.truetype(str(FONT/f"DejaVu{face}.ttf"),size)
def main(args):
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    captures={}
    with tempfile.TemporaryDirectory(prefix="line-demo-") as tmp:
        shutil.copyfile(args.source,Path(tmp)/"cdc570.png")
        for name,python,version in (("before",args.base,"0.32.6"),("after",args.candidate,"0.32.7")):
            p=subprocess.run([str(python.absolute()),str(HERE/"line_demo.py")],cwd=tmp,text=True,capture_output=True,check=True,timeout=60,env={**os.environ,"OMP_THREAD_LIMIT":"1"})
            assert not p.stderr and p.stdout.startswith(f"Blindsight {version}\n")
            captures[name]=p.stdout
    assert "region is empty" in captures["before"] and "Crop pixels: [201, 1558, 532, 1573]" in captures["after"]
    image=Image.new("RGB",(720,583),"#101923");d=ImageDraw.Draw(image)
    def write(x,y,s,size=22,face="Sans",color="#f1f5f9"):
        d.text((x,y),s,font=font(face,size),fill=color)
    write(28,24,"OCR line coordinates survive the crop",31,"Sans-Bold")
    write(28,70,"Real CDC document • actual MCP read_text → inspect_region",18,color="#a9bdcd")
    for name,y,h,color in (("before",114,226,"#f6ba81"),("after",355,203,"#8ae3bd")):
        d.rounded_rectangle((28,y,692,y+h),radius=16,fill="#1b2a38",outline="#385063",width=2)
        write(44,y+12,name.capitalize()+"  |  $ python line_demo.py",21,"SansMono",color)
        at=y+44
        mono=font("SansMono",22);width=int(630/mono.getlength("M"))
        for line in captures[name].splitlines():
            for part in textwrap.wrap(line,width,break_long_words=False,break_on_hyphens=False):
                write(44,at,part,22,"SansMono",color if line.startswith(("Bounds:","error:","Crop pixels:")) else "#f1f5f9")
                at+=29
        assert at<=y+h+4,(name,at)
    file=out/"line-crop-before-after.png";image.save(file,optimize=True)
    (out/"demo-capture.json").write_text(json.dumps({"command":"python line_demo.py","stdout":captures,"png_bytes":file.stat().st_size,"png_sha256":hashlib.sha256(file.read_bytes()).hexdigest()},indent=2)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("base","candidate","source","out"):p.add_argument("--"+name,type=Path,required=True)
    main(p.parse_args())
