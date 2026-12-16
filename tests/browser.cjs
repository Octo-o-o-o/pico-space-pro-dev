// Optional desktop checks. XR sessions are synthetic. WebGL is real.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium, webkit } = require('playwright');

function fakeXR() {
  if (!['#test', '#ar'].includes(location.hash)) return;
  // Keep the canvas and inspect pixels synchronously, before its frame is discarded.
  const test = window.testXR = { requests: [], contexts: new Set() };
  window.XRWebGLLayer = class {
    constructor(session, gl) {
      this.framebuffer = null;
      test.contexts.add(gl);
      test.gl = gl;
    }
    getViewport(eye) { return { x: eye.i * 150, y: 0, width: 150, height: 150 }; }
  };
  const compatible = WebGLRenderingContext.prototype;
  compatible.makeXRCompatible = async () => {};
  const identity = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
  const views = [0,1].map(i => {
    const matrix = new Float32Array(identity);
    const projectionMatrix = new Float32Array(identity);
    projectionMatrix[10] = 0.5;
    matrix[12] = i ? 0.35 : -0.35;
    return {i, projectionMatrix, transform: {inverse: {matrix}}};
  });
  class Session extends EventTarget {
    updateRenderState() {}
    async requestReferenceSpace(kind) {
      if (kind !== 'local' || test.spaceError) throw new DOMException('Space', 'NotSupportedError');
      return {};
    }
    requestAnimationFrame(fn) { this.next = fn; }
    tick(pose) {
      const cb = this.next;
      this.next = null;
      cb(0, {getViewerPose: () => pose ? {views} : null});
      const gl = test.gl;
      const pixels = [49, 251].map(x => {
        const pixel = new Uint8Array(4);
        gl.readPixels(x, 75, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
        return Array.from(pixel);
      });
      if (gl.getError()) throw Error('WebGL error');
      return pixels;
    }
    async end() {
      if (test.rejectEnd) throw new DOMException('Cannot end', 'InvalidStateError');
      if (!test.silentEnd) this.dispatchEvent(new Event('end'));
    }
  }
  Object.defineProperty(navigator, 'xr', {value: {
    async isSessionSupported(mode) {
      if (mode === 'immersive-ar') {
        if (location.hash === '#ar') return true;
        throw new DOMException('Blocked', 'SecurityError');
      }
      return mode === 'immersive-vr';
    },
    async requestSession(mode) {
      test.requests.push(mode);
      if (location.hash === '#test' && test.requests.length === 1) throw new DOMException('Denied', 'NotAllowedError');
      test.session = new Session();
      return test.session;
    }
  }});
}

async function run() {
  const engine = process.argv[2] || 'chromium';
  assert.ok(['chromium', 'webkit'].includes(engine));
  const type = engine === 'webkit' ? webkit : chromium;
  const browser = await type.launch({ executablePath: process.env.PLAYWRIGHT_EXECUTABLE_PATH });
  try {
    const page = await browser.newPage({viewport: {width: 320, height: 680}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.setDefaultTimeout(5000);
    const url = 'http://localhost:18765/';
    const assets = path.join(__dirname, '../assets/webxr');
    await page.route('**/*', route => {
      const address = route.request().url();
      if (address === url || address === url + 'app.js') {
        return route.fulfill({path: path.join(assets, address === url ? 'index.html' : 'app.js')});
      }
      return route.abort();
    });
    await page.addInitScript(() => {
      if (!location.hash) Object.defineProperty(navigator, 'xr', {value: undefined});
    });
    await page.goto(url);
    assert.match(await page.innerText('#state'), /unavailable/);
    assert.equal(await page.locator('button:enabled').count(), 0);
    assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    await page.addInitScript(fakeXR);
    await page.goto('about:blank');
    await page.goto(url + '#test');
    assert.match(await page.innerText('#support'), /AR probe failed/);
    assert.ok(await page.isDisabled('#ar'));
    assert.deepEqual(await page.evaluate(() => testXR.requests), []);
    await page.click('#vr');
    assert.match(await page.innerText('#state'), /NotAllowedError/);
    await page.evaluate(() => { testXR.spaceError = true; });
    await page.click('#vr');
    assert.match(await page.innerText('#state'), /Local reference space failed/);
    await page.evaluate(() => { testXR.spaceError = false; });
    await page.click('#vr');
    await page.waitForFunction(() => window.testXR.session?.next);
    await page.evaluate(() => testXR.session.tick(false));
    assert.equal(await page.innerText('#frames'), '0');
    const first = await page.evaluate(() => testXR.session.tick(true));
    assert.ok(first.every(([r,g]) => g > 220 && r < 80));
    assert.equal(await page.innerText('#views'), '2');
    const second = await page.evaluate(() => {
      testXR.session.dispatchEvent(new Event('select'));
      return testXR.session.tick(true);
    });
    assert.ok(second.every(([r,g]) => r > 220 && g < 190));
    await page.click('#end');
    assert.equal(await page.innerText('#frames'), '2');
    assert.equal(await page.innerText('#selects'), '1');
    await page.click('#vr');
    await page.waitForFunction(() => window.testXR.session?.next);
    assert.equal(await page.innerText('#selects'), '0');
    await page.evaluate(() => testXR.session.end());
    assert.ok(await page.isEnabled('#vr'));
    await page.evaluate(() => { testXR.spaceError = true; testXR.rejectEnd = true; });
    await page.click('#vr');
    assert.match(await page.innerText('#state'), /Local reference space failed.*Use system exit/);
    assert.ok(await page.isEnabled('#vr'));
    await page.evaluate(() => {
      testXR.spaceError = testXR.rejectEnd = false;
      testXR.silentEnd = true;
    });
    for (let i = 0; i < 4; i++) {
      await page.click('#vr');
      await page.waitForFunction(() => window.testXR.session?.next);
      await page.evaluate(() => {
        testXR.previous?.dispatchEvent(new Event('end'));
        testXR.previous?.dispatchEvent(new Event('select'));
        testXR.session.tick(true);
        testXR.previous = testXR.session;
      });
      assert.equal(await page.innerText('#selects'), '0');
      assert.equal(await page.innerText('#frames'), '1');
      await page.click('#end');
      assert.ok(await page.isEnabled('#vr'));
    }
    assert.equal(await page.evaluate(() => testXR.contexts.size), 1);
    await page.goto('about:blank');
    await page.goto(url + '#ar');
    await page.click('#ar');
    await page.waitForFunction(() => window.testXR.session?.next);
    const clear = await page.evaluate(() => testXR.session.tick(false));
    assert.ok(clear.every(pixel => pixel[3] === 0));
    assert.ok((await page.evaluate(() => testXR.session.tick(true))).every(pixel => pixel[3] === 255));
    assert.deepEqual(await page.evaluate(() => testXR.requests), ['immersive-ar']);
    await page.click('#end');
    assert.ok(await page.isEnabled('#ar'));
    assert.deepEqual(errors, []);
    console.log(engine, browser.version(), 'desktop fallback, synthetic VR/AR, two WebGL viewports and session recovery passed');
  } finally { await browser.close(); }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
