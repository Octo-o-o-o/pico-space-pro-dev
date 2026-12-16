// Local assets only. The WebXR runtime and hand/controller poses are synthetic.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium, webkit} = require('playwright');

function runtime() {
  const test = window.lab = {entered:0, sessions:[], draws:[], uploads:0, allocations:0};
  const glPrototype = WebGLRenderingContext.prototype;
  glPrototype.makeXRCompatible = async function () {};
  const allocate = glPrototype.bufferData, upload = glPrototype.bufferSubData;
  glPrototype.bufferData = function (...args) {
    if (args[2]===this.DYNAMIC_DRAW) test.allocations++;
    return allocate.apply(this,args);
  };
  glPrototype.bufferSubData = function (...args) {
    if (test.record) test.uploads++;
    return upload.apply(this,args);
  };
  const draw = glPrototype.drawArrays;
  glPrototype.drawArrays = function (...args) {
    if (test.record) test.draws.push([...this.getParameter(this.VIEWPORT)]);
    return draw.apply(this,args);
  };
  const input = {targetRaySpace:{}};
  class Session extends EventTarget {
    visibilityState = 'visible';
    inputSources = [input];
    updateRenderState(options) { this.layer = options.baseLayer; }
    async requestReferenceSpace(name) {
      if (name!=='local'||test.noSpace) throw new DOMException('Unavailable','NotSupportedError');
      if (test.delaySpace) return new Promise((_,reject)=>{ test.rejectSpace=reject; });
      return {};
    }
    requestAnimationFrame(cb) { this.frame = cb; }
    aim(id) {
      // A ray starts at a controller, not the viewer. Omitting its translation should miss.
      const point = Tide.round(false).targets(true).find(t=>t.id===id)?.point
        || (id==='replay' ? Tide.replay : [2,1,0]);
      const origin = [.34,-.30,-.1];
      const dir = Tide.unit(Tide.sub(point,origin));
      return () => id==='none' ? null : {transform:{matrix:[1,0,0,0,0,1,0,0,...Tide.mul(dir,-1),0,...origin,1]}};
    }
    tick(tracked=true, id='miss') {
      const {gl} = this.layer;
      const width = gl.drawingBufferWidth/2, height = gl.drawingBufferHeight;
      const camera = Tide.desktop(width,height);
      const views = [-.031,.031].map((offset,index)=>{
        const matrix = new Float32Array(camera.view);
        matrix[12] = offset;
        return {index,projectionMatrix:camera.projection,transform:{inverse:{matrix}}};
      });
      test.record = true;
      test.draws = [];
      test.uploads = 0;
      const cb = this.frame;
      this.frame = null;
      cb(performance.now(),{getViewerPose:()=>tracked?{views}:null,getPose:this.aim(id)});
      test.record = false;
      const colors = views.map(eye=>{
        const pixel = new Uint8Array(4);
        gl.readPixels(width*(eye.index+.20),height*.77,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
        return [...pixel];
      });
      return {draws:test.draws,colors,error:gl.getError(),width,uploads:test.uploads,allocations:test.allocations};
    }
    select(id) {
      const e = Object.assign(new Event('select'), {inputSource:input,frame:{getPose:this.aim(id)}});
      this.dispatchEvent(e);
    }
    async end() {
      if (test.reject) throw new DOMException('End rejected','InvalidStateError');
      if (!test.silent) this.dispatchEvent(new Event('end'));
    }
  }
  window.XRWebGLLayer = class {
    constructor(session,gl) { this.gl = gl; this.framebuffer = null; }
    getViewport(eye) {
      const width = this.gl.drawingBufferWidth/2;
      return {x:width*eye.index,y:0,width,height:this.gl.drawingBufferHeight};
    }
  };
  Object.defineProperty(navigator,'xr',{value:{
    isSessionSupported:async mode=>mode==='immersive-vr',
    async requestSession(mode) {
      test.entered++;
      if (mode!=='immersive-vr'||test.deny) throw new DOMException('Denied','NotAllowedError');
      if (test.delayEntry) await new Promise(resolve=>{ test.allowEntry=resolve; });
      const session = test.session = new Session();
      test.sessions.push(session);
      return session;
    }
  }});
}

async function run() {
  const engine = process.argv[2] || 'chromium';
  assert.ok(['chromium','webkit'].includes(engine));
  const browser = await ({chromium,webkit})[engine].launch({executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH});
  const url = pathToFileURL(path.resolve(__dirname,'../assets/game/index.html')).href;
  const errors = [];
  async function newPage(options) {
    const page = await browser.newPage({reducedMotion:'reduce',...options});
    page.setDefaultTimeout(8000);
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{ if (m.type()==='error') errors.push(m.text()); });
    page.on('request',r=>{ if (!r.url().startsWith('file:')) errors.push('External request'); });
    return page;
  }
  try {
    const page = await newPage({viewport:{width:1120,height:680}});
    const score = async p => Number((await p.textContent('#score')).split('/')[0]);
    await page.addInitScript(()=>Object.defineProperty(navigator,'xr',{value:undefined}));
    await page.goto(url+'?lang=zh');
    await page.waitForFunction(()=>document.querySelectorAll('#lights svg').length===6);
    assert.ok(await page.isHidden('#vr'));
    assert.equal(await page.textContent('#title'),'潮汐灯塔');
    const positions = p => p.evaluate(() => {
      const c = Tide.desktop(innerWidth,innerHeight);
      return Tide.round(false).targets(false,c.narrow).map(t=>{
        const [x,y] = c.screen(t.point);
        const covers = [...document.querySelectorAll('header,footer,#notice')].some(el=>{
          const rect = el.getBoundingClientRect();
          return [...el.querySelectorAll('button,h1,.score')].some(e=>{
            const r = e.getBoundingClientRect();
            return r.width && x>=r.left-10 && x<=r.right+10 && y>=r.top-10 && y<=r.bottom+10;
          }) || (el.tagName==='FOOTER' && y>rect.top);
        });
        return {x,y,covers};
      });
    });
    await page.mouse.click(12,300);
    assert.equal(await score(page),0);
    const pts = await positions(page);
    await page.mouse.click(pts[0].x,pts[0].y);
    await page.mouse.click(pts[0].x,pts[0].y);
    assert.equal(await score(page),1);
    await page.click('#hold');
    assert.ok(await page.isVisible('#menu'));
    await page.keyboard.press('ArrowRight');
    assert.equal(await score(page),1);
    await page.click('#resume');
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('Enter');
    assert.equal(await score(page),2);
    await page.keyboard.press('p');
    await page.click('#restart');
    assert.equal(await score(page),0);
    for (const {x,y} of pts) await page.mouse.click(x,y);
    assert.equal(await score(page),6);
    assert.ok(await page.isVisible('#finish'));
    await page.click('#again');
    assert.equal(await score(page),0);
    for (const [width,height] of [[320,568],[360,740],[480,660],[519,501],[520,520],[640,741],
                                [800,375],[740,1040],[900,600],[960,960],[1320,820]]) {
      await page.setViewportSize({width,height});
      const all = await positions(page);
      assert.ok(all.every(t=>!t.covers),engine+' HUD covered a target at '+width+'x'+height);
    }
    await page.close();

    const touch = await newPage({viewport:{width:390,height:844},hasTouch:true,deviceScaleFactor:2});
    // Simulate a busy browser delaying animation until after the first input.
    await touch.addInitScript(()=>{
      const schedule = window.requestAnimationFrame.bind(window);
      const pending = [];
      window.requestAnimationFrame = fn => pending.push(fn);
      window.releaseFrames = () => {
        window.requestAnimationFrame = schedule;
        pending.forEach(fn=>schedule(fn));
      };
    });
    await touch.goto(url+'?lang=en');
    assert.equal(await touch.textContent('#title'),'Tidekeeper');
    const [first,...rest] = await positions(touch);
    await touch.touchscreen.tap(first.x,first.y);
    assert.equal(await score(touch),1,'A delayed animation frame must not swallow the first tap');
    await touch.evaluate(()=>window.releaseFrames());
    for (const {x,y} of rest) await touch.touchscreen.tap(x,y);
    assert.equal(await score(touch),6);
    await touch.tap('#again');
    assert.equal(await score(touch),0);
    await touch.close();

    const xr = await newPage({viewport:{width:1000,height:440}});
    await xr.addInitScript(runtime);
    await xr.goto(url+'?lang=en');
    await xr.waitForSelector('#vr');
    for (let i=0;i<6;i++) {
      await xr.keyboard.press('ArrowRight');
      await xr.keyboard.press('Enter');
    }
    await xr.waitForSelector('#finish');
    for (const [width,height] of [[320,568],[430,650],[568,320],[640,360],[1000,440]]) {
      await xr.setViewportSize({width,height});
      const won = await xr.locator('#finish').boundingBox();
      const vr = await xr.locator('#vr').boundingBox();
      assert.ok(won.y>=0 && won.x>=0 && won.x+won.width<=width &&
        (won.y+won.height<=vr.y || won.x+won.width<=vr.x),
        'VR entry overlaps the win panel at '+width+'x'+height);
    }
    await xr.click('#again');
    assert.equal(await score(xr),0);
    assert.equal(await xr.evaluate(()=>window.lab.entered),0);
    await xr.evaluate(()=>{lab.deny=true;});
    await xr.click('#vr');
    assert.match(await xr.textContent('#notice'),/could not start/);
    await xr.evaluate(()=>{lab.deny=false;lab.noSpace=true;lab.reject=true;});
    await xr.click('#vr');
    assert.match(await xr.textContent('#notice'),/system menu/);
    await xr.evaluate(()=>{lab.noSpace=lab.reject=false;lab.silent=true;});
    await xr.click('#vr');
    await xr.waitForFunction(()=>lab.session?.frame);
    await xr.evaluate(()=>{lab.session.tick(false);lab.session.select(1);});
    assert.equal(await score(xr),0);
    const tick = await xr.evaluate(()=>lab.session.tick(true,1));
    assert.equal(tick.error,0);
    assert.equal(tick.uploads,1,'Both eyes must share one geometry upload');
    const next = await xr.evaluate(()=>lab.session.tick(true,2));
    assert.equal(next.allocations,tick.allocations,'Reuse the dynamic buffer between frames');
    assert.equal(next.uploads,1);
    for (const x of [0,tick.width]) assert.ok(tick.draws.filter(v=>v[0]===x).length>=4);
    assert.ok(tick.colors.every(([r,g,b])=>r+g+b>220),'Each eye must see a rendered image: '+JSON.stringify(tick.colors));
    await xr.evaluate(()=>{
      lab.session.select('none'); lab.session.select('miss');
      lab.session.visibilityState='hidden';
      lab.session.dispatchEvent(new Event('visibilitychange'));
      lab.session.tick();
      lab.session.select(1);
    });
    assert.equal(await score(xr),0);
    await xr.evaluate(()=>{
      lab.session.visibilityState='visible';
      lab.session.dispatchEvent(new Event('visibilitychange'));
      lab.session.tick();
      lab.session.select(1);lab.session.select(1);
    });
    assert.equal(await score(xr),1);
    await xr.evaluate(()=>{for (const id of [0,2,3,4,5]) lab.session.select(id);lab.session.tick();});
    assert.equal(await score(xr),6);
    await xr.evaluate(()=>lab.session.select('replay'));
    assert.equal(await score(xr),0);
    await xr.evaluate(()=>lab.session.select('exit'));
    await xr.waitForSelector('#vr');
    await xr.evaluate(()=>{ lab.session.select(1); lab.session.dispatchEvent(new Event('end')); });
    assert.equal(await score(xr),0);
    await xr.click('#vr');
    await xr.waitForFunction(()=>lab.session?.frame);
    await xr.evaluate(()=>lab.session.dispatchEvent(new Event('end')));
    assert.ok(await xr.isEnabled('#vr'));
    // A cancelled session can reject its pending reference space after the next request.
    await xr.evaluate(()=>{lab.delaySpace=true;});
    await xr.click('#vr');
    await xr.waitForFunction(()=>!!lab.rejectSpace);
    await xr.evaluate(()=>{
      lab.session.dispatchEvent(new Event('end'));
      lab.delaySpace=false;
      lab.delayEntry=true;
    });
    await xr.click('#vr');
    await xr.waitForFunction(()=>!!lab.allowEntry);
    await xr.evaluate(()=>lab.rejectSpace(new DOMException('Ended','InvalidStateError')));
    await xr.keyboard.press('p');
    assert.ok(await xr.isHidden('#menu'),'A late rejection must not re-enable desktop input during VR entry');
    await xr.evaluate(()=>lab.allowEntry());
    await xr.waitForFunction(()=>lab.session?.frame);
    await xr.evaluate(()=>lab.session.dispatchEvent(new Event('end')));
    assert.ok(await xr.isEnabled('#vr'));
    assert.deepEqual(errors,[]);
    console.log(engine,browser.version(),'desktop, touch, keyboard, synthetic XR game, both eyes, pose loss and recovery passed');
  } finally { await browser.close(); }
}
run().catch(error=>{ console.error(error);process.exitCode=1; });
