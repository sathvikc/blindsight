"""Fresh installed viewport contract and archived core parity (research only)."""
from __future__ import annotations
import importlib.util,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
A,B,BASE_WHEEL,NEW_WHEEL,OUT,ASSETS=map(lambda p:Path(p).resolve(),sys.argv[1:7])
spec=importlib.util.spec_from_file_location('previous_verify',HERE.parent/'region-retention/verify.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
manifest=json.loads((HERE/'freeze.json').read_text())
calls=[('measure_viewport_overlap',{'first':str(ASSETS/p['first']),'second':str(ASSETS/p['second']),'format':'json'}) for p in manifest['pairs']]
ta,ra,_=old.session(A,calls);tb,rb,_=old.session(B,calls)
assert ta==tb and ra==rb
# Actual previous public USWDS example, all installed entry points.
first,second=ROOT/'examples/viewport-overlap/first.png',ROOT/'examples/viewport-overlap/second.png'
params={'first':str(first),'second':str(second),'format':'json'}
_,la,_=old.session(A,[('measure_viewport_overlap',params)])
_,lb,_=old.session(B,[('measure_viewport_overlap',params)])
assert la==lb
expected=old.payload(lb[0])
assert expected['status']=='aligned' and expected['offset']==240
assert expected['first_overlap']==[0,240,1024,720] and expected['second_overlap']==[0,0,1024,480]
assert expected['matched_tiles']==118 and expected['eligible_tiles']==133
assert expected['excluded_fixed_tiles']==6
code='import json,sys,blindsight; print(json.dumps(blindsight.measure_viewport_overlap(*sys.argv[1:])))'
for target in (A,B):
    cli=json.loads(old.call_cli(target,[first,'--overlap-with',second,'-f','json']))
    result=json.loads(subprocess.check_output([sys.executable,'-c',code,str(first),str(second)],env=old.env(target),cwd=ASSETS,text=True))
    assert cli==result==expected
out={'actual_frozen_viewport_pairs_installed_mcp_exact':len(calls),'historical_uswds_python_cli_mcp_exact':True,
     'historical_uswds_offset':expected['offset'],'historical_uswds_matched_tiles':expected['matched_tiles'],
     'historical_uswds_eligible_tiles':expected['eligible_tiles'],'historical_uswds_excluded_fixed_tiles':expected['excluded_fixed_tiles']}
OUT.write_text(json.dumps(out,indent=2)+'\n')
print(out)
