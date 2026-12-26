"""Reproduce the reviewed native-crop orientation contradiction correction.

Run against the actual pre-fix and corrected installed 0.26.0 wheels after
verify.py has regenerated the hash-checked public source derivatives.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import subprocess
import tempfile

import jsonschema
from verify import data, env_for, session


def get(bin_dir, env, name, args):
    _, replies, _ = session(bin_dir, env, [(name, args | {"format": "json"})])
    return data(replies[0])


async def official(bin_dir, env, good, expected, bad):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    async with stdio_client(StdioServerParameters(command=str(bin_dir/"blindsight-mcp"), env=env)) as (r,w):
        async with ClientSession(r,w) as client:
            init = await client.initialize()
            assert init.protocolVersion == "2025-06-18"
            valid = await client.call_tool("map_region", good)
            assert not valid.isError and valid.structuredContent == expected
            for args in bad:
                reply = await client.call_tool("map_region", args)
                assert reply.isError and reply.structuredContent is None


def main():
    from blindsight import map_region, __version__
    p=argparse.ArgumentParser()
    p.add_argument("--assets",type=Path,required=True)
    p.add_argument("--reviewed-bin",type=Path,required=True)
    p.add_argument("--reviewed-target",type=Path,required=True)
    p.add_argument("--candidate-bin",type=Path,required=True)
    p.add_argument("--candidate-target",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    assert __version__ == "0.26.0"
    work=args.assets/"generated"
    env=env_for(args.candidate_target); oldenv=env_for(args.reviewed_target)
    query=str(work/"bear-translation.png")
    reference=str(work/"oriented.jpg")
    loc=get(args.candidate_bin,env,"locate_image",{"query":query,"reference":reference})
    assert loc["status"]=="mapped"
    mapped=map_region(loc,[.2,.25,.65,.75])
    assert mapped["status"]=="mapped"
    native=get(args.candidate_bin,env,"inspect_region",{"source":reference,"modules":["stats"],**mapped["inspect_region"]})
    orientation=native["source_orientation"]
    assert orientation["code"]==6 and orientation["valid"] is True
    assert orientation["coordinate_frame"]=="encoded-image-normalized" and orientation["exif_applied"] is False
    assert orientation["encoded_size"]==orientation["decoded_size"]==loc["reference_size"]
    assert native["region"]["box_pixels"]==mapped["target_box_pixels"]
    region=[.25,.25,.75,.75]
    good={"location":loc,"region":region,"direction":"reference_to_query","crop":native}
    expected=map_region(**good)
    assert expected["status"]=="mapped" and map_region(**(good|{"crop":native["region"]}))==expected

    changes={
        "encoded-size":orientation|{"encoded_size":[5,5]},
        "decoded-size":orientation|{"decoded_size":[5,5]},
        "requested-display":orientation|{"requested_frame":"display"},
        "analyzed-size":orientation|{"analyzed_size":[5,5]},
        "applied-by":orientation|{"applied_by":"blindsight"},
        "missing-encoded":{k:v for k,v in orientation.items() if k!="encoded_size"},
        "missing-decoded":{k:v for k,v in orientation.items() if k!="decoded_size"},
        "missing-transform":{k:v for k,v in orientation.items() if k!="transform"},
        "wrong-display-size":orientation|{"display_size":orientation["encoded_size"]},
        "wrong-transform":orientation|{"transform":"identity"},
        "wrong-validity":orientation|{"valid":False},
        "wrong-code":orientation|{"code":8},
        "boolean-code":orientation|{"code":True},
        "analyzed-native-size":orientation|{"analyzed_size":orientation["encoded_size"]},
        "unused-application":orientation|{"applied_by":"none"},
    }
    bad=[good|{"crop":native|{"source_orientation":v}} for v in changes.values()]
    _,replies,_=session(args.reviewed_bin,oldenv,[("map_region",v|{"format":"json"}) for v in bad[:5]])
    assert all(data(r)["status"]=="mapped" for r in replies), replies
    # Check exactly the five peer mutations before correction, and the entire
    # supplied malformed matrix in the corrected Python/CLI/MCP interfaces.
    for v in bad:
        try:map_region(**v)
        except ValueError:pass
        else:raise AssertionError("contradictory orientation mapped")
    with tempfile.TemporaryDirectory() as directory:
        loc_file=Path(directory)/"location.json";crop_file=Path(directory)/"crop.json"
        loc_file.write_text(json.dumps(loc))
        command=[str(args.candidate_bin/"blindsight"),str(loc_file),"--map-region",*map(str,region),
                 "--map-direction","reference_to_query","--map-crop",str(crop_file),"-f","json"]
        crop_file.write_text(json.dumps(native))
        assert json.loads(subprocess.check_output(command,env=env,text=True))==expected
        for v in bad:
            crop_file.write_text(json.dumps(v["crop"]))
            cmd=subprocess.run(command,env=env,text=True,capture_output=True)
            assert cmd.returncode==1 and not cmd.stdout and "error: could not map region" in cmd.stderr
    for version,only in (("2024-11-05",False),("2025-03-26",False),("2025-06-18",False),("2025-06-18",True)):
        tools,reply,_=session(args.candidate_bin,env_for(args.candidate_target,only),
            [("map_region",v if only else v|{"format":"json"}) for v in [good,*bad]],version)
        assert data(reply[0])==expected
        assert reply[0].get("structuredContent")== (expected if version=="2025-06-18" else None)
        if only:jsonschema.validate(expected,next(t["outputSchema"] for t in tools if t["name"]=="map_region"))
        assert all(r["isError"] and "structuredContent" not in r for r in reply[1:])
    asyncio.run(official(args.candidate_bin,env_for(args.candidate_target,True),good,expected,bad))

    display=get(args.candidate_bin,env,"inspect_region",{"source":reference,"modules":["stats"],
        "coordinate_frame":"display","x0":.2,"y0":.2,"x1":.8,"y1":.8})
    try:map_region(**(good|{"crop":display}))
    except ValueError:pass
    else:raise AssertionError("display crop mapped")
    untagged_ref=str(work/"wildlife-bear.png")
    untagged_loc=get(args.candidate_bin,env,"locate_image",{"query":query,"reference":untagged_ref})
    forward=map_region(untagged_loc,[.2,.25,.65,.75])
    untagged=get(args.candidate_bin,env,"inspect_region",{"source":untagged_ref,"modules":["stats"],**forward["inspect_region"]})
    assert "source_orientation" not in untagged
    assert map_region(untagged_loc,region,crop=untagged,direction="reference_to_query")["status"]=="mapped"
    report={"reviewed_commit":"02bf7f961ff11242de034c7ec1834d4109463787",
            "reviewed_accepted_peer_mutations":list(changes)[:5],
            "corrected_refused_mutations":list(changes),
            "native_tagged_orientation":orientation,
            "native_tagged_and_bare_region_control_equal":True,
            "untagged_native_accepted":True,"display_refused":True,
            "python_cli_and_four_mcp_modes":True,"official_sdk_strict":True}
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__=="__main__":main()
