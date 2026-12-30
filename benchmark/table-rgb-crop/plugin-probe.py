from pathlib import Path
import json,sys,inspect,hashlib
from PIL import PngImagePlugin,JpegImagePlugin
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P.parent/'owned-rgb-copy/plugin-fixture'));import blindsight
from blindsight.modules import tables
orig=tables._cell_texts;s=inspect.getsource(orig);needle='ctx.visual_pil.convert("RGB").crop((';g=dict(tables.__dict__,_classes=(PngImagePlugin.PngImageFile,JpegImagePlugin.JpegImageFile));exec(s.replace(needle,'(ctx.visual_pil if type(ctx.visual_pil) in _classes and ctx.visual_pil.mode=="RGB" else ctx.visual_pil.convert("RGB")).crop(('),g);direct=g['_cell_texts'];results=[]
for path in (P/'rasters/bootstrap-standard.png',P/'selector-controls/native.jpg'):
 p=[]
 for f in (orig,direct):
  tables._cell_texts=f; d=blindsight.extract(path,modules=['tables','rgb_owned_probe'],enable_plugins=True);probe=d.get('rgb_owned_probe');assert probe.available;assert all(probe.data[x] for x in ('visual_same_pil','mutation_visible_in_pil','rgb_unchanged','gray_unchanged','gray_mutation_independent','rgb_readonly','gray_writeable','fp_closed_or_detached'));p.append({'json':hashlib.sha256(json.dumps(d.to_json(),sort_keys=True).encode()).hexdigest(),'probe':probe.data})
 assert p[0]==p[1];results.append({'file':path.name,'proof':p[0]})
print(json.dumps(results,indent=2))
