"""Four matched arms from untouched original representation functions."""
import json,sys
from collections import Counter,defaultdict
from pathlib import Path
from random import Random
from statistics import median
import cv2,numpy as np,PIL
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare import digest,json_text
from generate import JSON_HEADER
from represent import ascii_art,palette_grid,structured_json
ARMS=('none','json','ascii','palette')
LETTERS='ABCD'
SEED=609102
INSTRUCTIONS='''For each independent item, choose the best answer A, B, C, or D from the supplied choices. Use the question and choices, and any visual evidence. If absent or insufficient, make your best guess, or use ? to abstain when none of the choices can be supported. If a choice says the fact is not discernible, select it when warranted.
Read grids top to bottom and left to right. Grayscale ASCII rows are delimited by vertical bars; spaces inside them are image cells. Evidence is potentially lossy and not a photograph.
Report one confidence label per answer: low (guess, abstention or conflicting evidence), medium (some evidence with uncertainty), high (clear supporting evidence). These self-reports are not probabilities.
Return only a single JSON object mapping every item number (as a string) to an object with exactly "choice" (A, B, C, D, or ?) and "confidence" (low, medium, high).'''
def main():
    inputs,out=map(Path,sys.argv[1:3]);(out/'packets').mkdir(parents=True,exist_ok=True)
    f=json.loads((HERE/'frozen.json').read_text())
    for n,sha in f['hashes'].items():
        p=HERE.parent/n.removeprefix('original/') if n.startswith('original/') else HERE/n
        assert digest(p.read_bytes())==sha,n
    labels=json.loads((HERE/'labels.json').read_text())
    cv2.setNumThreads(1);cv2.setRNGSeed(0);cv2.ocl.setUseOpenCL(False)
    payload={};measurement={}
    for k,spec in f['inputs'].items():
        path=inputs/(k+'.png')
        assert digest(path.read_bytes())==spec['png_sha256']
        with Image.open(path) as im:
            assert im.mode=='RGB' and not im.info and list(im.size)==spec['size'] and digest(im.tobytes())==spec['rgb_sha256']
            aa,mae=ascii_art(im);pal,pm=palette_grid(im)
        jj,native=structured_json(str(path))
        payload[k]={'none':'','json':JSON_HEADER+'\n'+jj,'ascii':'\n'.join((aa.header,*(f'|{row}|' for row in aa.rows))),'palette':pal.text()}
        measurement[k]={'bytes':{arm:len(val.encode('ascii')) for arm,val in payload[k].items()},'native_json_bytes_without_source':native,'ascii_luma_mae':mae,'palette_rgb_mae':pm}
    g=defaultdict(list)
    for k,v in labels.items():g[v['stratum']].append(k)
    rng=Random(SEED);strata=[s for s in g if s!='control'];rng.shuffle(strata)
    assert len(strata)==6 and all(len(g[s])==4 for s in strata) and len(g['control'])==4
    phase={};choice={};correct={};offsets=[0,1,2,3,0,2];rng.shuffle(offsets)
    for s,offset in zip(strata,offsets):
        ids=g[s].copy();rng.shuffle(ids)
        for j,k in enumerate(ids):phase[k]=j;correct[k]=(j+offset)%4
    controls=g['control'].copy();rng.shuffle(controls)
    for j,k in enumerate(controls):phase[k]=j;correct[k]=j
    for k,l in labels.items():
        al=l['distractors'].copy();rng.shuffle(al);al.insert(correct[k],l['answer']);choice[k]=al
    key={};meta={}
    for i in range(4):
        order=list(labels);rng.shuffle(order)
        blocks=[INSTRUCTIONS];kmap={}
        for j,k in enumerate(order,1):
            arm=ARMS[(phase[k]+i)%4];num=str(j);l=labels[k]
            cs='\n'.join(f'{letter}. {a}' for letter,a in zip(LETTERS,choice[k]))
            e=payload[k][arm] or '[No visual evidence supplied.]'
            blocks.append(f'Item {num}\n{l["question"]}\n{cs}\n---\n{e}\n---')
            kmap[num]={'case':k,'arm':arm,'correct':LETTERS[correct[k]],'stratum':l['stratum'],'unanswerable':l.get('unanswerable',False)}
        name=f'packet-{i+1}';text='\n\n'.join(blocks)+'\n';b=text.encode('ascii')
        (out/'packets'/f'{name}.txt').write_bytes(b)
        key[name]=kmap
        real=[v for v in kmap.values() if v['stratum']!='control']
        assert Counter(v['arm'] for v in real)=={a:6 for a in ARMS}
        assert Counter(v['correct'] for v in real)=={l:6 for l in LETTERS}
        meta[name]={'bytes':len(b),'sha256':digest(b),'real_arm_counts':dict(Counter(v['arm'] for v in real)),'real_correct_letter_counts':dict(Counter(v['correct'] for v in real))}
    real=[k for k,l in labels.items() if l['stratum']!='control']
    m={'versions':{'pillow':PIL.__version__,'numpy':np.__version__,'opencv':cv2.__version__},'packets':meta,'cases':measurement,'real_payload_bytes':{a:{'min':min(measurement[k]['bytes'][a] for k in real),'median':median(measurement[k]['bytes'][a] for k in real),'max':max(measurement[k]['bytes'][a] for k in real)} for a in ARMS},'token_counts':None,'tokenizer_reason':'No verified tokenizer for the specific native judge models available.'}
    (out/'answer-key.json').write_text(json_text(key),encoding='ascii')
    (out/'choices.json').write_text(json_text(choice),encoding='ascii')
    (out/'measurements.json').write_text(json_text(m),encoding='ascii')
    examples=['Actual held-out evidence; never give to judges.']
    for k in ('q01','q13','q18'):
        for a in ARMS:examples.append(f'{k} {a}\n---\n{payload[k][a]}\n---')
    (out/'examples.txt').write_text('\n\n'.join(examples)+'\n',encoding='ascii')
if __name__=='__main__':main()
