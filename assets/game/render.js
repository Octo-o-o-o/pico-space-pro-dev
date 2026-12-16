'use strict';
function createRenderer(gl, labels) {
  const {add, sub, mul, unit, cross} = Tide;
  const {cos, sin, PI} = Math, tau = 2*PI;
  const {island} = Coast;
  function program(vertex, fragment) {
    const p = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, source);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
      gl.deleteShader(s);
    }
    gl.bindAttribLocation(p, 0, 'position');
    gl.bindAttribLocation(p, 1, 'ink');
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
    const matrix = name => {
      const id = gl.getUniformLocation(p, name);
      return m => gl.uniformMatrix4fv(id, false, m);
    };
    const view = matrix('view'), projection = matrix('projection');
    const clock = gl.getUniformLocation(p, 'time');
    const light = gl.getUniformLocation(p, 'light');
    return (camera, time, lit) => {
      gl.useProgram(p);
      view(camera.view);
      projection(camera.projection);
      gl.uniform1f(clock, time);
      gl.uniform1f(light, lit);
    };
  }
  const sky = program(`
    attribute vec2 position;
    uniform mat4 view, projection;
    varying vec3 ray, origin;
    void main() {
      vec2 xy = (position + projection[2].xy) / vec2(projection[0][0], projection[1][1]);
      ray = vec3(xy, -1.) * mat3(view);
      origin = -view[3].xyz * mat3(view);
      gl_Position = vec4(position, 1., 1.);
    }`,`
    precision highp float;
    uniform float time, light;
    varying vec3 ray, origin;
    void main() {
      vec3 d = normalize(ray);
      vec3 sun = normalize(vec3(.47,.24-.145*light,-1.));
      float glow = length(d-sun);
      vec3 line = mix(vec3(1.,.877,.687),vec3(1.,.661,.436),light);
      vec3 air = mix(vec3(.075,.586,.774),vec3(.097,.127,.378),light);
      vec3 c = mix(line,air,smoothstep(-.055,.45,d.y));
      c += vec3(.036,.089,.12)*smoothstep(.46,.94,d.y);
      c += vec3(.34,.234,.10) * exp(-8.*glow);
      c = mix(c,vec3(1.,.986,.811),1.-smoothstep(.066,.068,glow));
      if (d.y > .035 && d.y < .42) {
        vec2 sky = vec2(atan(d.x,-d.z),d.y);
        // Distant scalloped clouds wrap around the horizon.
        sky.x += .048*sin(time*.055);
        vec2 p = vec2(fract((sky.x+.24)/.92)-.5,(sky.y-.137)*1.17);
        float cloud = min(length(p-vec2(-.11,0.))-.069,length(p-vec2(.014,.037))-.091);
        cloud = min(cloud,length(p-vec2(.10,.019))-.054);
        cloud = min(cloud,length(p-vec2(.145,0.))-.029);
        cloud = min(cloud,length(p-vec2(-.055,.006))-.051);
        cloud = max(cloud,-p.y-.013);
        vec3 cream = mix(vec3(1.,.962,.815),vec3(.98,.657,.608),light);
        float shade = smoothstep(-.024,.069,p.y);
        c = mix(c,cream*vec3(.86+shade*.14,.94+shade*.06,1.),(1.-smoothstep(-.002,.002,cloud))*.92);
      }
      if (d.y < -.001) {
        float distance = max(.001, .925 + origin.y) / -d.y;
        vec2 p = origin.xz + distance*d.xz;
        float w = sin(p.y*52.+sin(p.x*5.4)+time*1.5)+sin(p.y*25.-p.x*3.-time);
        float band = smoothstep(1.17,1.33,w)*.18 + smoothstep(1.85,1.92,w)*.20;
        vec3 sea = mix(vec3(.0,.315,.454),vec3(.035,.77,.745),smoothstep(1.,3.7,distance));
        sea = mix(sea,vec3(.56,.82,.79),smoothstep(4.,11.,distance));
        float reflection = 1.-smoothstep(.0,.29,abs(d.x-.43+w*.017));
        sea += vec3(.14,.21,.17)*band + vec3(1.,.75,.436)*reflection*(.12+band*1.38);
        float shallow = length((p-vec2(0.,-3.52))*vec2(.57,1.));
        sea += vec3(.086,.177,.031)*(1.-smoothstep(.9,1.43,shallow));
        float foam = abs(shallow-.995-.017*w);
        sea += vec3(.42,.285,.24)*(1.-smoothstep(.0,.024,foam))*max(0.,w*.8);
        sea *= .8+.20*smoothstep(.85,1.16,shallow);
        sea = mix(sea,vec3(.59,.778,.785),smoothstep(13.,38.,distance));
        c = sea * (1.-.32*light);
      }
      gl_FragColor = vec4(c, 1.);
    }`);
  const solids = program(`
    attribute vec3 position;
    attribute vec4 ink;
    uniform mat4 view, projection;
    uniform float light, time;
    varying vec4 color;
    void main() {
      vec3 world = position;
      if (ink.a == 2.) {
        world.y += .014*sin(time*1.9)+.051*sin(time*1.2)*(world.x-1.12);
        world.x += .021*sin(time*1.16);
      }
      if (ink.a >= 3.) {
        world.x += .205*sin(time*.45+position.z);
        world.y += (ink.a-3.)*.046*sin(time*3.6)+.057*sin(time*.77+position.z);
      }
      vec4 p = view*vec4(world,1.);
      float fog = smoothstep(4.2,15.,-p.z);
      vec3 rgb = mix(ink.rgb,vec3(.68,.826,.828),fog*.90);
      vec3 shadows = mix(rgb*vec3(.46,.54,.7),rgb,smoothstep(.6,1.2,rgb.r)*.75);
      color = vec4(mix(rgb,shadows,light*(1.-smoothstep(.79,.98,rgb.g)*smoothstep(.8,1.,rgb.r))),ink.a);
      gl_Position = projection*p;
    }`,`
    precision mediump float;
    varying vec4 color;
    void main() { gl_FragColor = color; }`);
  const hud = program(`
    attribute vec3 position;
    attribute vec2 ink;
    uniform mat4 view, projection;
    varying vec2 uv;
    void main() {
      uv = ink;
      gl_Position = projection*view*vec4(position,1.);
    }`,`
    precision mediump float;
    uniform sampler2D image;
    varying vec2 uv;
    void main() { gl_FragColor = texture2D(image, uv); }`);
  function buffer(data) {
    const b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    if (data) gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
    return b;
  }
  const landscape = island();
  const land = buffer(landscape);
  const moving = buffer();
  const background = buffer(new Float32Array([-1,-1,3,-1,-1,3]));
  const signs = [];
  function sign([x,y,z], width, height, row) {
    const vertex = (u,v) => [x+(u-.5)*width,y+(.5-v)*height,z,u,(row+v)/3];
    signs.push(...vertex(0,0),...vertex(1,0),...vertex(1,1),...vertex(0,0),...vertex(1,1),...vertex(0,1));
  }
  sign([0,0.87,-2.5],1.26,.191,0);
  sign(Tide.leave,.298,.139,1);
  sign(Tide.replay,.55,.182,2);
  const boards = buffer(new Float32Array(signs));
  const sheet = document.createElement('canvas');
  sheet.width = 768;
  sheet.height = 384;
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  let lastLabel;
  function showLabels(state) {
    if (state.count === lastLabel) return;
    const ctx = sheet.getContext('2d');
    ctx.clearRect(0,0,768,384);
    const title = (state.complete ? labels.win : labels.aim) + '   ' + state.count + ' / 6';
    for (const [i,text] of [title,labels.exit,labels.replay].entries()) {
      ctx.fillStyle = '#0b3445';
      ctx.beginPath();
      ctx.roundRect(1,128*i+1,766,126,58);
      ctx.fill();
      ctx.fillStyle = '#fff5c9';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.save();
      ctx.translate(384,i*128+64);
      ctx.scale([1,3.15,2.15][i],1);
      ctx.font = 'bold 49px sans-serif';
      ctx.fillText(text,0,0,710/[1,3.15,2.15][i]);
      ctx.restore();
    }
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,sheet);
    lastLabel = state.count;
  }

  // Reuse CPU and GPU storage across frames. The two eyes share a single upload.
  let vertices = new Float32Array(4096*7);
  let used = 0, capacity = 0;
  function vertex(x,y,z,color,alpha) {
    if (used === vertices.length) {
      const grown = new Float32Array(vertices.length*2);
      grown.set(vertices);
      vertices = grown;
    }
    vertices[used++] = x;
    vertices[used++] = y;
    vertices[used++] = z;
    vertices[used++] = (color>>16)/255;
    vertices[used++] = (color>>8 & 255)/255;
    vertices[used++] = (color & 255)/255;
    vertices[used++] = alpha;
  }
  function tri(a,b,c,color,alpha) {
    vertex(...a,color,alpha);
    vertex(...b,color,alpha);
    vertex(...c,color,alpha);
  }
  const circle = Array.from({length:33},(_,i)=>[cos(tau*i/32),sin(tau*i/32)]);
  function halo([x,y,z],r,color,alpha,inner=0) {
    for (let i=0;i<32;i++) {
      const [ax,ay] = circle[i], [bx,by] = circle[i+1];
      vertex(x+ax*inner,y+ay*inner,z,color,alpha);
      vertex(x+ax*r,y+ay*r,z,color,inner ? alpha : 0);
      vertex(x+bx*r,y+by*r,z,color,inner ? alpha : 0);
      if (inner) {
        vertex(x+bx*r,y+by*r,z,color,alpha);
        vertex(x+bx*inner,y+by*inner,z,color,alpha);
        vertex(x+ax*inner,y+ay*inner,z,color,alpha);
      }
    }
  }
  const gold = [0xfff9b0,0xfffcc7,0xffd355,0xffb22c,0xff8817,0xffb124,0xffcb27,0xfff898];
  function sparkle([x,y,z],r,color,alpha=1,facets=false,turn=0) {
    let a = x+r*cos(turn)*.86, b = y+r*sin(turn);
    for (let i=0;i<8;i++) {
      const fill = facets ? gold[i] : color;
      vertex(x,y,z+.012,fill,alpha);
      vertex(a,b,z,fill,alpha);
      const angle = turn+PI*(i+1)/4, d = i%2 ? r : .42*r;
      a = x+d*cos(angle)*.86;
      b = y+d*sin(angle);
      vertex(a,b,z,fill,alpha);
    }
  }
  function details(state, hover, rays, burst, lit, motion, narrow) {
    used = 0;
    const t = state.time * (motion ? 1 : 0);
    for (const {id, point} of state.targets(false,narrow)) {
      const hot = hover.includes(id);
      const r = (hot ? 1.19 : 1) * (narrow ? -point[2]*0.044 : 0.119) * (1+0.053*sin(3*t+id));
      const spin = 0.11*sin(t*2+id);
      halo(point,r*1.85,0xffb726,hot ? .61:.42);
      halo(point,r*1.26,0xffdb45,hot ? .72:.44);
      if (hot) halo(point,r*1.30,0xfff7d7,1,r*1.235);
      sparkle(point,r*1.11,0xa15517,0.94,false,spin);
      sparkle(point,r*1.04,0xfffdea,1,false,spin);
      sparkle(point,r*0.90,0,1,true,spin);
      sparkle([point[0],point[1],point[2]+.018],r*.42,0xfffbe3);
      for (let i=0;i<3;i++) {
        const a = t*0.91+i*2.09+id;
        sparkle(add(point,[cos(a)*r*1.18,sin(a)*r*1.18,.02]),.014+.006*sin(t*2+i),0xfffbc3);
      }
    }
    if (burst) {
      const age = state.time - burst.time;
      if (age<0.78) {
        for (let i=0;i<21;i++) {
          const a=i*2.40, radius=(0.17+0.071*(i%6))*age;
          const fly=[radius*cos(a), radius*sin(a)+age*.46-.60*age*age,age*.16];
          sparkle(add(burst.point,fly),.028*(1-age),i%2?0xffbb1e:0xfff9be,1-age);
        }
      }
    }
    // The lantern actually projects rotating beams in 3D when the last light is found.
    if (lit>0) {
      const bulb = [.09,.567,-3.555];
      for (const direction of [t*.51,t*.51+PI]) {
        const end = add(bulb,[cos(direction)*3.9,0,sin(direction)*3.9]);
        const side = [sin(direction)*.40,0,-cos(direction)*.40];
        const point = a => add(end,add(mul(side,cos(a)),[0,sin(a)*.29,0]));
        for (let i=0;i<8;i++) tri(bulb,point(tau*i/8),point(tau*(i+1)/8),0xfff39d,lit*.115);
      }
      halo([.09,.573,-3.403],.286,0xffc236,.23*lit);
      halo([.09,.573,-3.398],.173,0xffe965,.52*lit);
      sparkle([.09,.573,-3.39],.141,0xfffbe5,lit);
    }
    for (const {origin,direction,distance} of rays) {
      const at = add(origin,mul(direction,distance||2.12));
      const side = mul(unit(cross(direction,[0,1,0])),.002);
      const start = add(origin,mul(direction,.105));
      const a = sub(start,side), b = add(at,side);
      tri(a,add(start,side),b,0xfefce9,.59);
      tri(b,sub(at,side),a,0xfefce9,.59);
      halo(at,.018,0x1b4250,1,.012);
      halo(at,.013,0xfffbeb,1,.006);
    }
    gl.bindBuffer(gl.ARRAY_BUFFER,moving);
    if (capacity < vertices.byteLength) {
      capacity = vertices.byteLength;
      gl.bufferData(gl.ARRAY_BUFFER,capacity,gl.DYNAMIC_DRAW);
    }
    gl.bufferSubData(gl.ARRAY_BUFFER,0,vertices.subarray(0,used));
    return used/7;
  }

  function begin(buffer, size, colors) {
    gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0,size,gl.FLOAT,false,(size+colors)*4,0);
    if (colors) {
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(1,colors,gl.FLOAT,false,(size+colors)*4,size*4);
    } else gl.disableVertexAttribArray(1);
  }
  return ({state,framebuffer,views,xr,hover,rays,burst,motion,narrow=false}) => {
    gl.bindFramebuffer(gl.FRAMEBUFFER,framebuffer);
    gl.depthMask(true);
    gl.clearColor(.08,.31,.41,1);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    if (!views.length) return;
    const lit = state.complete ? (motion ? Math.min(1,(state.time-burst.time)*1.3) : 1) : 0;
    const count = details(state,hover,rays,burst,lit,motion,narrow);
    if (xr) showLabels(state);
    for (const eye of views) {
      const v = eye.viewport;
      gl.viewport(v.x,v.y,v.width,v.height);
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      sky(eye,motion ? state.time:0,lit);
      begin(background,2,0);
      gl.drawArrays(gl.TRIANGLES,0,3);
      gl.enable(gl.DEPTH_TEST);
      gl.depthMask(true);
      solids(eye,motion ? state.time : 0,lit);
      begin(land,3,4);
      gl.drawArrays(gl.TRIANGLES,0,landscape.length/7);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);
      begin(moving,3,4);
      gl.drawArrays(gl.TRIANGLES,0,count);
      if (xr) {
        hud(eye,state.time,lit);
        gl.bindTexture(gl.TEXTURE_2D,tex);
        begin(boards,3,2);
        gl.drawArrays(gl.TRIANGLES,0,state.complete ? 18 : 12);
      }
    }
    gl.depthMask(true);
  };
}
