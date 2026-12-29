import sys,json,inspect,runpy,cv2,numpy as np,hashlib,time,resource,tracemalloc,subprocess,random,statistics
from pathlib import Path
from PIL import Image
import blindsight
from blindsight import context,extractor,image_relation
P=Path;root=P.cwd();out=root/'gray-context-study'
plan=runpy.run_path(str(out/'profile.py'),run_name='gray_profile_module')
def fast_gray(rgb):
 h,w=rgb.shape[:2];rows=max(1,262144//w)
 if rows>=h:return np.dot(rgb[..., :3],[0.299,0.587,0.114]).astype(np.uint8)
 return plan['chunk'](rgb,262144)
src=inspect.getsource(context.load_context)
old='gray = np.dot(rgb[..., :3], [0.299, 0.587, 0.114]).astype(np.uint8)'
assert src.count(old)==1
ns=dict(context.__dict__,_study_gray=fast_gray);exec(compile(src.replace(old,'gray = _study_gray(rgb)'),'<scratch-fast-gray>','exec'),ns)
variants={'baseline':context.load_context,'row256k-fast':ns['load_context']}
cv2.setNumThreads(1)
def use(v):
 extractor.load_context=variants[v];image_relation.load_context=variants[v];cv2.setRNGSeed(75632)
def digest(j):return hashlib.sha256(json.dumps(j,sort_keys=True,separators=(',',':')).encode()).hexdigest()
if len(sys.argv)>1 and sys.argv[1]=='worker':
 v,path=sys.argv[2:];use(v)
 rss0=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;tracemalloc.start();t=time.perf_counter_ns()
 d=blindsight.extract(path);ms=(time.perf_counter_ns()-t)/1e6
 _,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
 rss1=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;child=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
 d.source='input';j=d.to_json()
 print(json.dumps({'variant':v,'path':path,'wall_ms':ms,'parent_peak_RSS_KiB':rss1,'before_RSS_KiB':rss0,'child_max_RSS_KiB':child,'traced_peak_bytes':peak,'json_sha256':digest(j),'text_sha256':hashlib.sha256(d.to_text().encode()).hexdigest()}))
else:
 # Actual UI crop is known source rectangle, no semantic alignment claim.
 ui=P('adoption-study/rasters/ui-before.png');ui_after=P('adoption-study/rasters/ui-after.png')
 im=Image.open(ui).convert('RGB');patch=out/'ui-patch.png';im.crop((110,75,590,390)).save(patch)
 exif=Image.Exif();exif[274]=6;oriented=out/'orientation.jpg';im.save(oriented,exif=exif)
 tiff=out/'two-pages.tif';im.resize((100,120)).save(tiff,save_all=True,append_images=[im.resize((120,100))],compression='raw')
 cases=[
 ('display-oriented',lambda:blindsight.extract(str(oriented),modules=['stats','colors','regions'],coordinate_frame='display').to_json()),
 ('native-oriented',lambda:blindsight.extract(str(oriented),modules=['stats','colors','regions']).to_json()),
 ('crop-real',lambda:blindsight.extract(str(ui),modules=['stats','colors','regions'],crop=(.11,.13,.76,.81)).to_json()),
 ('icc-tagged',lambda:blindsight.extract('blindsight/tests/fixtures/icc/tagged-rgb.png',modules=['stats','colors','regions'],color_mode='icc-srgb').to_json()),
 ('key-alpha',lambda:blindsight.extract('palette-study/rasters/key.png',modules=['stats','colors','regions']).to_json()),
 ('selected-gif',lambda:blindsight.extract('palette-study/rasters/animated.gif',modules=['stats','colors','regions'],frame_index=1).to_json()),
 ('tiff-page',lambda:blindsight.extract(str(tiff),modules=['stats','colors','regions'],page_index=1).to_json()),
 ('locate-real-patch',lambda:blindsight.locate_image(str(patch),str(ui))),
 ('compare-real-ui-edit',lambda:blindsight.compare_images(str(ui_after),str(ui))),
 ('locate-negative',lambda:blindsight.locate_image(str(patch),'adoption-study/rasters/chart.png')),
 ]
 receipts=[]
 for name,fn in cases:
  vals=[]
  for v in variants:
   use(v)
   try:result=fn();result={'measured':True,'value':result}
   except (ValueError,RuntimeError) as e:result={'measured':False,'error':str(e).replace(str(root),'<workspace>')}
   # Neutral generated paths only; actual result internals unchanged.
   vals.append(result);receipts.append({'id':name,'variant':v,'result':result,'sha256':digest(result)})
  assert vals[0]==vals[1],name
  print(name,vals[0]['measured'],vals[0].get('value',{}).get('status'),flush=True)
 (out/'selector-pairwise-results.json').write_text(json.dumps(receipts,indent=2).replace(str(root),'<workspace>')+'\n')
 defaults=[('chart','adoption-study/rasters/chart.png'),('cdc','adoption-study/rasters/document.png'),('photo','palette-study/inputs/photo.jpg'),('bootstrap','palette-study/rasters/bootstrap-solid.png')]
 rows=[];r=random.Random(46814)
 for case,path in defaults:
  orders=[['baseline','row256k-fast'],['row256k-fast','baseline']];r.shuffle(orders)
  for i,order in enumerate(orders):
   for v in order:
    p=subprocess.run([sys.executable,'-I',__file__,'worker',v,path],capture_output=True,text=True,check=True)
    rows.append({'id':case,'pair':i,**json.loads(p.stdout)})
  vals=[x for x in rows if x['id']==case];assert len({x['json_sha256'] for x in vals})==len({x['text_sha256'] for x in vals})==1,case
  print(case,'default exact',[(x['variant'],round(x['wall_ms'],1),x['parent_peak_RSS_KiB']//1024,x['child_max_RSS_KiB']//1024) for x in vals],flush=True)
  (out/'default-results.json').write_text(json.dumps(rows,indent=2)+'\n')
