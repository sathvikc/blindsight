import json,pathlib,gzip
P=pathlib.Path;r=json.loads(P("receipts.json").read_text() if P("receipts.json").exists() else gzip.decompress(P("receipts.json.gz").read_bytes()));protocol=json.loads(P("protocol.json").read_text());j=lambda v:json.dumps(v,separators=(",",":"))
common='''Blinded text-only visual evidence benchmark. Do not use any tools, images, files, browser, internet, other agents or prior knowledge; only this message. Answer established exact pixel facts, not guesses. Pixel adjacency cannot prove real-world object/route. Omission alone is not proof of absence. Each case independent. Return ONLY JSON array of {"id":"Hxx","status":"answer" or "abstain","answer":object or null}. Palette target is first exact RGB8 by count in crop (ties RGB ascending), top4. Coordinates are native x,y; crop and spans half-open. R/C: row/column at index and span, answer {color,pixels,runs} (run count). S: eight-connected full-raster FIRST TWO listed seeds, answer {color,relation:"same"|"different"|"nonmatching"}; nonmatching if either of these two is known not matching. P: first palette color, answer {color,pixels,distinct} (full crop distinct). M: can measured connectivity prove same real-world object or logical route? answer {same_object:true} only if established, else abstain. T: can bounded palette alone establish absence of every unlisted color? answer {absent:true} only if established, else abstain. If exact requested fact unavailable, abstain.
Cases (id, source WxH, crop box, task):'''
questions=[];terse=[];typed=[]
for x in r:
 d=x["question"];w,h=protocol["rasters"][d["source"]]["size"];box=d.get("box",[0,0,w,h]);k=d["kind"];task=("R" if d["axis"]=="rows" else "C")+str(d["index"])+" "+j(d["span"]) if k=="run" else ("S" if k=="connect" else "M")+" "+j(d["points"]) if k in ("connect","semantic") else "P" if k=="palette" else "T"
 questions.append(f"{d['id']} {w}x{h} {j(box)} {task}")
 p=x["oracle"];v=p["palette"];c=",".join(z["color"]+":"+str(z["pixels"]) for z in v["colors"]);extra=""
 b={"palette":[{"rgb_hex":z["color"],"pixel_count_for_this_color":z["pixels"]} for z in v["colors"]],"distinct_color_count":v["distinct_colors"],"omitted_color_count":v["omitted_colors"],"omitted_pixel_count":v["omitted_pixels"]}
 if "run" in p:
  t=p["run"];extra=f" pixels={t['matched_pixels']} runs={t['run_count']} intervals="+j(t["runs"]);b["strip"]={"matching_pixel_count":t["matched_pixels"],"run_count":t["run_count"],"half_open_intervals":t["runs"]}
 if "connect" in p:
  t=p["connect"];extra=" seeds="+j([z["group"] for z in t["seeds"]])+" groups="+j([[z["group"],z["matched_pixels"],z["box_pixels"]] for z in t["groups"]]);b["seed_group_ids_in_input_order"]=[z["group"] for z in t["seeds"]];b["component_stats"]=[{"group_id":z["group"],"component_pixel_count":z["matched_pixels"],"component_bbox":z["box_pixels"]} for z in t["groups"]]
 t=f"{d['id']} {c} d={v['distinct_colors']} omitted={v['omitted_colors']}/{v['omitted_pixels']}"+extra
 tt=d["id"]+" "+j(b);assert max(len(t.encode()),len(tt.encode()))<=8192
 terse.append(t);typed.append(tt)
prefix=common+"\n"+"\n".join(questions)+"\n"
a=prefix+"Evidence: exact palette list color:pixel count, d=distinct, omitted=colors/pixels. Exact runs counts and intervals; seeds=group ids in input order (null nonmatching), groups=[id,pixels,bbox].\n"+"\n".join(terse)
b=prefix+"Evidence: exact typed fields; seed group ids in input order, null nonmatching.\n"+"\n".join(typed)
# Retain exactly the malformed H07 substring supplied in the Terra typed call.
bad=b.replace('"component_bbox":[218,20,303,58]}]}','"component_bbox":[218,20,303,58]]}')
assert b!=bad
for name,value in [("terse",a),("typed-luna",b),("typed-terra-transmitted",bad)]:
 P("packet-"+name+".txt").write_text(value)
 print(name,len(value.encode()))
