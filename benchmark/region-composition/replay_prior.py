"""Replay unchanged committed 0.25.0 evidence on installed baseline/candidate."""
from __future__ import annotations
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import tempfile
from verify import ROOT, env_for, session, data


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--baseline-bin",type=Path,required=True)
    p.add_argument("--candidate-bin",type=Path,required=True)
    p.add_argument("--candidate-target",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    ex=ROOT/"examples";img=ex/"images";view=ex/"viewport-overlap"
    rows=[
        ("receipt","describe_image",{"source":str(img/"receipt.png"),"modules":["ocr","tables"],"ocr_order":"engine"},
         [str(img/"receipt.png"),"-m","ocr,tables","--ocr-order","engine"]),
        ("qr","describe_image",{"source":str(img/"qr_code.png"),"modules":["codes"]},
         [str(img/"qr_code.png"),"-m","codes"]),
        ("diagram","describe_image",{"source":str(ex/"scoped-diagram"/"whole.png"),"modules":["diagram","containment","scoped_diagram"]},
         [str(ex/"scoped-diagram"/"whole.png"),"-m","diagram,containment,scoped_diagram"]),
        ("animation","describe_image",{"source":str(ex/"animation-frames"/"status.gif"),"modules":["stats","colors"],"frame_index":2},
         [str(ex/"animation-frames"/"status.gif"),"-m","stats,colors","--frame-index","2"]),
        ("oriented","describe_image",{"source":str(ex/"display-coordinates"/"order-encoded.jpg"),"modules":["stats","colors"],"coordinate_frame":"display"},
         [str(ex/"display-coordinates"/"order-encoded.jpg"),"-m","stats,colors","--coordinate-frame","display"]),
        ("crop-display","inspect_region",{"source":str(ex/"display-coordinates"/"order-encoded.jpg"),"modules":["stats","colors"],
         "coordinate_frame":"display","x0":.1,"y0":.1,"x1":.9,"y1":.75},None),
        ("viewport-positive","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"second.png")},
         [str(view/"first.png"),"--overlap-with",str(view/"second.png")]),
        ("viewport-identical","measure_viewport_overlap",{"first":str(view/"first.png"),"second":str(view/"first.png")},
         [str(view/"first.png"),"--overlap-with",str(view/"first.png")]),
    ]
    evidence=json.load(gzip.open(ROOT/"benchmark"/"mcp-structured-evidence"/"frozen-results.json.gz","rt"))
    calls=[(tool,params|{"format":"json"}) for _,tool,params,_ in rows]
    oldenv=env_for();newenv=env_for(args.candidate_target)
    _,old,_=session(args.baseline_bin,oldenv,calls)
    _,new,_=session(args.candidate_bin,newenv,calls)
    assert old==new
    code="""import json,sys,blindsight
tool,params=json.loads(sys.argv[1])
if tool=='describe_image': result=blindsight.extract(params.pop('source'),**params).to_json()
else:result=getattr(blindsight,tool)(**params)
print(json.dumps(result))
"""
    report={}
    for (name,tool,params,flags),result in zip(rows,new):
        actual=data(result)
        if flags:
            for bin_dir,env in ((args.baseline_bin,oldenv),(args.candidate_bin,newenv)):
                cli=json.loads(subprocess.check_output([str(bin_dir/"blindsight"),*flags,"-f","json"],env=env,text=True))
                py=json.loads(subprocess.check_output([str(args.baseline_bin/"python"),"-c",code,json.dumps([tool,params])],env=env,text=True))
                assert cli==py==actual,(name,"installed entrypoint mismatch")
        canonical=dict(actual)
        if "source" in params:
            source=params["source"];canonical["source"]=canonical["source"].replace(source,Path(source).name,1)
        assert canonical==evidence[name]["data"],(name,"historical frozen payload mismatch")
        report[name]={"exact_frozen_payload":True,"python_cli_parity":flags is not None}
    # New tool keeps its ordinary compact text behavior on every revision,
    # while strict JSON-only mode refuses explicit text.
    current=json.load(gzip.open(Path(__file__).parent/"frozen-results.json.gz","rt"))
    loc=current[0]["location"];region=current[0]["mapping"]["source_bbox"]
    call=("map_region",{"location":loc,"region":region})
    text=None
    for version in ("2024-11-05","2025-03-26","2025-06-18"):
        _,reply,_=session(args.candidate_bin,newenv,[call],version)
        value=reply[0]
        assert not value["isError"] and "structuredContent" not in value
        if text is None:text=value["content"][0]["text"]
        else:assert text==value["content"][0]["text"]
    with tempfile.TemporaryDirectory() as temp:
        saved=Path(temp)/"location.json";saved.write_text(json.dumps(loc))
        cli=subprocess.check_output([str(args.candidate_bin/"blindsight"),str(saved),"--map-region",*map(str,region)],env=newenv,text=True)
        assert cli==text+"\n"
    _,reply,_=session(args.candidate_bin,env_for(args.candidate_target,True),
                      [("map_region",call[1]|{"format":"text"})])
    assert reply[0]["isError"] and "structuredContent" not in reply[0]
    report["map_region_text"]={"identical_all_three_protocols_and_cli":True,
        "text_bytes":len(text.encode()),"strict_explicit_text_refused":True}
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__=="__main__":main()
