import pathlib, json, subprocess, random, os,gzip
P=pathlib.Path(__file__).resolve().parent;py=pathlib.Path(os.environ["BLINDSIGHT_PYTHON"]); cases=json.loads(gzip.decompress((P/'frozen-cases.json.gz').read_bytes()))['cases']; out=P/'paired.jsonl'; rng=random.Random(1471)
with out.open('w') as f:
 for i in range(3):
  cc=list(cases);rng.shuffle(cc)
  for c in cc:
   modes=['baseline','direct'];rng.shuffle(modes)
   for mode in modes:
    a=subprocess.run([str(py),str(P/'worker.py'),c['id'],mode],capture_output=True,text=True,check=True);d=json.loads(a.stdout);d['repeat']=i;f.write(json.dumps(d)+'\n');f.flush(); print(c['id'],mode,round(d['after']['VmHWM']/1024,1),round(d['wall_ms']),len(d['reader']),flush=True)
