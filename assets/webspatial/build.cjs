'use strict';
const {build} = require('esbuild');
const fs = require('node:fs');
const {crc32, deflateSync} = require('node:zlib');

// Generate opaque square app icons from source. Keep the mark inside the safe area.
function word(n) {
  const value = Buffer.alloc(4);
  value.writeUInt32BE(n);
  return value;
}
function chunk(type, body) {
  const data = Buffer.concat([Buffer.from(type),body]);
  return Buffer.concat([word(body.length),data,word(crc32(data))]);
}
function icon(size) {
  const row = 1+size*3;
  const image = Buffer.alloc(row*size);
  for (let y=0;y<size;y++) {
    for (let x=0;x<size;x++) {
      const u = (x+.5)/size-.5, v = (y+.5)/size-.5;
      const r = Math.hypot(u,v);
      let color = 0x104850;
      if (r < .315) color = 0x93d8c4;
      if (r < .292) color = 0x135461;
      if (r < .167 && v < .032) color = 0xffcc66;
      if (Math.abs(u)<.23 && Math.abs(v-.079-.023*Math.sin(u*19))<.016) color=0xfffde4;
      if (Math.abs(u)<.16 && Math.abs(v-.144-.021*Math.sin(u*19))<.013) color=0x93d8c4;
      image.writeUIntBE(color,1+y*row+3*x,3);
    }
  }
  const header = Buffer.concat([word(size),word(size),Buffer.from([8,2,0,0,0])]);
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',header),
    chunk('IDAT',deflateSync(image)),chunk('IEND',Buffer.alloc(0))]);
}

async function main() {
  process.chdir(__dirname);
  await build({
    entryPoints:['app.jsx'], outdir:'dist', bundle:true, splitting:true, format:'esm', minify:true,
    jsx:'automatic', jsxImportSource:'@webspatial/react-sdk', target:'es2022',
    define:{'process.env.NODE_ENV':'"production"'}, legalComments:'linked',
  });
  for (const file of ['index.html','style.css','manifest.json']) fs.copyFileSync(file,'dist/'+file);
  for (const size of [512,1024]) fs.writeFileSync('dist/icon-'+size+'.png',icon(size));
}
main().catch(err=>{ console.error(err.message);process.exitCode=1; });
