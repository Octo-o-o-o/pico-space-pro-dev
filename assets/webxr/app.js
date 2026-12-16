'use strict';
const el = id => document.getElementById(id);
const statusText = text => { el('state').textContent = text; };
const modes = ['vr', 'ar'];
const available = {};
let busy = false;
let active = null;
let graphics;

function controls() {
  for (const mode of modes) el(mode).disabled = busy || !!active || !available[mode];
  el('end').disabled = !active || active.ending;
}

async function probe() {
  if (!isSecureContext) return statusText('Open on localhost or HTTPS.');
  if (!navigator.xr) return statusText('WebXR is unavailable in this browser.');
  const results = await Promise.all(modes.map(async mode => {
    try {
      available[mode] = await navigator.xr.isSessionSupported('immersive-' + mode);
      return available[mode] ? 'supported' : 'unavailable';
    } catch (error) { return 'probe failed (' + error.name + ')'; }
  }));
  el('support').textContent = 'VR ' + results[0] + ' · AR ' + results[1];
  statusText(modes.some(m => available[m]) ? 'Choose a mode.' : 'No immersive mode confirmed.');
  controls();
}

// A small world-space diamond 1.5 m in front of the local origin.
function renderer(gl) {
  const program = gl.createProgram();
  function shader(type, source) {
    const item = gl.createShader(type);
    gl.shaderSource(item, source);
    gl.compileShader(item);
    if (!gl.getShaderParameter(item, gl.COMPILE_STATUS)) throw Error('Shader compilation failed');
    gl.attachShader(program, item);
    gl.deleteShader(item);
  }
  shader(gl.VERTEX_SHADER, `
    attribute vec2 point;
    uniform mat4 view, projection;
    void main() { gl_Position = projection * view * vec4(point * 0.24, -1.5, 1.0); }`);
  shader(gl.FRAGMENT_SHADER, `
    precision mediump float;
    uniform vec3 color;
    void main() { gl_FragColor = vec4(color, 1.0); }`);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error('Link failed');
  gl.useProgram(program);
  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0,1, -1,0, 0,-1, 1,0]), gl.STATIC_DRAW);
  const point = gl.getAttribLocation(program, 'point');
  gl.enableVertexAttribArray(point);
  gl.vertexAttribPointer(point, 2, gl.FLOAT, false, 0, 0);
  const proj = gl.getUniformLocation(program, 'projection');
  const view = gl.getUniformLocation(program, 'view');
  const color = gl.getUniformLocation(program, 'color');
  return (layer, pose, selected) => {
    gl.bindFramebuffer(gl.FRAMEBUFFER, layer.framebuffer);
    gl.clear(gl.COLOR_BUFFER_BIT);
    if (!pose) return;
    if (selected) gl.uniform3f(color, 1, .61, .1);
    else gl.uniform3f(color, .13, .94, .84);
    for (const eye of pose.views) {
      const v = layer.getViewport(eye);
      gl.viewport(v.x, v.y, v.width, v.height);
      gl.uniformMatrix4fv(proj, false, eye.projectionMatrix);
      gl.uniformMatrix4fv(view, false, eye.transform.inverse.matrix);
      gl.drawArrays(gl.TRIANGLE_FAN, 0, 4);
    }
  };
}

// XR layers belong to a session. The canvas, program and buffers can outlive it.
async function getGraphics() {
  if (graphics && !graphics.gl.isContextLost()) return graphics;
  const gl = document.createElement('canvas').getContext('webgl', {alpha: true, xrCompatible: true});
  if (!gl) throw Error('No WebGL context');
  try {
    if (gl.makeXRCompatible) await gl.makeXRCompatible();
    return graphics = {gl, draw: renderer(gl)};
  } catch (error) {
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    throw error;
  }
}

async function enter(mode) {
  if (busy || active || !available[mode]) return;
  busy = true;
  controls();
  statusText('Requesting ' + mode.toUpperCase() + '…');
  let session, failure, timer;
  let frames = 0, views = 0, selects = 0;
  const run = {ending: false, finish};
  function report() {
    el('frames').textContent = frames;
    el('views').textContent = views;
    el('selects').textContent = selects;
  }
  report();
  function reset() {
    if (active !== run) return;
    clearTimeout(timer);
    session.removeEventListener('select', select);
    session.removeEventListener('end', reset);
    report();
    active = null;
    controls();
    statusText(failure || 'Session ended.');
  }
  function select() {
    if (active === run && !run.ending) { selects++; report(); }
  }
  function unconfirmed(reason) {
    if (active !== run) return;
    failure = (failure ? failure + ' ' : '') + 'Exit unconfirmed (' + reason + '). Use system exit before retrying.';
    reset();
  }
  async function finish() {
    if (active !== run || run.ending) return;
    run.ending = true;
    controls();
    // Do not depend on an end event to recover the page after a broken session.
    timer = setTimeout(() => unconfirmed('timeout'), 4000);
    try {
      await session.end();
      reset();
    } catch (error) { unconfirmed(error.name); }
  }
  function fail(step, error) {
    if (active !== run || run.ending) return;
    failure = step + ' failed (' + error.name + ').';
    statusText(failure);
    void finish();
  }
  let step = 'Session request';
  try {
    // Keep this call in the user gesture. Never probe asynchronously before requesting.
    session = await navigator.xr.requestSession('immersive-' + mode);
    busy = false;
    active = run;
    session.addEventListener('end', reset, {once: true});
    session.addEventListener('select', select);
    controls();
    step = 'WebGL setup';
    const {gl, draw} = await getGraphics();
    if (active !== run || run.ending) return;
    gl.clearColor(0, 0, 0, mode === 'ar' ? 0 : 1);
    const layer = new XRWebGLLayer(session, gl);
    session.updateRenderState({baseLayer: layer});
    step = 'Local reference space';
    const space = await session.requestReferenceSpace('local');
    if (active !== run || run.ending) return;
    function frame(time, xrFrame) {
      if (active !== run || run.ending) return;
      try {
        if (gl.isContextLost()) throw Error('WebGL context lost');
        const pose = xrFrame.getViewerPose(space);
        draw(layer, pose, selects % 2);
        if (pose) {
          views = pose.views.length;
          if (++frames === 1 || frames % 30 === 0) report();
        }
        session.requestAnimationFrame(frame);
      } catch (error) { fail('Drawing', error); }
    }
    step = 'Frame request';
    session.requestAnimationFrame(frame);
    statusText(mode.toUpperCase() + ' session active.');
  } catch (error) {
    if (session) fail(step, error);
    else {
      busy = false;
      controls();
      statusText(step + ' failed (' + error.name + ').');
    }
  }
}

for (const mode of modes) el(mode).onclick = () => enter(mode);
el('end').onclick = () => active?.finish();
void probe();
