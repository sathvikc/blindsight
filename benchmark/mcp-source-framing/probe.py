"""Controlled loopback MCP URL/inline input audit, with no external request."""
import base64,hashlib,http.server,json,os,pathlib,subprocess,sys,threading,time
P=pathlib.Path
chart=P(__file__).resolve().parents[2]/"examples/native-measurements/chart.png"
data=chart.read_bytes()
assert hashlib.sha256(data).hexdigest()=="c5f4902e9806f58f0064cbd8dd08276fb59c427da2cc864305d936ece28ae2c9"
P("tmp").mkdir(exist_ok=True)
raw_limit=30*1024*1024
log=[]
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*args):pass
    def body(self,body,length=None,headers=()):
        self.send_response(200)
        self.send_header("Content-Type","image/png")
        for k,v in headers:self.send_header(k,v)
        if length is not None:self.send_header("Content-Length",str(length))
        self.send_header("Connection","close")
        self.end_headers()
        self.close_connection=True
        if body:self.wfile.write(body);self.wfile.flush()
    def do_GET(self):
        log.append(self.path)
        try:
            if self.path=="/image":
                self.body(data,len(data))
            elif self.path=="/redirect":
                self.send_response(302);self.send_header("Location","/image");self.send_header("Content-Length","0");self.end_headers()
            elif self.path=="/no-length":
                self.body(data)
            elif self.path=="/truncated":
                # Upstream declares more bytes but closes after a complete PNG.
                self.body(data,len(data)+100)
            elif self.path=="/invalid-negative-length":
                self.body(data,-1)
            elif self.path=="/invalid-text-length":
                self.body(data,"nonsense")
            elif self.path=="/conflicting-lengths":
                self.body(data,len(data),[("Content-Length",str(len(data)+100))])
            elif self.path=="/duplicate-identical":
                self.body(data,len(data),[("Content-Length","0"+str(len(data)))])
            elif self.path=="/combined-identical":
                # Valid normalizable duplicate; keep the connection open.
                self.send_response(200);self.send_header("Content-Type","image/png")
                self.send_header("Content-Length",f"{len(data)}, {len(data)}")
                self.end_headers();self.wfile.write(data);self.wfile.flush()
            elif self.path=="/combined-conflict":
                self.body(data,f"{len(data)}, {len(data)+1}")
            elif self.path=="/invalid-plus-length":
                self.body(data,"+"+str(len(data)))
            elif self.path=="/declared-zero":
                self.body(b"",0)
            elif self.path=="/both-framing":
                self.send_response(200);self.send_header("Transfer-Encoding","chunked");self.send_header("Content-Length",str(len(data)));self.send_header("Connection","close");self.end_headers();self.close_connection=True
                self.wfile.write(f"{len(data):X}\r\n".encode()+data+b"\r\n0\r\n\r\n");self.wfile.flush()
            elif self.path=="/chunked-truncated":
                self.send_response(200);self.send_header("Transfer-Encoding","chunked");self.send_header("Connection","close");self.end_headers();self.close_connection=True
                self.wfile.write(f"{len(data):X}\r\n".encode()+data+b"\r\n");self.wfile.flush()
            elif self.path=="/chunked-oversize":
                self.send_response(200);self.send_header("Transfer-Encoding","chunked");self.send_header("Connection","close");self.end_headers();self.close_connection=True
                block=b"x"*65536
                for _ in range(raw_limit//len(block)):self.wfile.write(b"10000\r\n"+block+b"\r\n")
                self.wfile.write(b"1\r\n!\r\n0\r\n\r\n");self.wfile.flush()
            elif self.path=="/oversize-header":
                self.body(b"",raw_limit+1)
            elif self.path=="/oversize-stream":
                self.send_response(200);self.send_header("Content-Type","image/png");self.send_header("Connection","close");self.end_headers();self.close_connection=True
                block=b"x"*65536
                for _ in range(raw_limit//len(block)):self.wfile.write(block)
                self.wfile.write(b"!");self.wfile.flush()
            elif self.path=="/chunked":
                self.send_response(200);self.send_header("Content-Type","image/png");self.send_header("Transfer-Encoding","chunked");self.send_header("Connection","close");self.end_headers();self.close_connection=True
                for start in range(0,len(data),211):
                    chunk=data[start:start+211];self.wfile.write(f"{len(chunk):X}\r\n".encode()+chunk+b"\r\n")
                self.wfile.write(b"0\r\n\r\n");self.wfile.flush()
            elif self.path.startswith("/raw-header"):
                n=len(data)
                raw={
                    "/raw-header-space": f"Content-Length : {n+100}\r\n".encode(),
                    "/raw-header-tab": f"Content-Length\t: {n+100}\r\n".encode(),
                    "/raw-header-hidden": f"broken line\r\nContent-Length: {n+100}\r\n".encode(),
                    "/raw-header-hidden-conflict": f"Content-Length: {n}\r\nbroken line\r\nContent-Length: {n+100}\r\n".encode(),
                    "/raw-header-continuation": f" Content-Length: {n+100}\r\n".encode(),
                    "/raw-header-empty-name": b": bad\r\n",
                    "/raw-header-transfer": b"Transfer-Encoding : chunked\r\n",
                    "/raw-header-mime": f"Content-Type: multipart/mixed; boundary=a\r\nContent-Length: {n}\r\n".encode(),
                }[self.path]
                self.close_connection=True
                self.wfile.write(b"HTTP/1.1 200 OK\r\n"+raw+b"Connection: close\r\n\r\n"+data);self.wfile.flush()
            elif self.path.startswith("/wire-chunk"):
                self.send_response(200);self.send_header("Transfer-Encoding","chunked");self.send_header("Connection","close");self.end_headers();self.close_connection=True
                wire=f"{len(data):X}\r\n".encode()+data+b"\r\n0\r\n\r\n"
                if self.path=="/wire-chunk-bad-delimiter":wire=f"{len(data):X}\r\n".encode()+data+b"xx0\r\n\r\n"
                elif self.path=="/wire-chunk-signed-size":wire=b"+"+wire
                elif self.path=="/wire-chunk-no-trailer-blank":wire=wire[:-2]
                self.wfile.write(wire);self.wfile.flush()
            elif self.path=="/slow":
                self.send_response(200);self.send_header("Content-Length",str(len(data)));self.send_header("Connection","close");self.end_headers();self.close_connection=True
                for start in range(0,len(data),800):
                    self.wfile.write(data[start:start+800]);self.wfile.flush();time.sleep(.12)
            elif self.path=="/stall":
                self.send_response(200);self.send_header("Content-Length",str(len(data)));self.send_header("Connection","close");self.end_headers();self.close_connection=True
                time.sleep(.6);self.wfile.write(data);self.wfile.flush()
            elif self.path=="/redirect-file":
                # Only an already-authorized public temporary chart, not any sensitive file.
                self.send_response(302);self.send_header("Location",chart.as_uri());self.send_header("Content-Length","0");self.end_headers()
            else:
                self.send_response(404);self.send_header("Content-Length","0");self.end_headers()
        except (BrokenPipeError,ConnectionResetError):
            pass
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
server.daemon_threads=True
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
base=f"http://127.0.0.1:{server.server_port}"
env=os.environ.copy();env["TMPDIR"]=str(P("tmp").resolve())
# Do not route loopback test requests via any configured proxy.
for k in ("http_proxy","https_proxy","all_proxy","HTTP_PROXY","HTTPS_PROXY","ALL_PROXY"):env.pop(k,None)
env["NO_PROXY"]="127.0.0.1,localhost"
def call(name,args,protocol="2025-06-18",strict=False,timeout=None):
    init=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":protocol,"clientInfo":{"name":"network-audit","version":"1"},"capabilities":{}}},{"jsonrpc":"2.0","method":"notifications/initialized"}]
    request={"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":name,"arguments":args}}
    ping={"jsonrpc":"2.0","id":3,"method":"ping"}
    command=[str(P(sys.executable).with_name("blindsight-mcp"))] if timeout is None else [sys.executable,"-I","-c",f"import blindsight.mcp_server as m;m._FETCH_TIMEOUT={timeout!r};raise SystemExit(m.main())"]
    start=time.monotonic()
    child=subprocess.run(command,input="".join(json.dumps(x)+"\n" for x in init+[request,ping]),text=True,capture_output=True,env=dict(env,BLINDSIGHT_MCP_JSON_ONLY=str(int(strict))),timeout=12)
    elapsed=time.monotonic()-start
    assert child.returncode==0,(child.returncode,child.stderr)
    replies=[json.loads(x) for x in child.stdout.splitlines()]
    assert [r["id"] for r in replies]==[1,2,3] and "result" in replies[2]
    result=replies[1]["result"]
    return {"elapsed_seconds":elapsed,"result":result,"next_ping_ok":True}
def extract(r,protocol="2025-06-18"):
    v=r["result"]
    if v["isError"]:return None
    d=json.loads(v["content"][0]["text"])
    if protocol=="2025-06-18":assert v["structuredContent"]==d
    else:assert "structuredContent" not in v
    return {k:v for k,v in d.items() if k!="source"}
args={"modules":["stats","colors","regions"],"format":"json"}
result={}
try:
    base64str=base64.b64encode(data).decode()
    cases={"local":str(chart),"url":base+"/image","redirect":base+"/redirect","no-length":base+"/no-length","chunked":base+"/chunked","uri":"data:image/png;base64,"+base64str,"bare":base64str,
           "truncated-declared":base+"/truncated","negative-length":base+"/invalid-negative-length","invalid-text-length":base+"/invalid-text-length","conflicting-lengths":base+"/conflicting-lengths","oversize-header":base+"/oversize-header","oversize-stream":base+"/oversize-stream","404":base+"/missing",
           "redirect-file":base+"/redirect-file","uri-without-base64-marker":"data:image/png,"+base64str,"uri-invalid":"data:image/png;base64,@!","uri-no-comma":"data:image/png;base64",
           "duplicate-identical":base+"/duplicate-identical","combined-identical":base+"/combined-identical","combined-conflict":base+"/combined-conflict","invalid-plus-length":base+"/invalid-plus-length","declared-zero":base+"/declared-zero","both-framing":base+"/both-framing","chunked-truncated":base+"/chunked-truncated","chunked-oversize":base+"/chunked-oversize",
           "uri-upper-marker":"data:image/PNG;BASE64,"+base64str,"uri-mime-param":"data:image/png;name=chart%20sample;base64,"+base64str,"uri-omitted-mime":"data:;base64,"+base64str,"uri-duplicate-marker":"data:image/png;base64;base64,"+base64str,"uri-plain-percent":"data:image/png,%89PNG","uri-unmarked-parameter":"data:image/png;base64=1,"+base64str}
    # Additional peer-found controls are separate from the frozen baseline.
    if "--peer-controls" in sys.argv:
        for suffix in ("space","tab","hidden","hidden-conflict","continuation","empty-name","transfer","mime"):
            cases["raw-header-"+suffix]=base+"/raw-header-"+suffix
        for suffix in ("bad-delimiter","signed-size","no-trailer-blank"):
            cases["wire-chunk-"+suffix]=base+"/wire-chunk-"+suffix
        for suffix,value in [("bad-percent","bad%GG"),("short-percent","bad%A"),("fragment","raw#fragment"),("raw-pipe","a|b"),("encoded-delimiters","a%3Bb%2Cc%3D"),("opaque-octet","%00%23%7C%5E"),("legal-raw","abc-_.!~*'&+$")]:
            cases["uri-peer-"+suffix]="data:image/png;name="+value+";base64,"+base64str
    for name,source in cases.items():
        r=call("describe_image",dict(args,source=source));result[name]=r;m=extract(r)
        print(name,"ERROR" if m is None else f"MEASURED {m['width']}x{m['height']}",r["result"]["content"][0]["text"][:140] if m is None else "",flush=True)
    reference=extract(result["local"])
    for name in ("url","redirect","no-length","chunked","uri","bare"):
        assert extract(result[name])==reference,name
    for name in ("uri","bare"):
        d=json.loads(result[name]["result"]["content"][0]["text"]);assert d["source"] in ("<data URI>","<base64 image>")
    for name in ("slow","stall"):
        v=call("describe_image",dict(args,source=base+"/"+name),timeout=.25);result[name+"-short-test-timeout"]=v;print(name,"ERROR" if v["result"]["isError"] else "MEASURED",round(v["elapsed_seconds"],2),flush=True)
    # Test URL/inline crop and literal query parity across protocol modes.
    for proto,strict in [("2025-06-18",False),("2025-06-18",True),("2024-11-05",False)]:
        for tool,other in [("inspect_region",{"modules":["colors"],"x0":.3,"y0":.16,"x1":.61,"y1":.2}),("locate_text",{"query":"Favorite Graphs"})]:
            v=call(tool,dict(other,source=str(chart),format="json"),proto,strict)
            w=call(tool,dict(other,source=base+"/image",format="json"),proto,strict)
            d=call(tool,dict(other,source="data:image/png;base64,"+base64str,format="json"),proto,strict)
            assert extract(v,proto)==extract(w,proto)==extract(d,proto),(tool,proto)
            result[f"{tool}-{proto}-{strict}"]={"local":v,"url":w,"inline":d,"parity":True}
finally:
    server.shutdown();server.server_close();thread.join()
# Remove ephemeral port and local path, preserving all actual result fields and errors.
version=__import__("importlib.metadata").metadata.version("blindsight")
out=json.dumps({"results":result,"local_server_requests":log,"version":version},indent=2).replace(base,"http://127.0.0.1:PORT").replace(str(chart),"<public-chart-path>")
P(("probe-peer-" if "--peer-controls" in sys.argv else "probe-expanded-")+version+".json").write_text(out+"\n")
