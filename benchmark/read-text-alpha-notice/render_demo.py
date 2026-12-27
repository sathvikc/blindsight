"""Replay the real read_text command, render captured header excerpts to PNG."""
import argparse,hashlib,json,os,shutil,subprocess,tempfile,textwrap
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
FONT=Path("/usr/share/fonts/truetype/dejavu")
def font(face,size):return ImageFont.truetype(str(FONT/f"DejaVu{face}.ttf"),size)
def render(before,after,out):
    im=Image.new("RGB",(720,640),"#101923");d=ImageDraw.Draw(im)
    def text(x,y,s,size=22,face="Sans",color="#f1f5f9"):
        d.text((x,y),s,font=font(face,size),fill=color)
    text(28,24,"OCR now explains its background",33,"Sans-Bold")
    text(28,70,"Real MCP read_text output • header excerpt",21,color="#a9bdcd")
    for y,h,cap,color,stdout in [(115,173,"Before","#f6ba81",before),(304,290,"After","#8ae3bd",after)]:
        d.rounded_rectangle((28,y,692,y+h),radius=16,fill="#1b2a38",outline="#385063",width=2)
        text(44,y+12,cap+"  |  $ python read_demo.py",21,"SansMono",color)
        at=y+45
        mono=font("SansMono",22); width=int(630/mono.getlength("M"))
        for line in stdout.splitlines():
            for part in textwrap.wrap(line,width,break_long_words=False,break_on_hyphens=False):
                assert mono.getlength(part)<=630
                text(44,at,part,22,"SansMono",color if line.startswith("image view:") else "#f1f5f9")
                at+=29
        assert at<=y+h+5
    text(28,606,"The OCR confidence is unchanged; the matte is now explicit.",18,color="#a9bdcd")
    im.save(out,optimize=True)

def main(args):
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    captures={}
    with tempfile.TemporaryDirectory(prefix="read-demo-") as tmp:
        source=Path(tmp)/"texteditor0.png"
        shutil.copyfile(args.source,source)
        for label,python,version in [("before",args.base,"0.32.4"),("after",args.candidate,"0.32.5")]:
            p=subprocess.run([str(python.absolute()),str(HERE/"read_demo.py")],cwd=tmp,text=True,capture_output=True,check=True,timeout=60,env={**os.environ,"OMP_THREAD_LIMIT":"1"})
            assert not p.stderr and p.stdout.startswith(f"Blindsight {version}\n")
            captures[label]=p.stdout
    assert "transparency composited" not in captures["before"] and captures["after"].count("transparency composited")==1
    file=out/"read-text-before-after.png"
    render(captures["before"],captures["after"],file)
    (out/"demo-capture.json").write_text(json.dumps({"command":"python read_demo.py","stdout":captures,"png_sha256":hashlib.sha256(file.read_bytes()).hexdigest(),"png_bytes":file.stat().st_size},indent=2)+"\n")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("base","candidate","source","out"):parser.add_argument("--"+name,type=Path,required=True)
    main(parser.parse_args())
