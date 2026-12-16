'use strict';
// The original marks mirror the native template vectors in a 108-unit coordinate system.
const shapes = {
  stage: [
    ['#0a3134','#21605c'],
    [['#57dfc3','M51 83Q20 80 20 50Q51 52 51 83M57 83Q88 80 88 50Q57 52 57 83']],
    [['#ffc561','M54 16C51 28 46 33 34 36C46 39 51 44 54 56C57 44 62 39 74 36C62 33 57 28 54 16'],
     ['#fbf9e7','M79 26a4 4 0 1 1 0 8a4 4 0 1 1 0-8']]
  ],
  hands: [
    ['#133749','#235671'],
    [['#89f7d3','M26 48v12 M40 37v34 M54 25v58 M68 37v34 M82 48v12',8]],
    [['#ffd984','M54 46a8 8 0 1 1 0 16a8 8 0 1 1 0-16']]
  ],
  windows: [
    ['#15253d','#284a64'],
    [['#4cc9b5','M22 27h49q5 0 5 5v30q0 5-5 5h-49q-5 0-5-5v-30q0-5 5-5z']],
    [['#f5faff','M39 41h47q5 0 5 5v30q0 5-5 5h-47q-5 0-5-5v-30q0-5 5-5z'],
     ['#15253d','M43 51h38v5h-38zM43 63h23v5h-23z']]
  ]
};
// Some browsers perturb canvas pixels when a page reads them back. Encode the
// gradient as RGB (no alpha channel) and show the very file that we download.
function pngChunk(name, data) {
  const bytes = new Uint8Array(12+data.length);
  const view = new DataView(bytes.buffer);
  view.setUint32(0,data.length);
  bytes.set(new TextEncoder().encode(name),4);
  bytes.set(data,8);
  let crc = 0xffffffff;
  for (const byte of bytes.subarray(4,-4)) {
    crc ^= byte;
    for (let i=0;i<8;i++) crc = (crc>>>1) ^ ((crc&1) ? 0xedb88320 : 0);
  }
  view.setUint32(bytes.length-4,~crc);
  return bytes;
}

async function gradientPng(colors) {
  const [start,end] = colors.map(hex=>[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)));
  const size = 1024;
  const rows = new Uint8Array((1+3*size)*size);
  let offset = 0;
  for (let y=0;y<size;y++) {
    rows[offset++] = 0; // PNG filter None
    for (let x=0;x<size;x++) {
      // Project each pixel centre onto the line from (180,1000) to (810,0).
      const d = ((x+.5-180)*630-(y+.5-1000)*1000)/(630**2+1000**2);
      const t = Math.min(1,Math.max(0,d));
      for (let c=0;c<3;c++) rows[offset++] = Math.round(start[c]+(end[c]-start[c])*t);
    }
  }
  const stream = new Blob([rows]).stream().pipeThrough(new CompressionStream('deflate'));
  const data = new Uint8Array(await new Response(stream).arrayBuffer());
  const header = new Uint8Array(13);
  const view = new DataView(header.buffer);
  view.setUint32(0,size);
  view.setUint32(4,size);
  header.set([8,2],8); // 8-bit truecolour
  return new Blob([Uint8Array.of(137,80,78,71,13,10,26,10),
    pngChunk('IHDR',header), pngChunk('IDAT',data), pngChunk('IEND',[])], {type:'image/png'});
}

const el = id=>document.getElementById(id);
let chosen = 'stage';
function paint() {
  const old = el('icon').querySelector('img');
  if (old?.src) URL.revokeObjectURL(old.src);
  el('icon').replaceChildren();
  el('save').replaceChildren();
  el('status').textContent = '';
  for (const key of Object.keys(shapes)) el(key).setAttribute('aria-pressed',String(key===chosen));
  const [background, middle, top] = shapes[chosen];
  const layers = el('two').checked ? [null,[...middle,...top]] : [null,middle,top];
  layers.forEach((paths,i)=>{
    const layer = document.createElement(paths ? 'canvas' : 'img');
    layer.width = layer.height = 1024;
    el('icon').append(layer);
    const button = document.createElement('button');
    if (!paths) {
      layer.alt = '';
      button.disabled = true;
      gradientPng(background).then(blob=>{
        if (!layer.isConnected) return;
        layer.src = URL.createObjectURL(blob);
        button.disabled = false;
      }).catch(()=>{
        if (layer.isConnected) el('status').textContent = '背景生成失败。请使用支持 CompressionStream 的新版浏览器。';
      });
    } else {
      const ctx = layer.getContext('2d');
      ctx.scale(1024/108,1024/108);
      for (const [color,path,width] of paths) {
        ctx.fillStyle = ctx.strokeStyle = color;
        if (width) {
          ctx.lineCap = 'round';
          ctx.lineWidth = width;
          ctx.stroke(new Path2D(path));
        } else ctx.fill(new Path2D(path));
      }
    }
    const name = ['icon_bg.png','icon_fg2.png','icon_fg3.png'][i];
    button.textContent = name;
    const note = document.createElement('span');
    note.textContent = ['保存背景 ↓','保存前景 ↓','保存顶层 ↓'][i];
    button.append(note);
    button.onclick = () => {
      const save = document.createElement('a');
      save.download = name;
      save.href = paths ? layer.toDataURL('image/png') : layer.src;
      save.click();
      el('status').textContent = '已请求下载 ' + name;
    };
    el('save').append(button);
  });
}
for (const key of Object.keys(shapes)) el(key).onclick = () => { chosen = key; paint(); };
el('two').onchange = paint;
function shift(x,y) {
  Array.from(el('icon').children).forEach((c,i)=>{c.style.transform='translate('+x*i*4+'%,'+y*i*4+'%)';});
}
el('icon').onpointermove = e=>{
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const r = el('icon').getBoundingClientRect();
  shift((e.clientX-r.left)/r.width-.5,(e.clientY-r.top)/r.height-.5);
};
el('icon').onpointerleave = ()=>shift(0,0);
paint();
