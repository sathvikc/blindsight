"""Frozen public annotations (contact-sheet coordinates) and synthetic truth."""
from pathlib import Path
import hashlib,json,sys
from PIL import Image,ImageDraw,ImageFont
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
# source author/license, annotation raster size; rectangles; phrase envelopes; required directed paths
P={
"FlowChart":("Abbas2024","CC0",(209,620),[(4,1,173,42),(8,485,173,544),(4,577,173,618)],[(174,288,196,304,"No",None),(54,363,82,378,"Yes",None)],[]),
"GettingStarted_workflow":("Steven (WMF)","CC BY-SA 3.0",(1400,684),[(324,298,469,387),(628,141,773,231),(914,141,1058,231),(627,268,771,357),(627,410,771,499),(627,540,771,631),(914,410,1058,499)],[(340,325,453,360,"Account creation redirects to...",0),(662,168,738,203,"Edit mode of article",1),(926,174,1046,200,"Edits current page",2),(650,302,747,323,"Editable article",3),(644,443,755,470,"Protected article",4),(643,567,757,605,"Non-article page (Talk, Help, etc.)",5),(938,428,1035,481,"Suggested GettingStarted article",6),(836,303,850,322,"A",None),(980,302,994,321,"B",None),(68,341,100,360,"Page",None),(68,385,94,404,"Edit",None)],[(0,1),(1,2),(0,2),(0,3),(0,4),(0,5)]),
"Consensus_Flowchart":("Locke Cole, based on Kevin Murray","CC BY-SA 3.0",(420,358),[(16,83,168,145),(255,83,406,145)],[(48,104,138,123,"Make an edit",0),(263,105,401,123,"Seek a compromise",1),(179,84,250,100,"Implement",None),(102,158,135,174,"Wait",None),(195,202,224,217,"Yes",None),(351,156,411,174,"Disagree",None),(108,296,130,312,"No",None)],[(1,0)]),
"Flowgorithm_Input_Process_Output":("Dave Braunschweig","CC BY-SA 4.0",(420,576),[(78,132,202,172),(85,194,195,233),(78,381,202,428)],[(98,144,191,163,"Real fahrenheit",0),(107,208,182,224,"Real celsius",1),(91,391,190,422,"celsius = (fahrenheit - 32) * 5 / 9",2),(204,71,390,102,"This program converts an input Fahrenheit temperature to Celsius.",None),(87,366,190,381,"Input fahrenheit",None)],[(0,1)]),
"CPT_Hardware-InputOutput":("Pluke","CC0",(700,204),[(199,6,496,203)],[(253,73,443,116,"process",0),(17,68,159,117,"inputs",None),(495,72,675,117,"outputs",None)],[]),
"Compiled_Code_Flow_Diagram":("Fishpi","unconditional permission",(700,134),[(4,22,114,106),(296,20,405,102)],[(18,54,98,71,"Source code",0),(314,53,389,70,"Object code",1),(187,52,244,70,"Compiler",None),(473,52,531,70,"Executor",None),(628,109,676,127,"Output",None)],[]),
"General_Feedback_Loop":("GliderMaven","CC0",(644,300),[(179,6,344,250)],[(230,92,288,157,"P",0),(18,24,140,66,"Inputs",None),(347,24,507,66,"Outputs",None),(427,230,628,269,"Feedback",None)],[]),
"Cups_simple":("Sven","public domain",(180,620),[(13,189,167,240),(13,294,167,346),(13,399,167,451)],[(19,203,162,222,"Scheduler/Spooler",0),(64,309,115,329,"Filters",1),(51,414,128,435,"Backends",2),(94,258,158,278,"Print Job",None),(94,363,179,383,"Printer data",None)],[(0,1),(1,2),(0,2)]),
"Wireless_power_system":("Chetvorno","CC0",(700,282),[(129,116,214,201),(509,116,593,201)],[(15,210,113,266,"Power Source",None),(146,240,300,269,"Transmitter",None),(453,240,576,269,"Receiver",None),(617,240,691,269,"Load",None),(248,4,492,63,"Antennas or Coupling Devices",None)],[]),
"Tuned_radio_frequency_(TRF)_receiver_block_diagram_2":("Chetvorno","CC0",(700,168),[(51,59,103,111),(203,59,255,111),(357,59,409,111),(509,59,560,111)],[(96,140,400,163,"Tuned radio frequency amplifiers",None),(465,140,591,163,"Demodulator",None),(605,124,687,163,"Audio Amplifier",None)],[]),
}
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(box,size):return [v/size[i%2] for i,v in enumerate(box)]
def build(root):
 out={}
 for name,(author,license,size,boxes,labels,paths) in P.items():
  out[name]={"group":"public","source":"https://commons.wikimedia.org/wiki/File:"+name+".svg","author":author,"license":license,"svg_sha256":hashfile(root/(name+".svg")),"sha256":hashfile(root/(name+".png")),"boxes":[norm(b,size) for b in boxes],"labels":[{"box":norm(row[:4],size),"text":row[4],"node":row[5]} for row in labels],"paths":paths}
 for n in range(12):
  name=f"synthetic_{n:02}"
  size=(1100,780); im=Image.new("RGB",size,"white"); d=ImageDraw.Draw(im)
  # Three vertical or horizontal measured node boxes, varied font, multiword and duplicate.
  vertical=n%2==1
  if vertical: boxes=[(325,65,780,220),(325,310,780,465),(325,555,780,710)]
  else: boxes=[(45,200,325,410),(410,200,690,410),(775,200,1055,410)]
  phrases=["Load input","Filter records","Save output"] if n%3 else ["Open queue","Read items","Write report"]
  if n==6:phrases=["Same label","Same label","Write report"]
  if n==8:phrases=["", "", ""]
  font=ImageFont.truetype(FONT,17 if n==7 else 31)
  labels=[];words=[]
  def put(x,y,text,node,ft=font):
   if not text:return
   total=d.textlength(text,font=ft);l=x-total/2
   bb=d.textbbox((l,y),text,font=ft,anchor="lm")
   labels.append({"box":norm(bb,size),"text":text,"node":node})
   for word in text.split():
    wb=d.textbbox((l,y),word,font=ft,anchor="lm");d.text((l,y),word,font=ft,fill="black",anchor="lm")
    words.append({"box":norm(wb,size),"text":word,"node":node});l+=d.textlength(word+" ",font=ft)
  for i,b in enumerate(boxes):
   d.rectangle(b,outline="black",width=4);put((b[0]+b[2])/2,(b[1]+b[3])/2,phrases[i],i)
  paths=[]
  if n!=10:
   for i in range(2):
    b,c=boxes[i],boxes[i+1];paths.append((i,i+1))
    if vertical:
     x=370;y0=b[3];y1=c[1];d.line((x,y0,x,y1),fill="black",width=4);d.polygon([(x,y1),(x-8,y1-19),(x+8,y1-19)],fill="black")
    else:
     y=245;x0=b[2];x1=c[0];d.line((x0,y,x1,y),fill="black",width=4);d.polygon([(x1,y),(x1-19,y-8),(x1-19,y+8)],fill="black")
  if n==2:put(325,370,"Boundary",None)
  if n==3:put(100,130,"Outside note",None)
  if n==4:put(550,370,"A second line",1)
  if n==5:put(550,279,"Outside",None)
  if n==9:put(325,185,"Crossing",None)
  if n==11:
   d.rectangle((100,15,1000,755),outline="black",width=4);boxes.append((100,15,1000,755))
   # Existing labels now overlap enclosure, so whole-image association must abstain;
   # scoped detector may resolve inside this frame separately.
   for w in words:w["node"]=None
   for l in labels:l["node"]=None
   paths=[]
  if n==7:
   # Rotation challenge: not scored as an axis-aligned node truth.
   im=im.rotate(4,resample=Image.Resampling.BICUBIC,fillcolor="white");boxes=[];labels=[];words=[];paths=[]
  im.save(root/(name+".png"))
  out[name]={"group":"synthetic","sha256":hashfile(root/(name+".png")),"boxes":[norm(b,size) for b in boxes],"labels":labels,"words":words,"paths":paths}
 return out
if __name__=="__main__":print(json.dumps(build(Path(sys.argv[1])),indent=2))
