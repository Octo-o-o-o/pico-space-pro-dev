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
const el = id=>document.getElementById(id);
let chosen = 'stage';
function paint() {
  el('icon').replaceChildren();
  el('save').replaceChildren();
  el('status').textContent = '';
  for (const key of Object.keys(shapes)) el(key).setAttribute('aria-pressed',String(key===chosen));
  const [background, middle, top] = shapes[chosen];
  const layers = el('two').checked ? [null,[...middle,...top]] : [null,middle,top];
  layers.forEach((paths,i)=>{
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1024;
    // A translucent backing surface can leave sub-255 alpha after gradient dithering.
    // Keep the background opaque even on engines that ignore the context option.
    const ctx = canvas.getContext('2d',{alpha:paths !== null});
    if (!paths) {
      ctx.fillStyle = background[0];
      ctx.fillRect(0,0,1024,1024);
      const gradient = ctx.createLinearGradient(180,1000,810,0);
      gradient.addColorStop(0,background[0]);
      gradient.addColorStop(1,background[1]);
      ctx.fillStyle = gradient;
      ctx.fillRect(0,0,1024,1024);
    } else {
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
    el('icon').append(canvas);
    const name = ['icon_bg.png','icon_fg2.png','icon_fg3.png'][i];
    const button = document.createElement('button');
    button.textContent = name;
    const note = document.createElement('span');
    note.textContent = ['保存背景 ↓','保存前景 ↓','保存顶层 ↓'][i];
    button.append(note);
    button.onclick = () => {
      const save = document.createElement('a');
      save.download = name;
      save.href = canvas.toDataURL('image/png');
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
