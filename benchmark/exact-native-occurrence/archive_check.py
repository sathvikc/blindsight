from pathlib import Path
import sys,hashlib,json,zipfile,tarfile
def sha(b):return hashlib.sha256(b).hexdigest()
def wheel(path):
 with zipfile.ZipFile(path)as z:return {x.filename:{'sha256':sha(z.read(x)), 'mode':(x.external_attr>>16)&0o777, 'bytes':x.file_size}for x in z.infolist()if not x.is_dir()}
def sd(path):
 with tarfile.open(path,'r:gz')as z:return {x.name.split('/',1)[1]:{'sha256':sha(z.extractfile(x).read()),'mode':x.mode&0o777,'bytes':x.size}for x in z.getmembers()if x.isfile()}
def archive(directory):
 w=next(directory.glob('*.whl'));s=next(directory.glob('*.tar.gz'))
 return {'wheel':{'sha256':sha(w.read_bytes()),'bytes':w.stat().st_size,'members':wheel(w)},'sdist':{'sha256':sha(s.read_bytes()),'bytes':s.stat().st_size,'members':sd(s)}}
def main():
 source,final,repo=map(Path,sys.argv[1:4]);a,b=archive(source),archive(final);runtime={str(p.relative_to(repo)):sha(p.read_bytes())for p in (repo/'blindsight').rglob('*.py')}
 for artifact in (a,b):
  for kind in ('wheel','sdist'):
   m=artifact[kind]['members'];assert not any(x.startswith(('benchmark/','evidence/'))for x in m)
   for path,hash_ in runtime.items():assert m[path]['sha256']==hash_,(kind,path)
 for kind in ('wheel','sdist'):
  x,y=a[kind]['members'],b[kind]['members'];assert set(x)==set(y),kind
  changed=[p for p in x if x[p]!=y[p]]
  expected={'wheel':{'blindsight-0.48.0.dist-info/METADATA','blindsight-0.48.0.dist-info/RECORD'},'sdist':{'README.md','PKG-INFO','blindsight.egg-info/PKG-INFO'}}[kind]
  assert set(changed)<=expected,(kind,changed)
  print(kind,len(x),changed)
 result={'source':a,'final':b,'runtime_files':len(runtime),'runtime_member_hashes':runtime,'changes':{k:[p for p in a[k]['members']if a[k]['members'][p]!=b[k]['members'][p]]for k in ('wheel','sdist')}}
 Path('archive-manifest.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
