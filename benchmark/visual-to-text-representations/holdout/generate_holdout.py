"""Generate matched, blinded packets; never expose the answer key to evaluators."""
from __future__ import annotations
import argparse,sys
from collections import Counter,defaultdict
from pathlib import Path
from random import Random
from statistics import median
from PIL import Image
import cv2, numpy as np, PIL
from prepare_holdout import HERE,digest,json_text,read_json
from semantic_grid import encode
from generate import JSON_HEADER
from represent import ascii_art,palette_grid,structured_json
ARMS=("none","json","ascii","palette","named_grid")
LETTERS="ABCD"
SEED=990481
INSTRUCTIONS="""For each independent item, choose the best answer A, B, C, or D.
Use the supplied question and choices and any visual evidence; if absent or insufficient, make your best guess.
Text grids are read top to bottom, left to right. In grayscale ASCII, vertical bars delimit the rows; spaces inside bars are image cells.
Give one confidence label per answer: low (guess or conflicting evidence), medium (some evidence with uncertainty), high (clear supporting evidence). These are self-reports, not probabilities.
Return only one JSON object mapping every item number (as a string) to an object with exactly the fields "choice" (A, B, C, D) and "confidence" (low, medium, high)."""
def render(path,spec):
    assert digest(path.read_bytes())==spec["png_sha256"]
    with Image.open(path) as f:
        assert f.mode=="RGB" and not f.info and list(f.size)==spec["size"]
        im=f.copy()
    assert digest(im.tobytes())==spec["rgb_sha256"]
    ascii_result,luma=ascii_art(im)
    pal,mae=palette_grid(im)
    json,native=structured_json(str(path))
    art,m,_=encode(im)
    payloads={"none":"","json":JSON_HEADER+"\n"+json,
        "ascii":"\n".join((ascii_result.header,*(f"|{row}|" for row in ascii_result.rows))),
        "palette":pal.text(),"named_grid":art.text()}
    sizes={k:len(v.encode("ascii")) for k,v in payloads.items()}
    return payloads,{"bytes":sizes,"native_json_bytes_without_source":native,"ascii_luma_mae_vs_area_samples":luma,
                     "palette_rgb_mae_vs_area_samples":mae,"named_grid":m}

def plan(labels):
    rng=Random(SEED)
    groups=defaultdict(list)
    for c,l in labels.items():groups[l["stratum"]].append(c)
    controls=groups.pop("control")
    assert len(groups)==5 and all(len(v)==4 for v in groups.values()) and len(controls)==4
    strata=list(groups); rng.shuffle(strata)
    phases=list(range(5));rng.shuffle(phases)
    # Each stratum has four distinct arms per packet. Each phase sees four
    # real cases, whose correct letters cover A-D exactly once in every packet.
    phase={}; starts={}
    for i,s in enumerate(strata):
        rng.shuffle(groups[s])
        for j,c in enumerate(groups[s]):phase[c]=phases[(i+j)%5]
    for ph in range(5):
        cs=[c for c in phase if phase[c]==ph];rng.shuffle(cs)
        starts.update(zip(cs,range(4)))
    rng.shuffle(controls)
    for i,c in enumerate(controls):phase[c]=phases[i];starts[c]=i
    packets=[];key={}
    for p in range(5):
        order=list(labels);rng.shuffle(order)
        items=[];k={}
        for pos,c in enumerate(order,1):
            l=labels[c];arm=ARMS[(phase[c]+p)%5];correct=(starts[c]+p)%4
            cs=list(l["distractors"]);rng.shuffle(cs);cs.insert(correct,l["answer"])
            items.append((str(pos),c,arm,l["question"],cs))
            k[str(pos)]={"case":c,"arm":arm,"correct":LETTERS[correct],"stratum":l["stratum"]}
        packets.append(items);key[f"packet-{p+1}"]=k
    return packets,key

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--inputs",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    freeze=read_json(HERE/"frozen.json")
    for name,sha in freeze["hashes"].items():
        file=HERE.parent/"represent.py" if name=="pilot_represent.py" else HERE/name
        assert digest(file.read_bytes())==sha,name
    cv2.setNumThreads(1);cv2.setRNGSeed(0);cv2.ocl.setUseOpenCL(False)
    labels=read_json(HERE/"labels.json");assert labels.keys()==freeze["inputs"].keys()
    payloads={}; meas={}
    for case,spec in freeze["inputs"].items():payloads[case],meas[case]=render(a.inputs/f"{case}.png",spec)
    packets,key=plan(labels);dest=a.out/"packets";dest.mkdir(parents=True,exist_ok=True)
    stats={}
    for index,items in enumerate(packets,1):
        name=f"packet-{index}";blocks=[INSTRUCTIONS]
        for num,case,arm,question,choices in items:
            cs="\n".join(f"{letter}. {choice}" for letter,choice in zip(LETTERS,choices))
            evidence=payloads[case][arm] or "[No visual evidence supplied.]"
            blocks.append(f"Item {num}\n{question}\n{cs}\n---\n{evidence}\n---")
        text="\n\n".join(blocks)+"\n"
        (dest/f"{name}.txt").write_text(text,encoding="ascii")
        stats[name]={"bytes":len(text.encode("ascii")),"sha256":digest(text.encode("ascii")),
                     "core_arm_counts":dict(Counter(v["arm"] for v in key[name].values() if v["stratum"]!="control")),
                     "correct_letter_counts":dict(Counter(v["correct"] for v in key[name].values()))}
    (a.out/"answer-key.json").write_text(json_text(key),encoding="ascii")
    real=[case for case,l in labels.items() if l["stratum"]!="control"]
    aggregate={arm:{"min":min(meas[c]["bytes"][arm] for c in real),"median":median(meas[c]["bytes"][arm] for c in real),
                    "max":max(meas[c]["bytes"][arm] for c in real)} for arm in ARMS}
    (a.out/"measurements.json").write_text(json_text({"versions":{"Pillow":PIL.__version__,"OpenCV":cv2.__version__,"NumPy":np.__version__},"packets":stats,"real_visual_payload_bytes":aggregate,"cases":meas}),encoding="ascii")
    examples=["Actual held-out outputs. Never give this file to evaluators."]
    for c in (real[0],real[4],real[-1]):
        for arm in ARMS:examples.append(f"{c}, {arm}\n---\n{payloads[c][arm]}\n---")
    (a.out/"examples.txt").write_text("\n\n".join(examples)+"\n",encoding="ascii")
if __name__=="__main__":main()
