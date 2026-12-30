from pathlib import Path
import zipfile,tarfile,hashlib,json,re,sys
P=Path(__file__).resolve().parent;repo=Path('../blindsight-0471');sha=lambda b:hashlib.sha256(b).hexdigest()
def inspect(directory):
 d=P/directory;w=next(d.glob('*.whl'));s=next(d.glob('*.tar.gz'))
 with zipfile.ZipFile(w) as z:
  wheel={i.filename:{'sha256':sha(z.read(i)), 'mode':i.external_attr>>16,'bytes':i.file_size}for i in z.infolist() if not i.is_dir()}
 with tarfile.open(s) as t:
  sdist={str(Path(i.name).relative_to(Path(i.name).parts[0])):{'sha256':sha(t.extractfile(i).read()),'mode':i.mode,'bytes':i.size}for i in t if i.isfile()}
  assert not any(Path(n).parts[0]in ('benchmark','evidence','examples','.github') for n in sdist)
 return {'wheel':{'name':w.name,'bytes':w.stat().st_size,'sha256':sha(w.read_bytes()),'members':wheel},'sdist':{'name':s.name,'bytes':s.stat().st_size,'sha256':sha(s.read_bytes()),'members':sdist}}
old,new,final=map(inspect,['dist-old','dist-candidate','dist-final'])
runtime=lambda a:{n:v for n,v in a['wheel']['members'].items() if n.startswith('blindsight/')}
a,b=runtime(old),runtime(new);assert len(a)==len(b)==49 and set(a)==set(b)
changed=[p for p in sorted(a) if a[p]!=b[p]];assert changed==['blindsight/__init__.py','blindsight/color_connectivity.py','blindsight/pixel_changes.py'],changed
for n,v in b.items():assert sha((repo/n).read_bytes())==v['sha256'],n
for k in ('wheel','sdist'):assert new[k]['members']==final[k]['members'],k
(Path('archive-manifest.json')).write_text(json.dumps({'rebuilt_old':old,'tested_source':new,'final_evidence_rebuild':final,'changed_runtime_paths':changed,'source_final_member_content_modes_equal':True},indent=2)+'\n');print('49 runtime files, changed',changed,'source/final wheels and sdists member content+mode exact')
for label,v in [('rebuilt old',old),('tested source',new),('final evidence rebuild',final)]:print(label,[(k,v[k]['bytes'],v[k]['sha256'],len(v[k]['members'])) for k in ('wheel','sdist')])
