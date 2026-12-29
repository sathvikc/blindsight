"""Fetch exact public sources or fail. Run in a disposable fixture directory."""
import hashlib,json,subprocess,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
frozen=json.loads((root/'frozen.json').read_text())
urls={
 'pricing.html':'https://getbootstrap.com/docs/5.3/examples/pricing/',
 'checkout.html':'https://getbootstrap.com/docs/5.3/examples/checkout/',
 'pricing.css':'https://getbootstrap.com/docs/5.3/examples/pricing/pricing.css',
 'checkout.css':'https://getbootstrap.com/docs/5.3/examples/checkout/checkout.css',
 'bootstrap.min.css':'https://getbootstrap.com/docs/5.3/dist/css/bootstrap.min.css',
 'bootstrap-logo.svg':'https://getbootstrap.com/docs/5.3/assets/brand/bootstrap-logo.svg',
 'fw9.pdf':'https://www.irs.gov/pub/irs-pdf/fw9.pdf',
 'f1040.pdf':'https://www.irs.gov/pub/irs-pdf/f1040.pdf',
}
Path('inputs').mkdir(exist_ok=True);Path('rasters').mkdir(exist_ok=True)
for path,digest in frozen['source_sha256'].items():
 data=urllib.request.urlopen(urls[Path(path).name],timeout=60).read()
 if hashlib.sha256(data).hexdigest()!=digest:raise SystemExit(f'Changed source {path}; do not substitute')
 Path(path).write_bytes(data)
for n in ('fw9','f1040'):
 subprocess.run(['pdftoppm','-f','1','-l','1','-r','150','-png','-singlefile','inputs/'+n+'.pdf','rasters/'+n],check=True)
 subprocess.run(['pdftotext','-f','1','-l','1','-bbox-layout','inputs/'+n+'.pdf',n+'.xml'],check=True)
