'use strict';
(() => {
  const el = id => document.getElementById(id);
  const language = new URLSearchParams(location.search).get('lang') || navigator.language;
  const zh = /^zh/i.test(language);
  const text = zh ? {
    title: '潮汐灯塔', help: '方向键选择 · 回车收集', mission: '收集六颗星，点亮灯塔',
    aim: '指向星星并选择', win: '灯塔亮了！', replay: '再玩一次', exit: '退出', vr: '进入 VR',
    hold: '暂停', pause: '暂停片刻', resume: '继续游戏', restart: '重新开始', on: '开启声音', off: '关闭声音',
    how: '点击海岛上的金色星星，或用方向键选择，按回车收集。进入 VR 后指向星星并确认选择。',
    blocked: '未能进入 VR，仍可在这里继续。', miss: '瞄准金色星星，再试一次',
    noGL: '请在支持 WebGL 的浏览器中打开。', lost: '画面暂时中断，恢复后可继续。',
    noSound: '声音暂不可用。', retry: '请用系统菜单退出 VR 后重试。'
  } : {
    title: 'Tidekeeper', help: '← → Aim  ·  Enter to collect', mission: 'Collect six stars to light the beacon',
    aim: 'Point and select', win: 'The beacon is lit!', replay: 'Play again', exit: 'Exit', vr: 'Enter VR',
    hold: 'Pause', pause: 'On a break', resume: 'Resume', restart: 'Start over', on: 'Enable sound', off: 'Mute',
    how: 'Tap a golden star, or use the arrow keys to aim and Enter to collect. In VR, point at a star and select.',
    blocked: 'VR could not start. You can keep playing here.', miss: 'Aim for a gold star and try again',
    noGL: 'Open this game in a browser with WebGL.', lost: 'Graphics interrupted. Waiting to recover.',
    noSound: 'Audio unavailable.', retry: 'Use the system menu to exit VR before retrying.'
  };
  document.documentElement.lang = zh ? 'zh-CN' : 'en';
  const canvas = el('world');
  canvas.setAttribute('aria-label',text.how);
  for (const id of ['title','help','mission','resume','restart','how']) el(id).textContent = text[id];
  el('won').textContent = text.win;
  el('menu-title').textContent = text.pause;
  el('again').textContent = text.replay;
  el('vr').querySelector('span').textContent = text.vr;
  function label(button, str) {
    button.title = str;
    button.setAttribute('aria-label',str);
  }
  label(el('hold'),text.hold);
  label(el('audio'),text.on);
  let noticeTimer;
  function message(str, delay=1750) {
    clearTimeout(noticeTimer);
    el('notice').hidden = !str;
    el('notice').textContent = str;
    if (str && delay) noticeTimer = setTimeout(() => message(''), delay);
  }

  const gl = canvas.getContext('webgl', {alpha:false, antialias:true, xrCompatible:true})
          || canvas.getContext('webgl', {alpha:false, antialias:true});
  const motion = !matchMedia('(prefers-reduced-motion: reduce)').matches;
  const state = Tide.round(motion);
  let draw, camera, burst, audio, sound = false, aimed = null;
  let xr, entering = false, supported = false, desktopFrame;
  let dirty = true;
  function init() {
    try {
      if (!gl) throw Error('WebGL');
      draw = createRenderer(gl,text);
      message('');
    } catch (error) {
      console.error(error);
      draw = null;
      message(text.noGL,0);
      el('hold').disabled = el('audio').disabled = true;
      return false;
    }
    return true;
  }
  if (!init()) return;

  for (const _ of Tide.stars) {
    const icon = document.createElementNS('http://www.w3.org/2000/svg','svg');
    const use = document.createElementNS(icon.namespaceURI,'use');
    use.setAttribute('href','#spark');
    icon.append(use);
    el('lights').append(icon);
  }
  function update() {
    dirty = true;
    el('score').textContent = state.count + ' / ' + Tide.stars.length;
    Array.from(el('lights').children).forEach((s,i)=>s.classList.toggle('found',i<state.count));
    el('mission').hidden = el('help').hidden = state.complete;
    el('finish').hidden = !state.complete || !!xr;
    el('vr').hidden = !supported || !!xr;
    el('vr').disabled = entering || state.paused;
    el('hold').disabled = entering || !!xr;
  }

  el('audio').onclick = async () => {
    try {
      if (!audio) audio = new AudioContext();
      await audio.resume();
      sound = !sound;
      el('audio').querySelector('use').setAttribute('href',sound?'#sound':'#mute');
      label(el('audio'),sound?text.off:text.on);
      if (sound) note(523,0);
    } catch { message(text.noSound); }
  };
  function note(frequency, delay) {
    if (!sound || audio.state !== 'running') return;
    const start = audio.currentTime+delay;
    const osc = audio.createOscillator(), envelope = audio.createGain();
    osc.frequency.value = frequency;
    envelope.gain.setValueAtTime(.0001,start);
    envelope.gain.exponentialRampToValueAtTime(.085,start+.018);
    envelope.gain.exponentialRampToValueAtTime(.0001,start+.55);
    osc.connect(envelope).connect(audio.destination);
    osc.start(start);
    osc.stop(start+.56);
  }

  function reset() {
    state.reset();
    aimed = burst = null;
    message('');
    update();
    if (!xr) canvas.focus();
  }
  el('again').onclick = reset;
  function pause() {
    if (xr || entering || state.paused || !draw) return;
    state.pause(true);
    el('menu').showModal();
    update();
  }
  function resume() {
    el('menu').close();
    state.pause(false);
    update();
    canvas.focus();
  }
  el('hold').onclick = pause;
  el('menu').oncancel = e => { e.preventDefault(); resume(); };
  el('resume').onclick = resume;
  el('restart').onclick = () => { resume(); reset(); };

  function pick(target) {
    if (state.paused || entering || !draw) return;
    if (target?.id === 'exit') return void xr?.end();
    if (target?.id === 'replay') return reset();
    if (!target) {
      if (!state.complete && !xr) message(text.miss,950);
      return;
    }
    if (!state.collect(target.id)) return;
    message('');
    aimed = null;
    canvas.style.cursor = '';
    if (motion) burst = {point:target.point, time:state.time};
    note([392,440,523,587,659,784][state.count-1],0);
    if (state.complete) {
      note(988,.16); note(1175,.32);
      if (!xr) requestAnimationFrame(() => el('again').focus());
    }
    update();
  }
  function pointerTarget(e) {
    const b = canvas.getBoundingClientRect();
    const ray = camera.ray((e.clientX-b.left)/b.width,(e.clientY-b.top)/b.height);
    return Tide.nearest(ray,state.targets(false,camera.narrow));
  }
  canvas.onpointermove = e => {
    if (!camera || xr || state.paused || e.pointerType==='touch') return;
    const hit = pointerTarget(e)?.id ?? null;
    if (hit === aimed) return;
    aimed = hit;
    dirty = true;
    canvas.style.cursor = aimed === null ? '' : 'pointer';
  };
  canvas.onpointerleave = () => { aimed = null; dirty = true; };
  canvas.onclick = e => { if (camera && !xr) pick(pointerTarget(e)); };
  window.addEventListener('keydown',e => {
    if (xr || entering || e.metaKey || e.altKey || e.ctrlKey || e.repeat || !draw) return;
    if (e.key.toLowerCase()==='p') return state.paused ? resume() : pause();
    if (state.paused || state.complete) return;
    if (e.key==='Escape') return pause();
    const list = state.targets(false,camera?.narrow);
    if (['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)) {
      e.preventDefault();
      canvas.focus();
      list.sort((a,b) => a.point[0]/-a.point[2] - b.point[0]/-b.point[2]);
      const step = ['ArrowRight','ArrowDown'].includes(e.key) ? 1 : -1;
      const i = list.findIndex(t=>t.id===aimed);
      aimed = list[(i<0 ? (step>0 ? 0 : list.length-1) : (i+step+list.length)%list.length)].id;
      dirty = true;
    } else if (['Enter',' '].includes(e.key) && e.target===canvas && aimed!==null) {
      e.preventDefault();
      pick(list.find(t=>t.id===aimed));
    }
  });

  function desktop(ms) {
    if (xr || !draw) return;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    const ratio = Math.min(devicePixelRatio, 2, Math.sqrt(2304000 / (w*h || 1)));
    const width = Math.max(1, Math.round(w*ratio)), height = Math.max(1, Math.round(h*ratio));
    if (canvas.width!==width || canvas.height!==height || !camera) {
      canvas.width = width;
      canvas.height = height;
      camera = Tide.desktop(Math.max(w,1),Math.max(h,1));
      dirty = true;
    }
    state.tick(ms,!document.hidden);
    if (!document.hidden && (dirty || (motion && !state.paused))) {
      const views = [{...camera,viewport:{x:0,y:0,width,height}}];
      draw({state,framebuffer:null,views,xr:false,hover:[aimed],rays:[],burst,motion,narrow:camera.narrow});
      dirty = false;
    }
    desktopFrame = requestAnimationFrame(desktop);
  }
  function startDesktop() {
    cancelAnimationFrame(desktopFrame);
    state.tick(0,false);
    dirty = true;
    // Establish the projection and render before accepting the first tap.
    // A backgrounded or busy WebView can defer its first animation callback.
    desktop(performance.now());
  }
  document.addEventListener('visibilitychange', () => {
    state.tick(0,false);
    dirty = true;
    if (document.hidden && !xr && !entering && state.count && !state.complete) pause();
  });

  // The event frame is only valid during the select callback. Sample the input
  // ray there instead of reusing whichever controller hovered on the last frame.
  async function enter() {
    if (!supported || entering || xr || state.paused || !draw) return;
    entering = true;
    update();
    let session, space, layer, tracking = false, closing = false, failure, timer;
    const run = {end};
    const current = () => xr === run && !closing;
    const visible = () => session.visibilityState === 'visible';
    function restore() {
      if (xr !== run) return;
      clearTimeout(timer);
      session.removeEventListener('select',select);
      session.removeEventListener('visibilitychange',visibility);
      session.removeEventListener('end',restore);
      xr = null;
      update();
      if (gl.isContextLost()) message(text.lost,0);
      else if (failure) message(failure);
      startDesktop();
    }
    async function end() {
      if (!current()) return;
      closing = true;
      timer = setTimeout(()=>{ failure = text.retry; restore(); },4000);
      try { await session.end(); }
      catch { failure = text.retry; }
      finally { restore(); }
    }
    function visibility() {
      tracking = false;
      state.tick(0,false);
    }
    function select(event) {
      if (!current() || !tracking || !visible() || !space) return;
      const ray = Tide.targetRay(event.frame,event.inputSource,space);
      if (ray) pick(Tide.nearest(ray,state.targets(true)));
    }
    function frame(ms,f) {
      if (!current()) return;
      try {
        const pose = visible() && f.getViewerPose(space);
        tracking = !!pose;
        state.tick(ms,tracking);
        const views = [], hover = [], rays = [];
        if (pose) {
          const targets = state.targets(true);
          for (const source of session.inputSources) {
            const ray = Tide.targetRay(f,source,space);
            if (!ray) continue;
            const hit = Tide.nearest(ray,targets);
            if (hit) hover.push(hit.id);
            rays.push({...ray,distance:hit?.distance});
          }
          for (const eye of pose.views) {
            views.push({view:eye.transform.inverse.matrix,projection:eye.projectionMatrix,
                        viewport:layer.getViewport(eye)});
          }
        }
        draw({state,framebuffer:layer.framebuffer,views,xr:true,hover,rays,burst,motion});
        session.requestAnimationFrame(frame);
      } catch {
        failure = text.blocked;
        void end();
      }
    }
    try {
      session = await navigator.xr.requestSession('immersive-vr');
      xr = run;
      entering = false;
      cancelAnimationFrame(desktopFrame);
      session.addEventListener('end', restore, {once:true});
      session.addEventListener('select', select);
      session.addEventListener('visibilitychange', visibility);
      update();
      if (gl.makeXRCompatible) await gl.makeXRCompatible();
      if (!current()) return;
      layer = new XRWebGLLayer(session,gl);
      session.updateRenderState({baseLayer:layer,depthNear:0.05,depthFar:70});
      space = await session.requestReferenceSpace('local');
      if (!current()) return;
      visibility();
      session.requestAnimationFrame(frame);
    } catch {
      if (session) {
        // Setup may finish after this session ended and a new request started.
        if (!current()) return;
        failure = text.blocked;
        await end();
      } else {
        entering = false;
        message(text.blocked);
        update();
      }
    }
  }
  el('vr').onclick = enter;
  if (isSecureContext && navigator.xr) {
    navigator.xr.isSessionSupported('immersive-vr').then(value => {
      supported = value;
      update();
    }).catch(() => { supported = false; });
  }
  canvas.addEventListener('webglcontextlost',e => {
    e.preventDefault();
    draw = null;
    message(text.lost,0);
    void xr?.end();
  });
  canvas.addEventListener('webglcontextrestored',() => {
    if (init() && !xr) startDesktop();
  });
  update();
  startDesktop();
})();
