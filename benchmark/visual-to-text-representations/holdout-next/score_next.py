"""Score untouched responses, refuse malformed runs, calculate exact matched outcomes."""
import json,sys
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate key '+k)
        out[k]=v
    return out
def score(rawdir):
    key=json.loads((HERE/'answer-key.json').read_text());rows=[];invalid={}
    for packet,items in key.items():
        p=Path(rawdir)/(packet+'.txt')
        try:
            a=json.loads(p.read_text(),object_pairs_hook=unique)
            if type(a)!=dict or a.keys()!=items.keys():raise ValueError('missing or extra answers')
            for n,res in a.items():
                if type(res)!=dict or res.keys()!={'choice','confidence'} or res['choice'] not in ('A','B','C','D','?') or res['confidence'] not in ('low','medium','high'):raise ValueError('invalid answer '+n)
            for n,res in a.items():
                k=items[n]
                rows.append(k|res|{'packet':packet,'item':n,'scored_correct':res['choice']==k['correct'] or k['unanswerable'] and res['choice']=='?'})
        except Exception as e:invalid[packet]=str(e)
    # Incomplete run is recorded; no imputed or repaired response.
    if invalid:return {'invalid_packets':invalid,'valid_rows':rows,'complete':False}
    arm=('none','json','ascii','palette');real=[r for r in rows if r['stratum']!='control'];control=[r for r in rows if r['stratum']=='control']
    def metrics(rs):
        return {'total':len(rs),'correct':sum(r['scored_correct'] for r in rs),'attempted':sum(r['choice']!='?' for r in rs),'abstentions':sum(r['choice']=='?' for r in rs),'attempted_correct':sum(r['scored_correct'] and r['choice']!='?' for r in rs),'confidence':{c:{'total':sum(r['confidence']==c for r in rs),'correct':sum(r['confidence']==c and r['scored_correct'] for r in rs),'wrong':sum(r['confidence']==c and not r['scored_correct'] for r in rs)} for c in ('low','medium','high')}}
    def paired(x,y,rs):
        a={r['case']:r['scored_correct'] for r in rs if r['arm']==x};b={r['case']:r['scored_correct'] for r in rs if r['arm']==y}
        assert a.keys()==b.keys()
        return {'wins':sum(a[k] and not b[k] for k in a),'losses':sum(b[k] and not a[k] for k in a),'both_correct':sum(a[k] and b[k] for k in a),'both_missed':sum(not a[k] and not b[k] for k in a)}
    strata=sorted({r['stratum'] for r in real})
    result={'complete':True,'invalid_packets':{},'real':{a:metrics([r for r in real if r['arm']==a]) for a in arm},'categories':{s:{a:metrics([r for r in real if r['stratum']==s and r['arm']==a]) for a in arm} for s in strata},'controls':{a:metrics([r for r in control if r['arm']==a]) for a in arm},'control_unanswerable':{a:metrics([r for r in control if r['arm']==a and r['unanswerable']]) for a in arm},'paired':{},'rows':rows}
    for x in ('json','ascii','palette'):
        for y in ('none','json'):
            if x==y:continue
            result['paired'][x+'-vs-'+y]={'overall':paired(x,y,real),'categories':{s:paired(x,y,[r for r in real if r['stratum']==s]) for s in strata}}
    return result
if __name__=='__main__':
    Path(sys.argv[2]).write_text(json.dumps(score(sys.argv[1]),indent=2)+'\n')
