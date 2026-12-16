'use strict';
// Build one low-poly mesh. No downloaded textures, shaders, fonts or model files.
const Coast = (() => {
  const {add, sub, mul, dot, unit, cross} = Tide;
  const {cos, sin, PI} = Math;
  const tau = 2*PI;
  const rgb = n => [(n>>16)/255, (n>>8 & 255)/255, (n & 255)/255];
  const paint = (color, factor=1) => mul(typeof color === 'number' ? rgb(color) : color, factor);
  function mesh() {
    const data = [];
    const tri = (a,b,c,color,alpha=1) => {
      const value = typeof color === 'number' ? rgb(color) : color;
      for (const p of [a,b,c]) data.push(...p, ...value, alpha);
    };
    const quad = (a,b,c,d,color,alpha) => {
      tri(a,b,c,color,alpha);
      tri(c,d,a,color,alpha);
    };
    return {data, tri, quad};
  }
  const offset = [0, -0.64, -3.52];
  function island() {
    const {data, tri, quad} = mesh();
    let seed = 1286;
    const rand = () => ((seed = (Math.imul(1664525, seed) + 1013904223) >>> 0)/4294967296);
    const light = unit([0.77,0.90,0.24]);
    function face(a,b,c,color) {
      const n = unit(cross(sub(b,a),sub(c,a)));
      const amount = 0.75 + 0.30*dot(n,light) + rand()*0.045;
      tri(a,b,c,add(paint(color,amount),[0,0.021,0.038]));
    }
    function ring(x,y,z,rx,rz=rx,count=12,roughness=0,phase=0) {
      return Array.from({length:count}, (_,i) => {
        const t = tau*i/count+phase, r = 1+roughness*(rand()-0.5);
        return [x+cos(t)*rx*r,y,z+sin(t)*rz*r];
      });
    }
    function band(bottom, top, color) {
      for (let i=0; i<top.length; i++) {
        const j = (i+1)%top.length;
        face(bottom[i],top[i],top[j],color);
        face(top[j],bottom[j],bottom[i],color);
      }
    }
    function cap(points, middle, color) {
      points.forEach((p,i) => tri(middle,p,points[(i+1)%points.length],color));
    }
    function disc(x,y,z,rx,rz,color,count=16) {
      cap(ring(x,y,z,rx,rz,count),[x,y,z],color);
    }
    function tube(x,y,z,r,top,h,color,sides=12) {
      const rim = ring(x,y+h,z,top,top,sides);
      band(ring(x,y,z,r,r,sides),rim,color);
      if (top) cap(rim,[x,y+h,z],paint(color,1.04));
    }
    function box(x,y,z,w,h,d,color,angle=0) {
      const point = (a,b) => [x+cos(angle)*a+sin(angle)*b,y,z-sin(angle)*a+cos(angle)*b];
      const base = [point(w/2,d/2),point(-w/2,d/2),point(-w/2,-d/2),point(w/2,-d/2)];
      const top = base.map(p=>add(p,[0,h,0]));
      band(base,top,color);
      quad(...top,color);
    }
    function rock(x,y,z,r,h,color) {
      const rim = ring(x,y+h*0.58,z,r,r*0.78,7,0.35);
      band(ring(x,y,z,r*0.92,r*0.79,7,0.4),rim,color);
      const peak = [x+r*0.20,y+h,z-r*0.06];
      rim.forEach((p,i)=>face(p,peak,rim[(i+1)%rim.length],color));
    }
    const water = -0.285;
    function pine(x,y,z,h,shade=0) {
      const palette = [[0x0e5658,0x14736a,0x289772],[0x14485a,0x126163,0x1f7a69],
                       [0x316052,0x4d8256,0x80ad53]][shade];
      tube(x,y,z,h*0.045,h*0.027,h*0.37,0x633e38,6);
      for (let i=0;i<3;i++)
        tube(x,y+h*(0.18+i*0.19),z,h*(0.225-i*0.035),0,h*0.45,palette[i],8);
    }
    // Distant blue headlands, stacks and small uninhabited islets.
    for (let i=0;i<42;i++) {
      const a = i/42*tau, r = 15+rand()*5;
      rock(sin(a)*r,water,-cos(a)*r,2.9+rand(),0.35+2.15*rand(),0x43809a);
    }
    for (const [x,z,r,h] of [[-4.65,-2.75,2.3,0.49],[4.96,-3.1,2.4,0.36],
                             [-3.78,-1.8,0.64,0.42],[6,0.75,2,0.74],[1.95,-5,1.28,0.26]]) {
      rock(x,water,z,r,h,0x386978);
      for (let i=0;i<12;i++) {
        const t = rand()-0.5;
        pine(x+t*r,water+h*0.63,z+rand()*0.31,0.20+rand()*0.55,1);
      }
    }
    // Flat grass on faceted basalt, sand and a thin line of surf.
    const rim = ring(0,0,0,1.41,0.74,28,0.16);
    disc(0,water+0.003,0,1.69,0.97,0xaff8df,48);
    disc(0,water+0.005,0,1.61,0.94,0xf4dc99,48);
    band(ring(0,water,0,1.55,0.86,28,0.13),rim.map(p=>add(p,[0,-0.064,0])),0x7a6557);
    band(rim.map(p=>add(p,[0,-0.078,0])),rim,0x71a447);
    cap(rim,[0,0,0],0xa4c64e);
    for (let i=0;i<37;i++) {
      const a = tau*i/37;
      if (Math.abs(cos(a)+0.08)<0.27) continue;
      const t = rand()*0.25+0.075;
      rock(cos(a)*1.51,water,sin(a)*0.88,t,0.08+t*0.62,rand()<0.5 ? 0x48515e:0x6f7270);
    }
    for (const [x,z,r] of [[-2.22,0.36,0.33],[1.94,0.11,0.27],[1.51,1.15,0.24],
                            [1.86,1.27,0.11],[-1.37,1.56,0.22],[-1.68,1.35,0.095]]) {
      disc(x,water,z,r*1.33,r*0.97,0xacf2d9);
      rock(x,water,z,r,r*0.73,0x435363);
    }
    for (const [x,z,h,i] of [[-1.14,0.08,0.63,0],[-1.01,-0.12,0.87,1],[-0.79,-0.33,0.65,0],
                              [-0.28,-0.46,0.46,2],[0.48,-0.31,0.58,1],[0.77,-0.29,0.77,0],
                              [1.04,-0.08,0.52,2],[0.72,0.12,0.44,0],[1.17,0.01,0.37,1]]) {
      disc(x-h*0.16,0.004,z,h*0.30,h*0.16,0x598847);
      pine(x,0,z,h,i);
    }
    // Path, flowers and bushes.
    for (let i=0;i<10;i++) disc(-0.19+0.26*i/10,0.006,0.69-i*0.065,0.123,0.074,0xf1ce80);
    for (let i=0;i<52;i++) {
      const x = (rand()-0.5)*2.32, z = rand()*0.47;
      if (Math.abs(x)<0.42 || x*x/1.6+z*z/0.34>1.0) continue;
      if (rand()<0.38) rock(x,0,z,rand()*0.13+0.05,rand()*0.17+0.05,rand()<0.6?0x638e2d:0x337353);
      else tube(x,0,z,0.011,0.021,0.03+rand()*0.055,rand()<0.6?0xffba33:0xfffcde,5);
    }
    // Red and ivory lighthouse, gallery, iron railing and lantern.
    const x = 0.09, z = -0.035, iron = 0x19384b, red = 0xef492f, ivory = 0xfff0cb;
    disc(-0.09,0.008,z,0.45,0.22,0x6f9541);
    tube(x,0,z,0.27,0.266,0.068,0x4c6273,18);
    for (let i=0;i<5;i++)
      tube(x,0.068+0.194*i,z,0.225-0.016*i,0.209-0.016*i,0.194,i%2?red:ivory,24);
    for (const [h,dx,r] of [[0.55,-0.017,0.177],[0.924,0,0.151]]) {
      box(x+dx,h-0.05,z+r,0.051,0.095,0.018,iron);
      box(x+dx,h-0.05,z+r+0.012,0.018,0.075,0.012,0xffca6e);
    }
    box(x,0.066,z+0.205,0.107,0.175,0.042,iron);
    box(x,0.071,z+0.23,0.071,0.142,0.018,0x955037);
    tube(x,1.02,z,0.152,0.237,0.064,iron,24);
    tube(x,1.083,z,0.24,0.24,0.026,0x233644,24);
    tube(x,1.109,z,0.13,0.13,0.202,0xffb642,16);
    for (let i=0;i<12;i++) {
      const a = tau*i/12;
      tube(x+0.225*sin(a),1.105,z+0.225*cos(a),0.007,0.007,0.082,iron,5);
      if (!(i%2)) tube(x+0.132*sin(a),1.109,z+0.132*cos(a),0.012,0.012,0.205,iron,6);
      box(x+0.222*sin(a),1.18,z+0.222*cos(a),0.127,0.012,0.012,iron,a);
    }
    tube(x,1.31,z,0.198,0.198,0.029,iron,18);
    tube(x,1.338,z,0.20,0.027,0.134,red,18);
    tube(x,1.46,z,0.014,0.009,0.103,iron,8);
    tri([x,1.56,z],[x,1.50,z],[x-0.138,1.524,z-0.025],0xfa482c);
    // Keeper's cottage to the west, warm roof shingles and a front porch.
    const hx=-0.55, hz=0.018;
    disc(hx-0.07,0.008,hz,0.38,0.24,0x70983e);
    box(hx,0,hz,0.49,0.252,0.34,ivory);
    for (const side of [-1,1]) {
      const rx=hx+side*0.248;
      tri([rx,0.25,hz-0.17],[rx,0.38,hz],[rx,0.25,hz+0.17],ivory);
      quad([hx-0.29,0.405,hz],[hx+0.29,0.405,hz],
           [hx+0.29,0.231,hz+side*0.214],[hx-0.29,0.231,hz+side*0.214],side>0?0xc8442e:0xf17642);
      box(hx+side*0.145,0.087,hz+0.18,0.079,0.085,0.019,iron);
      box(hx+side*0.145,0.098,hz+0.19,0.05,0.06,0.009,0xffbd52);
    }
    box(hx,0,hz+0.18,0.084,0.174,0.03,0x285561);
    box(hx-0.15,0.36,hz-0.035,0.07,0.134,0.08,0xe4cb9c);
    box(hx-0.15,0.47,hz-0.035,0.089,0.03,0.09,iron);
    for (let i=0;i<6;i++) box(0.34+i*0.132,0,0.37,0.028,0.123,0.026,ivory);
    box(0.67,0.069,0.37,0.704,0.024,0.024,ivory);
    // Pier, pilings and a little white sailboat.
    for (let i=0;i<10;i++) {
      box(-0.21,-0.105,0.73+i*0.072,0.32,0.039,0.068,i%2 ? 0xbe7745:0xe29b59);
      if (i%4===1 || i===9) for (const side of [-1,1]) {
        tube(-0.21+side*0.14,water,0.73+i*0.072,0.025,0.025,0.30,0x633728,7);
        tube(-0.21+side*0.14,-0.029,0.73+i*0.072,0.026,0.026,0.018,ivory,7);
      }
    }
    const bx = 1.12, bz = 1.12;
    disc(bx,water,bz,0.34,0.126,0x6cc9b4);
    const boatStart = data.length;
    band(ring(bx,water,bz,0.19,0.061),ring(bx,-0.185,bz,0.255,0.091),0xb03623);
    band(ring(bx,-0.185,bz,0.255,0.091),ring(bx,-0.155,bz,0.26,0.096),ivory);
    tube(bx,-0.21,bz,0.008,0.008,0.514,iron,6);
    tri([bx-0.016,0.28,bz],[bx-0.22,-0.10,bz],[bx-0.016,-0.082,bz+0.04],ivory);
    tri([bx+0.02,0.187,bz],[bx+0.19,-0.118,bz],[bx+0.02,-0.105,bz+0.03],0xffbd53);
    // Tag the boat and birds in the unused alpha channel of the opaque pass.
    for (let i=boatStart+6; i<data.length; i+=7) data[i]=2;
    for (const [x,y,z] of [[-1.11,0.99,-1.5],[-1.36,1.12,-1.2],[1.28,0.43,-1.1],
                           [1.50,0.55,-1],[-2.55,0.30,-1.7]]) {
      for (const s of [-1,1]) {
        const bird = data.length;
        tri([x,y,z],[x+s*0.064,y+0.033,z],[x+s*0.129,y+0.023,z-0.061],0x2a5361);
        data[bird+6]=3;
        data[bird+13]=3.5;
        data[bird+20]=4;
      }
    }
    // Bake local island coordinates into one static world buffer.
    for (let i=0;i<data.length;i+=7) for (let axis=0;axis<3;axis++) data[i+axis]+=offset[axis];
    return new Float32Array(data);
  }
  return {island};
})();
