"""Render original fictional chart fixtures with Matplotlib Agg; no network."""
from __future__ import annotations
import argparse, hashlib, json, platform
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import colors, font_manager, ft2font
from matplotlib.text import Text
import numpy as np
from PIL import Image

FAMILIES = ('vertical','horizontal','grouped','stacked','floating','floating-h',
            'signed','truncated','log','line','scatter','pie','blank')
PALETTES = (('#3565a4','#bd5a35','#39865b','#a567a9','#ba8b20','#347d87'),
            ('#83b9dc','#e59b65','#a6d58b','#d0a5db','#e0c467','#8cd0cf'))
NAMES = (('Cedar','Elm','Pine','Ash','Birch','Oak'),
         ('North','East','South','West','Lake','Hill'))

def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def box(bb, w, h):
    return [round(v,7) for v in (bb.x0/w,1-bb.y1/h,bb.x1/w,1-bb.y0/h)]
def rgb(c): return [round(v*255) for v in colors.to_rgb(c)]
def render(out, split, kind, idx):
    # Fresh confirmation is a separate source-data/palette/viewport seed.
    confirm = split == 'confirm'
    seed = (2301 if confirm else 1301) + idx*73
    rng = np.random.default_rng(seed)
    dark = (idx + confirm) % 4 == 0
    palette=PALETTES[int(dark)]
    bg,ink,grid=('#202736','#f7f2e7','#596273') if dark else ('#fbfaf7','#232c39','#d5d7d8')
    dpi=120 if (idx+confirm)%3==0 else 100
    size=(4.8,5.7) if (idx+confirm)%3==1 else (7.6,4.8)
    n=4 if kind not in ('floating','floating-h','grouped','stacked') else (5 if 'floating' in kind else 3)
    names=list(NAMES[int(confirm)][:n]); values=rng.permutation(np.arange(n)*8+24).tolist()
    if confirm: values=[int(v+3) for v in values]
    marks=[]; legend=None; source={}
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':11,
                          'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink,
                          'text.color':ink,'axes.edgecolor':grid,'axes.facecolor':bg,
                          'figure.facecolor':bg,'savefig.facecolor':bg,
                          'axes.unicode_minus':True,'axes.grid':False}):
        fig,ax=plt.subplots(figsize=size,dpi=dpi)
        fig.subplots_adjust(left=.20 if kind.endswith('-h') or kind=='horizontal' else .16,right=.96,bottom=.18,top=.85)
        ax.set_title(('Field' if confirm else 'Garden')+' '+kind.replace('-',' ').title(), weight='bold',pad=12)
        for spine in ('top','right'): ax.spines[spine].set_visible(False)
        x=np.arange(n)
        def vert(vals,bottoms,cols,offset=0,width=.65,series='one',label=None):
            bars=ax.bar(x+offset,vals,width=width,bottom=bottoms,color=cols,label=label,zorder=3)
            for i,r in enumerate(bars): marks.append((r, names[i], series, 'vertical',float(vals[i]),float(bottoms[i])))
        def horiz(vals,lefts,cols,series='one'):
            bars=ax.barh(x,vals,height=.65,left=lefts,color=cols,zorder=3)
            for i,r in enumerate(bars): marks.append((r,names[i],series,'horizontal',float(vals[i]),float(lefts[i])))
        if kind in ('vertical','signed','truncated','log','floating'):
            bottoms=[0]*n
            if kind=='floating': bottoms=[10+i*(3.4 if confirm else 3.6) for i in range(n)]
            if kind=='signed': values=[-18,30,-36,43] if confirm else [25,-32,43,-18]
            if kind=='truncated': bottoms=[32]*n; values=[v/2 for v in values]
            if kind=='log': bottoms=[1]*n; values=[9,29,99,59] if confirm else [19,49,9,99]
            vert(values,bottoms,palette[:n]); ax.set_xticks(x,names)
            if kind=='signed': ax.set_ylim(-50,60);ax.axhline(0,color=grid)
            elif kind=='truncated': ax.set_ylim(32,65)
            elif kind=='log': ax.set_yscale('log');ax.set_ylim(1,160)
            else: ax.set_ylim(0,100)
            ax.set_ylabel('Units')
        elif kind in ('horizontal','floating-h'):
            lefts=[0]*n if kind=='horizontal' else [10+i*(3.4 if confirm else 3.6) for i in range(n)]
            horiz(values,lefts,palette[:n]);ax.set_yticks(x,names);ax.set_xlim(0,100);ax.set_xlabel('Units')
        elif kind in ('grouped','stacked'):
            vals2=[int(v+5) for v in reversed(values)]
            if kind=='grouped':
                vert(values,[0]*n,palette[0],-.19,.35,'Spring','Spring')
                vert(vals2,[0]*n,palette[1],.19,.35,'Autumn','Autumn')
                ax.set_ylim(0,70)
            else:
                vert(values,[0]*n,palette[0],series='Spring',label='Spring')
                vert(vals2,values,palette[1],series='Autumn',label='Autumn'); ax.set_ylim(0,110)
            ax.set_xticks(x,names);ax.set_ylabel('Units');legend=ax.legend(loc='upper right',frameon=False)
        elif kind=='line':
            ax.plot(x,values,marker='o',color=palette[0],label='Spring')
            ax.plot(x,values[::-1],marker='s',color=palette[1],label='Autumn')
            ax.set_xticks(x,names);ax.set_ylabel('Units');legend=ax.legend(frameon=False)
        elif kind=='scatter':
            ax.scatter([1,3,4,6,8,9],rng.integers(10,50,6),s=62,color=palette[0],label='Spring')
            ax.scatter([1,3,5,6,7,9],rng.integers(10,50,6),s=58,color=palette[1],label='Autumn')
            ax.set_xlabel('Distance');ax.set_ylabel('Units');legend=ax.legend(frameon=False)
        elif kind=='pie':
            ax.pie(values,labels=names,colors=palette[:n],autopct='%1.0f%%',textprops={'color':ink})
        elif kind=='blank':
            ax.clear();ax.axis('off')
        if marks and kind not in ('grouped','stacked','signed','log','floating','floating-h'):
            for rect,name,series,orient,v,b in marks:
                if orient=='vertical': ax.text(rect.get_x()+rect.get_width()/2,rect.get_y()+rect.get_height()+1,str(round(v)),ha='center',fontsize=10)
                else: ax.text(rect.get_x()+rect.get_width()+1,rect.get_y()+rect.get_height()/2,str(round(v)),va='center',fontsize=10)
        fig.canvas.draw(); renderer=fig.canvas.get_renderer(); w,h=fig.canvas.get_width_height()
        # Use artist extents after actual rendering. Only visible rectangles.
        rects=[]
        for i,(rect,name,series,orient,v,b) in enumerate(marks):
            coords=box(rect.get_window_extent(renderer),w,h)
            rects.append({'id':f'm{i}','category':name,'series':series,'orientation':orient,
                          'value_delta':v,'start':b,'box':coords,'rgb':rgb(rect.get_facecolor())})
        texts=[]
        # Axes may create off-limit tick artists that are never drawn.
        # Use the same draw-time tick selection as the pinned renderer.
        active_tick_labels = {id(label) for axis in (ax.xaxis, ax.yaxis)
                              for tick in axis._update_ticks()
                              for label in (tick.label1, tick.label2)}
        all_tick_labels = {id(label) for axis in (ax.xaxis, ax.yaxis)
                           for tick in (*axis.majorTicks, *axis.minorTicks)
                           for label in (tick.label1, tick.label2)}
        for t in fig.findobj(Text):
            if kind=='blank':continue  # axes disabled, no text rendered
            if id(t) in all_tick_labels and id(t) not in active_tick_labels:continue
            text=t.get_text().strip()
            if not text or not t.get_visible():continue
            bb=t.get_window_extent(renderer)
            bounds=box(bb,w,h)
            if bb.width<=0 or bb.height<=0 or not all(0<=v<=1 for v in bounds):continue
            # Score one-word positioned lexical targets, not approximated
            # subdivisions of rotated or multi-word artist boxes.
            if len(text.split())!=1 or t.get_rotation()!=0 or '$' in text:continue
            if any(q['text']==text and q['box']==bounds for q in texts):continue
            texts.append({'id':f't{len(texts)}','text':text,'box':bounds})
        file=out/f'{split}-{kind}.png';fig.savefig(file,dpi=dpi,metadata={'Software':'chart-benchmark'})
        plt.close(fig)
        with Image.open(file) as im: assert im.size==(w,h)
    return {'id':f'{split}-{kind}','split':split,'family':kind,'width':w,'height':h,'dpi':dpi,
            'sha256':digest(file),'bars':rects,'text':texts,
            'axis':{'scale':'log' if kind=='log' else 'linear','truncated':kind=='truncated',
                    'mixed_sign':kind=='signed','floating':'floating' in kind}}

def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    font=font_manager.findfont('DejaVu Sans')
    manifest={'environment':{'python':platform.python_version(),'matplotlib':matplotlib.__version__,
        'numpy':np.__version__,'freetype':ft2font.__freetype_version__,'font_sha256':digest(font)},
        'cases':[render(a.output,s,k,i) for s in ('dev','confirm') for i,k in enumerate(FAMILIES)]}
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main()
