from pathlib import Path
import json
from blindsight import locate_text,extract
from blindsight.text_locations import project_text_locations
P=Path(__file__).resolve().parent;root=P.parent
case=json.loads((P/'frozen.json').read_text())[0];path=root/case['relative_path']
d=extract(path,modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine')
actual=[locate_text(path,q,match_limit=8,max_gap_ratio=1) for q in case['queries']]
ref=[project_text_locations(d,tuple(q.split()),8,1) for q in case['queries']]
assert actual==ref and all(x['status']=='ocr_unavailable' and 'observed_match_count' not in x for x in actual)
negative=[]
from blindsight.extractor import SelectionError
for q in ('','  ','x'*513,'x\x00y',' '.join(['x']*33)):
 try:locate_text(P/'nonexistent.png',q)
 except SelectionError as e:negative.append(str(e))
 else:raise AssertionError(q)
(P/'unavailable-results.json').write_text(json.dumps({'missing_ocr_equal':True,'results':[{**r,'source':case['relative_path']} for r in actual],'invalid_query_before_io':negative},indent=2)+'\n')
print('missing OCR all',len(actual),'invalid pre-I/O',len(negative))
