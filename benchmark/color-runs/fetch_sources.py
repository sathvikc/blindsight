"""Download the exact public input bytes; do not silently replace a changed source."""
import hashlib
import json
from pathlib import Path
import urllib.request

sources = {
    "energy.svg": "https://upload.wikimedia.org/wikipedia/commons/e/ea/20221231_Energy_generation_in_the_United_States_-_Rhodium_Group.svg",
    "temperature.svg": "https://upload.wikimedia.org/wikipedia/commons/c/c4/Instrumental-Temperature-Record.svg",
    "line.svg": "https://upload.wikimedia.org/wikipedia/commons/4/47/Line_graph1-1.svg",
    "circuit.svg": "https://upload.wikimedia.org/wikipedia/commons/8/82/Poynting_vectors_of_DC_circuit.svg",
    "bulma-table.html": "https://versions.bulma.io/0.9.4/documentation/elements/table/",
    "bulma.min.css": "https://cdn.jsdelivr.net/npm/bulma@0.9.4/css/bulma.min.css",
    "bulma-LICENSE": "https://raw.githubusercontent.com/jgthms/bulma/0.9.4/LICENSE",
}
freeze = json.loads(Path("freeze.json").read_text())
Path("inputs").mkdir(exist_ok=True)
Path("rasters").mkdir(exist_ok=True)
for name, url in sources.items():
    path = Path("inputs", name)
    request = urllib.request.Request(url, headers={"User-Agent": "Blindsight reproducible public-image benchmark (https://github.com/sathvikc/blindsight)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read(2*1024*1024+1)
    actual = hashlib.sha256(data).hexdigest()
    if actual != freeze["source_sha256"][str(path)]:
        raise SystemExit(f"Frozen source changed: {name}: {actual}. Do not overwrite the benchmark.")
    path.write_bytes(data)
    print(name, len(data), actual)
