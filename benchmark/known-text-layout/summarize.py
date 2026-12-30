from pathlib import Path
from collections import defaultdict
import json,statistics,hashlib,gzip
from PIL import Image,ImageDraw,ImageFont
R=json.loads(Path('results-ui.json').read_text());S=json.loads(Path('results-tight-supplement.json').read_text());out={'primary_and_controls':len(R),'tight_supplement':len(S),'direct_exact':sum(bool(x['calls']) and x['calls'][0]['direct']['equal'] for x in R+S),'direct_total':sum(bool(x['calls']) for x in R+S),'unavailable':sum(not x['calls'] for x in R+S),'impossible_or_neighbor_nonzero':sum(bool(s['observed']) for x in R+S for s in x['scores'] if not s['expected']),'groups':[]}
for population,rs in [('primary_and_controls',R),('tight_supplement',S)]:
 groups=defaultdict(list)
 for x in rs:groups[x['family'],x['eligible'],x['mode'],x['lang']].append(x)
 for (f,k,m,l), z in groups.items():
  scores=[s for x in z for s in x['scores']];out['groups'].append(dict(population=population,family=f,eligible=k,mode=m,lang=l,plans=len(z),expected=sum(s['expected'] for s in scores),observed=sum(s['observed'] or 0 for s in scores if s['expected']),qualified_geometry=sum(s['good_geometry'] for s in scores),extra_geometry=sum(s['extra_geometry'] for s in scores if s['expected']),unlocated=sum(s['unlocated'] for s in scores),negative_queries=sum(not s['expected'] for s in scores),nonzero_negative=sum(bool(s['observed']) for s in scores if not s['expected']),unavailable=sum(s['status']!='observed' for s in scores),reader_calls=sum(len(x['calls']) for x in z),median_reader_ms=round(statistics.median(sum(c['milliseconds'] for c in x['calls']) for x in z),2)))
out['blank_controls']=[{'id':x['id'],'mode':x['mode'],'winning_word_count':x['output']['results'][0]['ocr_word_count'],'passes':[[w['text'] for w in c['words']]for c in x['calls']]}for x in R if x['kind'] in ('real_blank','synthetic_negative')];Path('summary.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
for file in ('results-ui.json','results-tight-supplement.json'):
 data=Path(file).read_bytes();Path(file+'.gz').write_bytes(gzip.compress(data,mtime=0))
# Explicit post-hoc illustrations, retain misses and manual tight-crop control.
case_map={c['id']:c for f in ['ui-freeze.json','pdf-freeze.json','negative-freeze.json','tight-supplement-freeze.json'] for c in json.loads(Path(f).read_text())['cases']}; lookup={(x['id'],x['mode']):x for x in R+S if x['lang'] is None}
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
ids=['govuk-default','uswds-0-1','uswds-0-1-tight-supplement','w4-multiline','blank'];canvas=Image.new('RGB',(980,760),'#fafafa');d=ImageDraw.Draw(canvas);d.text((20,16),'Known-text layout: crop before adding another option',font=font,fill='#111827');d.text((20,48),'Actual inputs and located query counts; selected examples, not a sample score.',font=small,fill='#374151')
for n,id in enumerate(ids):
 c=case_map[id];im=Image.open(c['path']).crop(c['roi']).convert('RGB');im.thumbnail((340,92),Image.Resampling.NEAREST); y=90+n*128; canvas.paste(im,(20,y+26));d.text((20,y),id,font=small,fill='#111827');d.rectangle((19,y+25,21+im.width,y+27+im.height),outline='#9ca3af');
 for j,mode in enumerate(('default','line','sparse')):
  x=lookup[id,mode]; good=sum(s['good_geometry'] for s in x['scores']);exp=sum(s['expected'] for s in x['scores']);words=x['output']['results'][0]['ocr_word_count'];dx=385+j*190;d.text((dx,y+20),{'default':'Default','line':'PSM7 line','sparse':'PSM11 sparse'}[mode],font=small,fill='#374151');d.text((dx,y+49),f'{good}/{exp} located',font=font,fill='#137333' if good==exp and exp else '#a11b18' if exp else '#111827');d.text((dx,y+76),f'{words} OCR words',font=small,fill='#374151');
d.text((20,728),'Blank forced-line output: oO (1 word), not a real printed label.',font=small,fill='#a11b18');canvas.save('proof.png')
