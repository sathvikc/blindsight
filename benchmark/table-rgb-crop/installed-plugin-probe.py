from pathlib import Path
import json,sys,inspect,hashlib,os
target=os.environ["BLINDSIGHT_TABLE_TARGET"];sys.path.insert(0,target)
from PIL import PngImagePlugin,JpegImagePlugin
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P.parent/'owned-rgb-copy/plugin-fixture'));import blindsight
from blindsight.modules import tables
mode=sys.argv[1];assert blindsight.__version__=={'old':'0.46.1','new':'0.46.2'}[mode];assert Path(blindsight.__file__).resolve().is_relative_to(Path(target).resolve());orig=tables._cell_texts;results=[]
for path in (P/'rasters/bootstrap-standard.png',P/'selector-controls/native.jpg'):
 p=[]
 for f in (orig,):
  tables._cell_texts=f; d=blindsight.extract(path,modules=['tables','rgb_owned_probe'],enable_plugins=True);probe=d.get('rgb_owned_probe');assert probe.available;assert all(probe.data[x] for x in ('visual_same_pil','mutation_visible_in_pil','rgb_unchanged','gray_unchanged','gray_mutation_independent','rgb_readonly','gray_writeable','fp_closed_or_detached'));p.append({'json':hashlib.sha256(json.dumps(d.to_json(),sort_keys=True).encode()).hexdigest(),'probe':probe.data})
 results.append({'file':path.name,'proof':p[0]})
print(json.dumps(results,indent=2))
