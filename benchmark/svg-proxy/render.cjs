// Research only; exact pinned static bytes supplied by freeze.py.
const fs = require('node:fs');
const { Resvg } = require(process.env.RESVG_MODULE);
const [src, dest, size] = process.argv.slice(2);
const svg = new Resvg(fs.readFileSync(src), {
  fitTo: {mode:'width',value:Number(size)}, dpi:96,
  font:{loadSystemFonts:true,defaultFontFamily:'DejaVu Sans',sansSerifFamily:'DejaVu Sans'}
});
if(svg.imagesToResolve().length) throw new Error('external image resolution required');
const b=svg.getBBox(), rendered=svg.render();
if(rendered.width*rendered.height>4_000_000)throw new Error('output cap');
fs.writeFileSync(dest,rendered.asPng());
console.log(JSON.stringify({sourceSize:[svg.width,svg.height],vectorBounds:b?[b.x,b.y,b.width,b.height]:null,size:[rendered.width,rendered.height]}));
