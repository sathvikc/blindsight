"""Read-only payload envelope exploration using actual frozen dense OCR transcript."""
import json,time
from pathlib import Path
from blindsight import extract
from blindsight.text_locations import project_text_locations
P=Path(__file__).resolve().parent;cases={x['id']:x for x in json.loads((P/'frozen.json').read_text())};case=cases['word-cap'];path=P.parent/case['relative_path']
d=extract(path,modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine')
o=d.get('ocr').data
# Both workloads use 8 duplicate literal strings and common 32-match cap. Short requests are
# at the proposed 1024 word-slot envelope; long requests exceed it 5x.
rows=[]
for n in (4,20,32):
 q=tuple(['Item']*n);t=time.perf_counter()
 r=[project_text_locations(d,q,32,1.0) for _ in range(8)]
 ms=(time.perf_counter()-t)*1000
 out={'token_count_each':n,'queries':8,'match_limit':32,'requested_word_slots':8*n*32,'observed_count_each':r[0]['observed_match_count'],'returned_matches_each':len(r[0]['matches']),'returned_word_objects':sum(len(m.get('words',[])) for a in r for m in a['matches']),'compact_bytes':len(json.dumps({'results':r},separators=(',',':')).encode()),'projection_ms':ms,'all_repeats_equal':all(x==r[0] for x in r)}
 rows.append(out);print(out,flush=True)
(P/'stress-results.json').write_text(json.dumps({'ocr_words':o['word_count'],'geometry_words':o['word_boxes_count'],'truncated':o['word_boxes_truncated'],'rows':rows},indent=2)+'\n')
