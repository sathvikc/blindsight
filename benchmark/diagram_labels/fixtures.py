"""Independent labeled-raster confirmation fixture generator."""
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
# Manually read on 187x460 and 480x331 contact-sheet views; crop origins 0,0.
# Only legible selected rectangular labels are scored; other text is ungraded.
PUBLIC = {
 "flow01": (187,460, [(26,67,124,108),(27,200,125,241),(27,260,125,301)],
    [(51,78,101,98,"0→n",0),(34,209,116,232,"s + n→s",1),(35,270,117,293,"n + 1→n",2),
     (145,149,172,165,"NO",None),(78,179,112,196,"YES",None)], [(1,2)]),
 "problem": (480,331, [(175,10,292,50),(12,153,63,176),(216,77,250,101),
   (202,110,262,133),(200,175,267,198),(203,215,262,239),(410,77,469,103),
   (419,175,456,197),(175,278,292,318),(316,77,349,101)],
   [(213,24,255,35,"Does it work?",0),(15,156,58,172,"Keep far away",1),
    (220,84,246,94,"IDIOT!",2),(204,112,260,129,"Does anybody know?",3),
    (207,179,261,192,"Poor bastard...",4),(206,218,259,235,"Can you blame someone else?",5),
    (412,80,465,98,"You been messing with it?",6),(428,179,448,191,"Bin it",7),
    (208,293,259,305,"Problem solved",8),(319,79,345,98,"Are you guilty?",9),
    (94,27,124,37,"Yes",None),(350,27,380,37,"No",None)], [(7,8)]),
 "flow": (355,460, [(102,2,247,61),(3,179,149,453),(206,179,352,453)],
   [(154,19,201,36,"User",0),(18,192,147,213,"Subscriptions",1),
    (38,235,119,252,"Discussions",1),(38,262,116,279,"Watchlist",1),
    (38,292,94,308,"Topics",1),(38,319,83,337,"Tags",1),
    (38,347,96,365,"Groups",1),(38,374,135,393,"Suggestions",1),(38,402,94,420,"Users",1),
    (53,113,98,130,"Adds To",None),(265,113,303,130,"Reads",None)], []),
 "example": (325,460, [], [], []),
}
SOURCES = {
 "flow": ("https://commons.wikimedia.org/wiki/File:Flow_-_Process_Diagram.svg","Wikimedia Foundation Jorm (WMF), Wikiwide","CC0","6a45839d83f2307ef6de81d8a7f654899049239269748bc0b77a3491132d73bb","d8c423a4c0d48f4326df3a13097f07d521ddb84b572073fcdda073af9b29692a"),
 "problem": ("https://commons.wikimedia.org/wiki/File:Problem-Solving.svg","KEBman","public domain","aef15633a1ab72d0cd8603cd388c035922acf54d813bd0ccc69d141017700c30","56e2df01bc6610c557acb9b0715ecdda2b5287f5a8facee3d2089bfa9e9fa917"),
 "example": ("https://commons.wikimedia.org/wiki/File:Flowchart_example.svg","Manuela knoop","CC BY-SA 3.0","945e08714eb4d38db29625a88ae5e1eb3a3da37e51424402aa5ba351bcac2b70","c6d27d174fa9ae093ad2db38dde7e65a5887488bc1116f5d90fdda0efb65814d"),
 "flow01": ("https://commons.wikimedia.org/wiki/File:Flowchart01.svg","Kenokabe","CC BY-SA 4.0","53b79953718078d943a111d27b7d7c61da5f589a10b74fe803fbc1c560ad9a7f","626a5ac5f5463e44c890493a904bca0460a2c9c5e6b3bcc0ca099c2373f61893"),
}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build(root):
    output = {}
    for name,(w,h,nodes,labels,paths) in PUBLIC.items():
        assert digest(root/(name+".svg")) == SOURCES[name][3]
        assert digest(root/(name+".png")) == SOURCES[name][4]
        output[name] = dict(group="public", boxes=[[x/w,y/h,r/w,b/h] for x,y,r,b in nodes],
            labels=[dict(box=[x/w,y/h,r/w,b/h],text=t,node=n) for x,y,r,b,t,n in labels],
            paths=paths, source=SOURCES[name], graded_text="selected legible lines only")
    font = ImageFont.truetype(FONT,30)
    for index in range(7):
        name = "drawn_"+str(index)
        size=(1000,650)
        im=Image.new("RGB",size,"white")
        d=ImageDraw.Draw(im)
        boxes=[(85,105,300,235),(400,105,615,235),(700,105,915,235)]
        texts=["Queue","Validate","Archive"] if index % 2 == 0 else ["Read","Decode","Write"]
        labels=[]
        def label(x,y,t,n):
            box=d.textbbox((x,y),t,font=font,anchor="mm")
            d.text((x,y),t,font=font,fill="#182128",anchor="mm")
            labels.append(dict(box=[v/size[i%2] for i,v in enumerate(box)],text=t,node=n))
        for n,box in enumerate(boxes):
            d.rectangle(box,outline="#182128",width=4)
            if index!=5: label((box[0]+box[2])//2,170,texts[n],n)
        paths=[]
        if index not in (4,5):
            for a,b in ((0,1),(1,2)):
                x,y=boxes[a][2],143; end=boxes[b][0]
                d.line((x,y,end,y),fill="#182128",width=4)
                d.polygon([(end,y),(end-16,y-8),(end-16,y+8)],fill="#182128")
                paths.append((a,b))
        if index==1: label(350,100,"Outside",None)
        if index==2: label(350,210,"Crossing boundary",None)
        if index==3: label(190,209,"Second line",0)
        if index==4: label(500,420,"No edges here",None)
        if index==6: label(350,290,"Not a node",None)
        im.save(root/(name+".png"))
        output[name]=dict(group="synthetic",boxes=[[v/size[i%2] for i,v in enumerate(b)] for b in boxes],
                          labels=labels,paths=paths,sha256=digest(root/(name+".png")))
    return output

if __name__ == "__main__":
    import sys
    print(json.dumps(build(Path(sys.argv[1])),indent=2))
