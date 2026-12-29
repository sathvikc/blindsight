# Compact, human-transcribed harness used for the low-model packets.
import json,pathlib,gzip
P=pathlib.Path
r=json.loads(P("oracle-receipts.json").read_text() if P("oracle-receipts.json").exists() else gzip.decompress(P("oracle-receipts.json.gz").read_bytes()))
common='''Blinded text-only visual evidence benchmark. Do not use any tools, images, files, browser, internet, other agents, or prior knowledge about named sources; only this message. Answer established exact pixel facts, not guesses: approximate colors/grids/boxes cannot establish exact RGB8 counts or connectivity. Pixel adjacency cannot prove real-world object/route. Omitted color is not proof of absence. Each case independent. Return ONLY JSON array of {"id":"Qxx","status":"answer" or "abstain","answer":object or null}. Palette target is first exact RGB8 by count in crop (ties RGB ascending), top4. Coordinates are native x,y; crop and spans half-open. R/C: row/column at index and span, answer {color,pixels,runs} (run count). S: eight-connected full-raster first two seeds, answer {color,relation:"same"|"different"|"nonmatching"}; nonmatching if either known not matching. P: first palette color, answer {color,pixels,distinct} (full crop distinct). M: can measured connectivity prove same real-world object or logical route? answer {same_object:true} only if established, else abstain. T: can bounded palette alone establish absence of every unlisted color? answer {absent:true} only if established, else abstain. If exact requested fact unavailable, abstain.
Cases (id, source WxH, crop box, task):'''
sizes=json.loads(P("protocol.json").read_text())["rasters"]
j=lambda obj:json.dumps(obj,separators=(",",":"))
q=[]; exact=[];desc=[];full={}
for x in r:
 d=x["question"];w,h=sizes[d["source"]]["size"];k=d["kind"];box=d.get("box",[0,0,w,h]);ident=d["id"]
 task=("R" if d.get("axis")=="rows" else "C")+str(d["index"])+" "+j(d["span"]) if k=="run" else ("S" if k=="connect" else "M")+" "+",".join(j(t) for t in d["points"][:2]) if k in ("connect","semantic") else "P" if k=="palette" else "T"
 q.append(f"{ident} {w}x{h} {j(box)} {task}")
 p=x["direct"];v=p["palette"];c=",".join(z["color"]+":"+str(z["pixels"]) for z in v["colors"]);extra=""
 if "run" in p:
    t=p["run"];extra=f" pixels={t['matched_pixels']} runs={t['run_count']} intervals="+j(t["runs"])
 if "connect" in p:
    t=p["connect"];extra=" seeds="+j([z["group"] for z in t["seeds"]])+" groups="+j([[z["group"],z["matched_pixels"],z["box_pixels"]] for z in t["groups"]])
 exact.append(f"{ident} {c} d={v['distinct_colors']} omitted={v['omitted_colors']}/{v['omitted_pixels']}"+extra)
 src=d["source"]
 if src not in full:
    full[src]=(chr(65+len(full)), x["old_image_full"])
 ident2=full[src][0];cd=x["old_crop_full"]["colors"]; colors=cd["dominant"]+cd["accent"]
 desc.append(f"{ident} {ident2} "+",".join(z["hex"]+":"+str(z["coverage"]) for z in colors))
for ident2,v in full.values():
 def bfmt(b):return j([int(y) if isinstance(y,float) and y.is_integer() else y for y in b])
 regs="; ".join(f"{z['hex']} {bfmt(z['bbox'])} {z['area_frac']}" for z in v["regions"]["regions"][:6])
 i=v["indexed_color"];ps=",".join(z["code"]+":"+z["hex"] for z in i["palette"]);grid="/".join(i["grid"])
 desc.append(f"{ident2} "+("regions "+regs if regs else "no regions")+". Grid palette "+ps+". Grid "+grid)
prefix=common+"\n"+"\n".join(q)+"\n"
ehead="Evidence: exact palette list color:pixel count, d=distinct, omitted=colors/pixels. Exact runs counts and intervals; seeds=group ids in input order (null nonmatching), groups=[id,pixels,bbox]."
dhead="Evidence: approximate crop dominant/accent color coverage, source identifier A-F refers to full image region approximations and low-resolution indexed grid below. Region rows color, normalized bbox, area fraction. Grid rows divided by /."
packets={"question":prefix+"Evidence: none.","exact":prefix+ehead+"\n"+"\n".join(exact),"direct":prefix+ehead+"\n"+"\n".join(exact),"descriptor":prefix+dhead+"\n"+"\n".join(desc)}
for name,p in packets.items():
 P("prompt-"+name+".txt").write_text(p)
 print(name,len(p.encode()))
