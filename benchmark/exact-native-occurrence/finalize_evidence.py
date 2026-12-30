from pathlib import Path
import json,gzip,hashlib,shutil,xml.etree.ElementTree as ET
dest=Path('../blindsight-occurrence-final/benchmark/exact-native-occurrence')
sha=lambda b:hashlib.sha256(b).hexdigest()
a=json.load(open('archive-manifest.json'))
r={}
for stack in ('current','legacy'):
 final=json.load(open(f'installed-{stack}-final.json'))
 prior=json.load(open(f'installed-{stack}-corrected.json'))
 assert final['rows']==prior['rows'] and final['tools']==prior['tools']
 before=json.load(open(f'apng-{stack}-corrected.json'));after=json.load(open(f'apng-{stack}-final.json'))
 assert before['rows']==after['rows']
 r[stack]=final
 for n in (f'installed-{stack}-final.json',):
  (dest/(n+'.gz')).write_bytes(gzip.compress(Path(n).read_bytes(),mtime=0))
 for n in (f'installed-{stack}-final.log',f'apng-{stack}-final.json'):
  (dest/n).write_text(Path(n).read_text().replace(str(Path.cwd().parent),'[study-root]'))
assert [x['exact']for x in r['current']['rows']]==[x['exact']for x in r['legacy']['rows']]
cov=json.load(open('coverage-apng.json'))
def junit(f):
 x=ET.parse(f).getroot();rows=list(x.iter('testcase'))
 return dict(total=len(rows),pass_=sum(not any(n.tag in ('failure','error','skipped')for n in v)for v in rows),skip=sum(any(n.tag=='skipped'for n in v)for v in rows),fail=sum(any(n.tag in ('failure','error')for n in v)for v in rows))
release={'source_commit':'ab8f2b4e26f35755a9811d1c905e1973508be775','source_tree':'3927df78733e7c3232ca6d17ab1715ea436185ed','historical_no_go_source':'6088ab201bcfacd169347853babe9eaa16524924','base':'d31132768c8fa7a802216f27af3c86135f56f49e','version':'0.48.0','current_tests':junit('full-current-apng.xml'),'legacy_tests':junit('full-legacy-apng.xml'),'coverage':cov['totals'],'checker_tests':11,'changed_code_gate':'passed against exact d3113276','archives':{k:{n:{a:b for a,b in v.items()if a!='members'}|{'members':len(v['members'])}for n,v in a[k].items()}for k in ('source','final')},'archive_member_changes':a['changes'],'runtime_files_exact':49,'distribution_checks':{'source':'passed','final':'passed'},'actual_final_installed':{'plans_per_stack':58,'stacks':{k:v['meta']for k,v in r.items()},'transports':['Python','CLI','MCP modern structured','MCP strict JSON-only','MCP legacy'],'exact_observations':580,'corrected_to_final_exact':True,'cross_stack_exact':True,'old_appearance_per_stack':48,'selected_appearance_transport_witnesses_per_stack':5,'unrelated_tool_schemas_exact':True},'apng_decode_calls':{'prior_query':1,'prior_reference':2,'corrected_query':0,'corrected_reference':0,'static_control':2},'publication':'not performed'}
(dest/'release-checks.json').write_text(json.dumps(release,indent=2)+'\n')
# Plain bracket placeholders preserve XML structure (verified exact testcase names/status).
for p in dest.glob('*.xml.gz'):ET.fromstring(gzip.decompress(p.read_bytes()))
# All evidence, including original frozen proof and corrected/final receipts.
files=sorted(p for p in dest.iterdir()if p.is_file()and p.name!='sha256.txt')
(dest/'sha256.txt').write_text(''.join(f'{sha(p.read_bytes())}  {p.name}\n'for p in files))
print(json.dumps(release,indent=2))
print('evidence manifests',len(files))
