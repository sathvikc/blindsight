"""Actual separately installed selected contexts/pairwise/default outputs."""
import sys,json,subprocess,hashlib
from pathlib import Path
P=Path
if len(sys.argv)>1 and sys.argv[1]=='worker':
 import cv2,blindsight
 cv2.setNumThreads(1);cv2.setRNGSeed(75632)
 out=P.cwd()/'gray-context-study';ui=P('adoption-study/rasters/ui-before.png');after=P('adoption-study/rasters/ui-after.png')
 d={'display-oriented':lambda:blindsight.extract(str(out/'orientation.jpg'),modules=['stats','colors','regions'],coordinate_frame='display').to_json(),
 'native-oriented':lambda:blindsight.extract(str(out/'orientation.jpg'),modules=['stats','colors','regions']).to_json(),
 'crop-real':lambda:blindsight.extract(str(ui),modules=['stats','colors','regions'],crop=(.11,.13,.76,.81)).to_json(),
 'icc-tagged':lambda:blindsight.extract('blindsight/tests/fixtures/icc/tagged-rgb.png',modules=['stats','colors','regions'],color_mode='icc-srgb').to_json(),
 'key-alpha':lambda:blindsight.extract('palette-study/rasters/key.png',modules=['stats','colors','regions']).to_json(),
 'selected-gif':lambda:blindsight.extract('palette-study/rasters/animated.gif',modules=['stats','colors','regions'],frame_index=1).to_json(),
 'tiff-page':lambda:blindsight.extract(str(out/'two-pages.tif'),modules=['stats','colors','regions'],page_index=1).to_json(),
 'locate-real-patch':lambda:blindsight.locate_image(str(out/'ui-patch.png'),str(ui)),
 'compare-real-ui-edit':lambda:blindsight.compare_images(str(after),str(ui)),
 'locate-negative':lambda:blindsight.locate_image(str(out/'ui-patch.png'),'adoption-study/rasters/chart.png')}
 defaults={'default-chart':'adoption-study/rasters/chart.png','default-cdc':'adoption-study/rasters/document.png','default-photo':'palette-study/inputs/photo.jpg','default-bootstrap':'palette-study/rasters/bootstrap-solid.png'}
 for k,v in defaults.items():d[k]=lambda path=v:blindsight.extract(path).to_json()
 k=sys.argv[2];result=d[k]();print(json.dumps(result,sort_keys=True).replace(str(P.cwd()),'<workspace>'))
else:
 old,new=[P(x).absolute() for x in sys.argv[1:]]
 cases=('display-oriented','native-oriented','crop-real','icc-tagged','key-alpha','selected-gif','tiff-page','locate-real-patch','compare-real-ui-edit','locate-negative','default-chart','default-cdc','default-photo','default-bootstrap')
 rows=[]
 for i in cases:
  vals=[json.loads(subprocess.check_output([str(env),'-I',__file__,'worker',i],text=True)) for env in (old,new)]
  assert vals[0]==vals[1],i
  rows.append({'id':i,'identical':True,'sha256':hashlib.sha256(json.dumps(vals[0],sort_keys=True,separators=(',',':')).encode()).hexdigest(),'value':vals[0]})
  print(i,vals[0].get('status'),flush=True)
 P('gray-context-study/installed-workflows-results.json').write_text(json.dumps(rows,indent=2)+'\n')
