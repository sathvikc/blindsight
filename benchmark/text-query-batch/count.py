"""Count actual OCR invocations without changing product source."""
from pathlib import Path
import json
from blindsight import locate_text,extract,extractor
from blindsight.modules import ocr
from blindsight.text_locations import project_text_locations
P=Path(__file__).resolve().parent;root=P.parent;cases={x['id']:x for x in json.loads((P/'frozen.json').read_text())};rows=[]
for id in ('gnome','fda'):
 case=cases[id];path=root/case['relative_path'];counts={'load_context':0,'ocr_engine_pass':0}
 old_load=extractor.load_context;old_ocr=ocr._extract_words
 def load(*a,**k):counts['load_context']+=1;return old_load(*a,**k)
 def read(*a,**k):counts['ocr_engine_pass']+=1;return old_ocr(*a,**k)
 extractor.load_context=load;ocr._extract_words=read
 try:
  repeated=[locate_text(path,q,match_limit=case['match_limit'],max_gap_ratio=case['max_gap_ratio']) for q in case['queries']];r=counts.copy();counts.update(load_context=0,ocr_engine_pass=0)
  d=extract(path,modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine');once=[project_text_locations(d,tuple(q.split()),case['match_limit'],case['max_gap_ratio']) for q in case['queries']];b=counts.copy();assert once==repeated
  rows.append({'id':id,'repeated':r,'one_transcript':b,'exact':True});print(id,r,b,flush=True)
 finally:extractor.load_context=old_load;ocr._extract_words=old_ocr
(P/'count-results.json').write_text(json.dumps(rows,indent=2)+'\n')
