"""Independent-review followup: literal cross-IFD interval aliases."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from blindsight import extract
from blindsight.mcp_server import _extract_from_source

HERE=Path(__file__).resolve().parent
old,target,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
test_spec=importlib.util.spec_from_file_location("test_tiff_pages",HERE.parents[1]/"tests/test_tiff_pages.py")
fixtures=importlib.util.module_from_spec(test_spec);test_spec.loader.exec_module(fixtures)
wire_spec=importlib.util.spec_from_file_location("wire",HERE.parent/"region-retention/verify.py")
wire=importlib.util.module_from_spec(wire_spec);wire_spec.loader.exec_module(wire)
mutations=[
    "selected-strip-earlier-ifd","selected-payload-earlier-ifd",
    "earlier-strip-later-ifd","earlier-payload-later-ifd",
    "selected-strip-earlier-strip","selected-payload-earlier-payload",
    "selected-strip-earlier-payload","selected-payload-earlier-strip",
    "selected-payload-same-page-payload","selected-strip-same-page-payload",
    "selected-next-earlier-strip",
]
rows=[];calls=[]
with tempfile.TemporaryDirectory() as t:
    temp=Path(t)
    for mutant in mutations:
        p=fixtures._alias_source(temp,mutant)
        before=hashlib.sha256(p.read_bytes()).hexdigest()
        script=("import sys,json,hashlib;from blindsight.context import load_context;"
                "c=load_context(sys.argv[1],composite_alpha=True,page_index=1);"
                "print(json.dumps({'pixels':list(c.visual_pil.convert('L').tobytes())}))")
        prior=subprocess.run([sys.executable,"-c",script,str(p)],cwd=temp,
                             env=dict(os.environ,PYTHONPATH=str(old)),text=True,capture_output=True)
        row={'mutation':mutant,'sha256':before,'prior_accepted':prior.returncode==0}
        if prior.returncode==0:row['prior_pixels']=json.loads(prior.stdout)['pixels']
        else:row['prior_error']=prior.stderr.splitlines()[-1] if prior.stderr else 'refused'
        for name,method in [('overview',lambda:extract(str(p),page_index=1,modules=['colors'])),
                            ('crop',lambda:_extract_from_source(str(p),page_index=1,modules=['colors'],crop=(0,0,1,1)))]:
            try:method()
            except ValueError as e:assert "overlap" in str(e);row[name+'_refusal']=str(e)
            else:raise AssertionError((mutant,name))
        cli=subprocess.run([str(target/'bin/blindsight'),str(p),'--page-index','1','-m','colors'],
                           env=wire.env(target),capture_output=True,text=True)
        assert cli.returncode!=0 and not cli.stdout.strip() and 'overlap' in cli.stderr
        row['cli_refused']=True
        for name in ('describe_image','inspect_region','read_text'):
            args={'source':str(p),'page_index':1}
            if name!='read_text':args|={'modules':['colors'],'format':'json'}
            if name=='inspect_region':args|={'x0':0,'y0':0,'x1':1,'y1':1}
            calls.append((name,args))
        first=extract(str(p),page_index=0,modules=['colors'])
        assert first.source_page['ifd_index']==0
        row['page_zero_selected_without_following_later_directory']=True
        assert hashlib.sha256(p.read_bytes()).hexdigest()==before
        rows.append(row)
    assert rows[0]['prior_accepted'] and rows[0]['prior_pixels']!=[99]*16,rows[0]
    for strict in (False,True):
        _,results,_=wire.session(target,calls,strict=strict)
        assert len(results)==len(calls) and all(x['isError'] and 'overlap' in x['content'][0]['text'] for x in results)
out.write_text(json.dumps({'cases':rows,'corrected_python_overview_and_crop_refusals':len(rows)*2,
                           'corrected_cli_refusals':len(rows),'corrected_normal_strict_mcp_refusals':len(calls)*2},indent=2)+'\n')
print('prior accepted',sum(x['prior_accepted'] for x in rows),'of',len(rows),'all corrected refused')
