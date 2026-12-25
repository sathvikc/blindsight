"""Recreate RGB conversion and official PDF render, no endpoint/axis tuning."""
from pathlib import Path
import subprocess,hashlib,json
from PIL import Image
for manifest in ('source-pages.json','image-sources.json'):
    for row in json.loads(Path(manifest).read_text()):
        if 'file' in row:
            assert hashlib.sha256(Path(row['file']).read_bytes()).hexdigest()==row['sha256'],row['file']
for src,num,name in [('eia.pdf',24,'eia-page24'),('justice.pdf',19,'justice-page19'),('justice.pdf',20,'justice-page20')]:
    subprocess.run(['pdftoppm','-f',str(num),'-l',str(num),'-r','144','-png','-singlefile',src,name],check=True)
for name in ('statcan-f1','statcan-f2','statcan-f3','statcan-f4'):
    Image.open(name+'.gif').convert('RGB').save(name+'.png')
