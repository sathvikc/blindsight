"""Fetch only the frozen licensed holdout sources, then render blank SSA p5."""
import hashlib,json,subprocess,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
frozen=json.loads((root/'frozen.json').read_text())
urls={
 'mdn-LICENSE':'https://raw.githubusercontent.com/mdn/learning-area/main/LICENSE',
 'mdn-css-LICENSE':'https://raw.githubusercontent.com/mdn/css-examples/main/LICENSE',
 'mdn-firstform.html':'https://raw.githubusercontent.com/mdn/learning-area/main/html/forms/your-first-HTML-form/first-form.html',
 'mdn-responsive.html':'https://raw.githubusercontent.com/mdn/css-examples/main/learn/tasks/rwd/rwd-download.html',
 'mdn-styles.css':'https://raw.githubusercontent.com/mdn/css-examples/main/learn/tasks/styles.css',
 'ssa.pdf':'https://www.ssa.gov/forms/ss-5.pdf',
}
Path('inputs').mkdir(exist_ok=True);Path('rasters').mkdir(exist_ok=True)
for path,digest in frozen['source_sha256'].items():
 data=urllib.request.urlopen(urls[Path(path).name],timeout=60).read()
 if hashlib.sha256(data).hexdigest()!=digest:raise SystemExit(f'Changed source {path}; do not substitute')
 Path(path).write_bytes(data)
subprocess.run(['pdftoppm','-f','5','-l','5','-r','150','-png','-singlefile','inputs/ssa.pdf','rasters/ssa'],check=True)
subprocess.run(['pdftotext','-f','5','-l','5','-bbox-layout','inputs/ssa.pdf','ssa.xml'],check=True)
