from pathlib import Path
import json,sys
P=Path(__file__).resolve().parent;ns={'__file__':str(P/'installed.py')};code=(P/'installed.py').read_text().split('\noldcur,oldleg,newcur,newleg=')[0];exec(compile(code,'installed-check-helpers','exec'),ns)
plans={p['id']:p for p in json.loads((P/'api-freeze.json').read_text())['plans']};source={r['id']:r for r in json.loads((P/'installed-results.json').read_text())};records=[]
for lane,exe in zip(('new_current','new_legacy'),map(lambda x:Path(x).absolute(),sys.argv[1:3])):
 for id in ('large-None','large-1','alpha-first-refused','alpha-second-refused','ordinary-exact','single-hit','single-miss','edge','measure_color_regions'):
  observed=ns['five'](exe,plans[id]);expected=source[id]['environments'][lane];assert observed==expected,(id,lane);records.append({'lane':lane,'id':id,'all_five_payloads_exact_source_wheel':True,'payload':observed})
(P/'final-replay-results.json').write_text(json.dumps(records,indent=2)+'\n');print(len(records),'final wheel plan/stack checks, five interfaces each exact source wheel')
