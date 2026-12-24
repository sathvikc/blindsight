"""Re-use exposed archived OCR while recomputing candidate region masks from pixels."""
from __future__ import annotations
import sys,copy,json,argparse
from pathlib import Path
from score import score
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--fixtures',required=True,type=Path)
    a=p.parse_args()
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from blindsight.modules.regions import run
    from blindsight.context import load_context
    from blindsight.layout import build
    from blindsight.descriptor import ModuleResult
    root=Path(__file__).resolve().parents[1]/'ui'
    cases={c['id']:c for c in json.loads((root/'manifest.json').read_text())['cases']}
    for split in ['dev','confirm']:
        for r in (json.loads(l) for l in (root/'observations'/f'{split}-before.jsonl').read_text().splitlines()):
            c=cases[r['id']];old=r['modules'];ctx=load_context(str(a.fixtures/(r['id']+'.png')))
            newreg=run(ctx)
            assert newreg==old['regions']['data']
            inputs=[ModuleResult(name=k,title=k,available=v['available'],data=v['data']) for k,v in old.items() if k in ('ocr','regions')]
            linked=build(inputs,ctx.layout_region_masks);new=copy.deepcopy(old)
            if linked is None:new.pop('layout',None)
            else:new.setdefault('layout',{'title':'Layout','available':True,'note':None})['data']=linked.data
            b,after=score(c,old),score(c,new)
            lost=[x for x in b['classifications'] if x['link'] not in [y['link'] for y in after['classifications']]]
            print(json.dumps({'id':c['id'],'baseline':b,'candidate':after,'suppressed':lost},separators=(',',':')))
if __name__=='__main__':main()
