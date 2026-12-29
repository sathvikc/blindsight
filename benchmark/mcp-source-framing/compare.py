"""Compare valid source forms and deliberate malformed transport outcomes."""
import json,pathlib,gzip
P=pathlib.Path
def load(name):
    p=P(name)
    return json.loads(p.read_text() if p.exists() else gzip.decompress(P(name+".gz").read_bytes()))["results"]
a=load("probe-expanded-0.41.1.json")
b=load("probe-expanded-0.41.2.json")
def stripped(record):
    d=json.loads(record["result"]["content"][0]["text"])
    return {k:v for k,v in d.items() if k!="source"}
valid=["local","url","redirect","no-length","chunked","uri","bare","duplicate-identical","uri-upper-marker","uri-mime-param","uri-omitted-mime"]
bad_old=["truncated-declared","negative-length","conflicting-lengths","invalid-plus-length","both-framing","uri-without-base64-marker","uri-duplicate-marker","uri-unmarked-parameter"]
bad_always=["invalid-text-length","combined-conflict","declared-zero","chunked-truncated","oversize-header","oversize-stream","chunked-oversize","404","redirect-file","uri-invalid","uri-no-comma","uri-plain-percent","stall-short-test-timeout"]
for name in valid:
    assert not a[name]["result"]["isError"] and not b[name]["result"]["isError"]
    assert stripped(a[name])==stripped(b[name])==stripped(b["local"]),name
assert a["combined-identical"]["result"]["isError"] and not b["combined-identical"]["result"]["isError"]
assert stripped(b["combined-identical"])==stripped(b["local"])
for name in bad_old:
    assert not a[name]["result"]["isError"] and b[name]["result"]["isError"] and "structuredContent" not in b[name]["result"],name
for name in bad_always:
    assert a[name]["result"]["isError"] and b[name]["result"]["isError"] and "structuredContent" not in b[name]["result"],name
assert not a["slow-short-test-timeout"]["result"]["isError"] and not b["slow-short-test-timeout"]["result"]["isError"]
assert all(v["next_ping_ok"] for k,v in b.items() if "next_ping_ok" in v)
for k,v in b.items():
    if "parity" in v:
        assert a[k]["parity"] and v["parity"]
        for form in ("local","url","inline"):
            av=a[k][form]["result"];bv=v[form]["result"];assert av==bv,(k,form)
out={"existing_valid_unchanged":valid,"normalized_identical_combined_now_measured":True,"false_acceptance_refused_before_decode":bad_old,"existing_error_stays_error":bad_always,"slow_socket_timeout_policy_unchanged":True,"crop_and_locate_protocol_parity":sum("parity" in v for v in b.values()),"next_ping_all":True}
P("comparison.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out,indent=2))
