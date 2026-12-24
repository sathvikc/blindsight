"""Score literal cells at exact row/column positions and expected receipt lines."""
import collections,csv,json,statistics,sys
from pathlib import Path


def evaluate(row):
    expected=row.get("cells")
    if expected:
        tables=row["table"]["tables"]
        cells=tables[0]["cells"] if len(tables)==1 else None
        matched=bool(cells and len(cells)==len(expected) and all(len(a)==len(b) for a,b in zip(cells,expected)))
        total=sum(map(len,expected))
        pairs=[(a,b) for ar,br in zip(expected,cells or []) for a,b in zip(ar,br)] if matched else []
        amounts=[(a,b) for a,b in pairs if any(c.isdigit() for c in a) and "." in a]
        return dict(family="table",correct=sum(a==b for a,b in pairs),total=total,
                    exact=int(cells==expected),amount_correct=sum(a==b for a,b in amounts),
                    amount_total=sum("." in a and any(c.isdigit() for c in a) for row in expected for a in row),
                    wrong_amount=sum(a!=b and bool(b) for a,b in amounts),
                    false_positive=0,disagreement=0,ms=row.get("table_ms"),actual=json.dumps(cells))
    if "lines" in row:
        lines=row["ocr"]["lines"];target="Total "+row["amount"]
        candidates=[x for x in lines if x.startswith("Total ")]
        return dict(family="ocr",correct=sum(x in lines for x in row["lines"]),total=len(row["lines"]),
                    exact=int(all(x in lines for x in row["lines"])),
                    amount_correct=int(target in lines),amount_total=1,
                    wrong_amount=int(bool(candidates) and target not in candidates),
                    false_positive=0,disagreement=int(bool(row["ocr"].get("numeric_disagreements"))),
                    ms=row.get("ocr_ms"),actual=json.dumps(lines))
    return dict(family="negative",correct=0,total=0,exact=int(not row["table"]["count"] and not row["ocr"]["text"]),
                amount_correct=0,amount_total=0,wrong_amount=0,
                false_positive=int(bool(row["table"]["count"] or row["ocr"]["text"])),
                disagreement=int(bool(row["ocr"].get("numeric_disagreements"))),
                ms=None,actual=json.dumps([row["table"]["count"],row["ocr"]["text"]]))


def main():
    src=Path(sys.argv[1]); out=Path(sys.argv[2]); rows=[]
    for r in json.loads(src.read_text()):
        result=evaluate(r)
        rows.append(dict(file=r["file"],kind=r["kind"],sha256=r["sha256"],**result))
    with out.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    groups=collections.defaultdict(list)
    for row in rows:groups[row["family"]].append(row)
    for name,values in groups.items():
        sums={k:sum(r[k] for r in values) for k in ("correct","total","exact","amount_correct","amount_total","wrong_amount","false_positive","disagreement")}
        print(name,len(values),sums,"median_ms",statistics.median(r["ms"] for r in values if r["ms"] is not None) if any(r["ms"] is not None for r in values) else None)
if __name__=="__main__":main()
