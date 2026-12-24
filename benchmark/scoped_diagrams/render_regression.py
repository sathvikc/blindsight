import hashlib, json, sys
from pathlib import Path
from blindsight import extract
def digest(x):
    if not isinstance(x,str):
        x=json.dumps(x,sort_keys=True,separators=(',',':'))
    return hashlib.sha256(x.encode()).hexdigest()
rows={}
for root in sys.argv[1:]:
    for p in sorted(Path(root).glob('*.png')):
        row={}
        for name,modules in [('default',None),('diagram',['diagram']),('containment',['containment']),('scoped',['scoped_diagram'])]:
            d=extract(str(p),modules=modules)
            row[name+'_json']=digest(d.to_json())
            row[name+'_text']=digest(d.to_text())
            if name=='scoped':
                data=d.get('scoped_diagram').data
                queries=[]
                for s in data.get('scopes',[]):
                    nodes=s['graph']['nodes']
                    for a in range(len(nodes)):
                        for b in range(len(nodes)):
                            for directed in (True,False):
                                queries.append(d.scoped_diagram_path(s['frame'],a,b,directed=directed))
                row['scoped_queries']=len(queries)
                row['scoped_query_hash']=digest(queries)
        rows[p.name]=row
print(json.dumps(rows,indent=2))
