"""Prove unchanged existing CLI descriptor output and read_text line evidence."""
import hashlib,json,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve();base=Path(sys.argv[2]).resolve();candidate=Path(sys.argv[3]).resolve();out=Path(sys.argv[4]);exe=sys.executable
cases={}
for sub in ('','holdout'):
    for image in sorted((root/sub/'rasters').glob('*.png')):
        rec={}
        for name,options in [('default',[]),('engine',['-m','ocr','--ocr-order','engine','--ocr-word-extents','--ocr-word-limit','2000'])]:
            args=[exe,'-m','blindsight',str(image),'-f','json',*options]
            before=json.loads(subprocess.check_output(args,cwd=base,text=True));after=json.loads(subprocess.check_output(args,cwd=candidate,text=True));assert before==after,(image,name)
            if name=='engine':
                o=before['modules']['ocr']['data'];code='import sys; from blindsight.mcp_server import _tool_read_text; print(_tool_read_text({"source":sys.argv[1],"ocr_order":"engine","include_positions":True}))'
                text=subprocess.check_output([exe,'-c',code,str(image)],cwd=base,text=True)
                positions=text.split('--- line positions (fractions of image) ---\n')[-1].splitlines()
                expect=[f'({b["x0"]:.3f},{b["y0"]:.3f})-({b["x1"]:.3f},{b["y1"]:.3f}) "{b["text"]}"' for b in o['line_boxes']]
                assert positions==expect,(image,'actual read_text line boxes')
                rec['read_text_line_positions_equal']=len(expect)
            before['source']=image.name
            rec[name+'_sha256']=hashlib.sha256(json.dumps(before,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        cases[image.name]=rec;out.write_text(json.dumps(cases,indent=2)+'\n');print(image.name,rec,flush=True)
