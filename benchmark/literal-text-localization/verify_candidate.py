"""Verify shipped projection against frozen public-recipe receipts, no OCR tuning."""
import hashlib,json,sys,statistics
from pathlib import Path
from blindsight import extract
from blindsight.text_locations import project_text_locations,validate_text_query

D=Path(__file__).resolve().parent
root=Path(sys.argv[1]); out={}
for name,relative,fixtures in [('development','',root),('holdout','holdout',root/'holdout')]:
    data=json.loads((D/relative/'results.json').read_text());truth=json.loads((D/relative/'frozen.json').read_text())
    group={}; ratios=[];read_ratios=[]
    for case,old in data.items():
        image=fixtures/'rasters'/f'{case}.png'
        assert hashlib.sha256(image.read_bytes()).hexdigest()==truth['cases'][case]['sha256']
        descriptor=extract(image, modules=['ocr'],ocr_order='engine',ocr_word_extents=True,ocr_word_limit=2000)
        group[case]={}
        for query,receipt in old['queries'].items():
            result=project_text_locations(descriptor,validate_text_query(query,8,1.0),8,1.0)
            proto=receipt['prototype'];assert result['observed_match_count']==proto['observed_matches']
            assert result['matches_truncated']==proto['more_matches']
            assert result['word_boxes_truncated']==proto['truncated']
            for a,b in zip(result['matches'],proto['hits'],strict=True):
                assert a['status']==b['status'] and a['line']==b['line']
                if a['status']=='located':
                    assert a['bbox']==b['bbox']
                    assert a['words']==[{k:v for k,v in w.items() if k!='within_image'} for w in b['words']]
            # Stable source label for response size; compare historical actual
            # baseline bytes from the original local full path, whose label is
            # the same path if replayed at the original workspace.
            result['source']=str(image.resolve())
            compact=len(json.dumps(result,separators=(',',':'),ensure_ascii=False).encode())
            ratios.append(1-compact/old['describe_compact_bytes']);read_ratios.append(1-compact/old['read_text_bytes'])
            result['source']=f'{case}.png'
            group[case][query]={'compact_bytes':compact,'result':result}
    out[name]={'cases':group,'median_bytes_reduction_vs_descriptor':statistics.median(ratios),
               'median_bytes_reduction_vs_read_text':statistics.median(read_ratios)}
    print(name,len(ratios),out[name]['median_bytes_reduction_vs_descriptor'],out[name]['median_bytes_reduction_vs_read_text'])
for name,group in out.items():
    Path(sys.argv[2]).joinpath(f'candidate-{name}.json').write_text(json.dumps(group,separators=(',',':'))+'\n')
