// Actual sandboxed offline browser fixtures. DOM is used only to annotate truth.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright-core');
const fs=require('node:fs'),path=require('node:path');const out=process.argv[2];if(!out||!process.env.CHROME_BIN)throw Error('output and CHROME_BIN required');
const cases=[
 {id:'panel-dense-square',n:84,size:18,kind:'square',font:13,gap:14,step:33,cols:3,dense:true},
 {id:'panel-dense-circle',n:60,size:21,kind:'circle',font:15,gap:15,step:40,cols:3,dense:true},
 {id:'panel-small-circle',n:9,size:10,kind:'circle',font:14,gap:13,step:30},
 {id:'panel-native',n:12,size:15,kind:'square',font:16,gap:14,step:38,native:true,cols:2},
 {id:'panel-mixed',n:18,size:16,kind:'mixed',font:18,gap:16,step:43,cols:2},
 {id:'panel-dark',n:9,size:20,kind:'square',font:18,gap:16,step:48,dark:true},
 {id:'panel-negative-glyphs',negative:true,variant:'glyphs'},
 {id:'panel-negative-grid',negative:true,variant:'grid'},
 {id:'panel-negative-bullets',negative:true,variant:'bullets'},
 {id:'panel-negative-chart',negative:true,variant:'chart'},
 {id:'panel-negative-icons',negative:true,variant:'icons'},
 {id:'panel-negative-partial',negative:true,variant:'partial'},
 {id:'panel-negative-text',negative:true,variant:'dense-text'}
];
const phrases=['Inspect supply valve','Record current pressure','Compare revised instructions','Validate instrument range','Retain original report','Measure channel capacity','Check assembly clearance','Schedule maintenance','Verify procedure number','Enable alternate method','Request evidence copy','Inspect access connector'];
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_BIN,chromiumSandbox:true});let data=[];try{for(const c of cases){const width=c.dense?1500:1050,height=c.dense?1120:675;const p=await b.newPage({viewport:{width,height},deviceScaleFactor:1});await p.route('**/*',r=>r.abort());
let body='';
if(!c.negative){body='<main>'+Array.from({length:c.n},(_,i)=>{let kind=c.kind==='mixed'?(i%2?'circle':'square'):c.kind,checked=i%3===1;let label=phrases[i%phrases.length]+(c.dense?' / Item '+(i+700)+' - available information':'');return `<label class="choice"><input class="mark ${kind}" type="${kind==='circle'?'radio':'checkbox'}" name="row${i}" ${checked?'checked':''}><span>${label}</span></label>`}).join('')+'</main>';}
else if(c.variant==='glyphs'){body='<main class="negative">'+Array.from({length:16},(_,i)=>`<p><b>${['O','Q','D','0','B','8','(O)','(D)'][i%8]}</b> Optical report ${i} Control record unit</p>`).join('')+'</main>';}
else if(c.variant==='grid'){body='<table>'+Array.from({length:13},(_,i)=>'<tr>'+Array.from({length:24},(_,j)=>`<td>${(i+j)%4===0?'X':''}</td>`).join('')+'</tr>').join('')+'</table>';}
else if(c.variant==='bullets'){body='<ul>'+Array.from({length:12},(_,i)=>`<li>${phrases[i]}</li>`).join('')+'</ul>';}
else if(c.variant==='chart'){body='<svg width="850" height="450" viewBox="0 0 850 450"><path stroke="black" fill="none" d="M70 20V400H820"/>'+Array.from({length:12},(_,i)=>`<rect x="${80+i*60}" y="${350-(i*17%250)}" width="28" height="${50+i*17%250}" fill="${i%2?'#355d89':'#b1c3dc'}"/><text x="${80+i*60}" y="425">${i}</text>`).join('')+'</svg>';}
else if(c.variant==='icons'){body='<div class="icons">'+Array.from({length:12},(_,i)=>`<span class="icon ${i%2?'round':''}">${i%3?'':'×'}</span>`).join('')+'</div><p>Open menu, print, save, clear and refresh</p>';}
else if(c.variant==='diamonds'||c.variant==='partial'){body='<div class="negative">'+Array.from({length:12},(_,i)=>`<p><span class="${c.variant}"></span> ${phrases[i]}</p>`).join('')+'</div>';}
else{body='<div class="textdense">'+Array.from({length:40},(_,i)=>`<p>${Array.from({length:7},(_,j)=>'OQ0D '+(i*7+j)+' Review instrument and calibration. ').join('')}</p>`).join('')+'</div>';}
const html=`<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:31px;background:${c.dark?'#222':'#fff'};color:${c.dark?'#eee':'#181818'};font:18px 'DejaVu Sans',sans-serif}h2{font-size:22px;margin:0 0 12px}main{display:grid;grid-template-columns:repeat(${c.cols||1},1fr);gap:0 35px}.choice{display:flex;align-items:center;gap:${c.gap||12}px;height:${c.step||24}px;font-size:${c.font||16}px;white-space:nowrap}.mark{width:${c.size||18}px;height:${c.size||18}px;margin:0;flex:none;box-sizing:border-box;${c.native?'':'appearance:none;position:relative;background:white;border:'+((c.size||18)<=14?'1':'2')+'px solid '+(c.pale?'#b7bfc5':'#191919')+';'}}.mark.circle{border-radius:50%}.mark.square{border-radius:0}${c.native?'':'.mark:checked:after{content:"";position:absolute;inset:28%;background:#181818;}.mark.circle:checked:after{border-radius:50%}'}p{margin:0 0 9px}.negative p{height:26px;display:flex;gap:13px;align-items:center}b{font-size:18px}.negative .diamonds,.negative .partial{width:19px;height:19px;display:inline-block;border:2px solid #222;box-sizing:border-box}.negative .diamonds{transform:rotate(45deg)}.negative .partial{border-bottom:none;border-right:none}.icons{display:flex;gap:28px}.icon{display:block;width:20px;height:20px;border:2px solid;text-align:center}.icon.round{border-radius:50%}ul{list-style:disc;padding-left:48px}li{line-height:32px}table{border-collapse:collapse}td{width:25px;height:25px;border:1px solid black;text-align:center}.textdense{font-size:13px;line-height:15px}.textdense p{margin:0}</style><h2>${c.negative?'Instrument reference':'Equipment inspection'}</h2>${body}`;
await p.setContent(html);await p.evaluate(()=>document.fonts.ready);let truth=await p.locator('.mark').evaluateAll(els=>els.map(t=>{const r=t.getBoundingClientRect();return {box:[r.left,r.top,r.right,r.bottom],kind:t.classList.contains('circle')?'circle':'square',state:t.checked?'marked':'empty'} }));
let file=path.join(out,c.id+'.png');await p.screenshot({path:file,animations:'disabled'});data.push({id:c.id,negative:!!c.negative,truth,group:c.dense?'dense':c.kind||'negative'});await p.close();}
}finally{await b.close()};fs.writeFileSync(path.join(out,'browser-truth.json'),JSON.stringify(data,null,2)+'\n')})().catch(e=>{console.error(e);process.exit(1)});
