"""Verify the recorded installed malformed-orientation comparisons."""
from pathlib import Path
import gzip,json

root=Path(__file__).parent
summary={}
for version in (13,10):
    def read(kind):
        with gzip.open(root/f"ifd0-{kind}-{version}.jsonl.gz","rt") as stream:
            return [json.loads(line) for line in stream]
    before,after=read("old"),read("new")
    assert len(before)==len(after)==54
    valid=malformed=old_full=old_crop=0
    for old,new in zip(before,after):
        assert old["id"]==new["id"] and old["valid"]==new["valid"]
        assert old["native"]==new["native"] and old["native_crop"]==new["native_crop"],old["id"]
        if old["valid"]:
            valid+=1
            assert old["display"]==new["display"] and old["display_crop"]==new["display_crop"] and new["display"]["ok"],old["id"]
        else:
            malformed+=1
            old_full+=old["display"]["ok"];old_crop+=old["display_crop"]["ok"]
            assert not new["display"]["ok"] and not new["display_crop"]["ok"],old["id"]
    assert (valid,malformed,old_full,old_crop)==(18,36,27,27)
    summary[str(version)]=dict(valid_display_exact=valid,malformed_cases=malformed,old_malformed_accepted_full=old_full,old_malformed_accepted_crop=old_crop,new_malformed_accepted_full=0,new_malformed_accepted_crop=0,native_full_and_crop_exact=54)
print(json.dumps(summary,indent=2))
