"""Validate recorded scores against raw module outputs and aggregate evidence."""
from collections import Counter
import json
from pathlib import Path
from probe import score

HERE=Path(__file__).parent
manifest=json.loads((HERE/"manifest.json").read_text())
cases={c["id"]:c for c in manifest["cases"]}
for split,name in (("dev","development"),("confirm","confirmation")):
    rows=json.loads((HERE/(name+".json")).read_text())
    assert {r["id"] for r in rows}=={c["id"] for c in cases.values() if c["split"]==split}
    assert len(rows)==9
    totals=Counter()
    for r in rows:
        c=cases[r["id"]]
        assert r["ocr_available"] and r["tables_available"]
        assert score(c,r["ocr"],r["tables"])==r["metrics"]
        assert not r["ocr"]["word_boxes_truncated"]
        f=Counter(v["state"] for v in r["metrics"]["flat"])
        a=Counter(v["state"] for v in r["metrics"]["association"])
        same_extra=sum(v["state"]=="wrong_or_ambiguous_numeric" and
                       v["target"]["value"] in v["nearby"] for v in r["metrics"]["flat"])
        totals.update(f)
        print(split,r["id"],dict(f),"same exact token with extras",same_extra,
              "association",dict(a),"tables",r["tables"]["count"])
    print(split,"total flat",dict(totals))
