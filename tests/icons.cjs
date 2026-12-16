// Export our template shapes offline and inspect the bytes produced by the actual browser.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium,webkit} = require('playwright');

async function run() {
  const engine = process.argv[2] || 'chromium';
  assert.ok(['chromium','webkit'].includes(engine));
  const browser = await ({chromium,webkit})[engine].launch({executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH});
  try {
    const page = await browser.newPage({viewport:{width:380,height:820}});
    page.setDefaultTimeout(6000);
    const errors = [];
    page.on('pageerror',err=>errors.push(err.message));
    page.on('request',r=>{ if (!r.url().startsWith('file:')) errors.push('External request'); });
    await page.goto(pathToFileURL(path.resolve(__dirname,'../assets/icons/index.html')).href);
    for (const width of [320,380,760,1180]) {
      await page.setViewportSize({width,height:820});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
        [...document.querySelectorAll('nav button')].every(b=>b.scrollWidth<=b.clientWidth)));
    }
    for (const [sample,count] of [['stage',3],['windows',2],['hands',3]]) {
      const root = fs.mkdtempSync(path.join(os.tmpdir(),'swan-icon-'));
      const files = ['icon_bg.png','icon_fg2.png','icon_fg3.png'].slice(0,count);
      try {
        await page.click('#'+sample);
        assert.equal(await page.locator('#'+sample).getAttribute('aria-pressed'),'true');
        await page.locator('#two').setChecked(count===2);
        assert.equal(await page.locator('canvas').count(),count);
        const opaque = await page.locator('canvas').first().evaluate(canvas=>{
          const {width,height} = canvas;
          const pixels = canvas.getContext('2d').getImageData(0,0,width,height).data;
          for (let i=3;i<pixels.length;i+=4) if (pixels[i]!==255) return false;
          return true;
        });
        assert.ok(opaque, sample+' must have a fully opaque background before PNG encoding');
        for (const name of files) {
          const waiting = page.waitForEvent('download');
          await page.locator('#save button',{hasText:name}).click();
          const file = await waiting;
          assert.equal(file.suggestedFilename(),name);
          await file.saveAs(path.join(root,name));
          await file.delete();
        }
        const script = path.resolve(__dirname,'../scripts/inspect_icons.py');
        const result = JSON.parse(execFileSync(process.env.PYTHON || (process.platform==='win32'?'python':'python3'),
          ['-B',script,root],{encoding:'utf8',timeout:30000}));
        assert.deepEqual(Object.keys(result.layers),files);
        for (const info of Object.values(result.layers)) assert.equal(info.status,'PASS');
        assert.equal(result.layers[files[0]].nonopaque_in_circle,0);
        assert.ok(result.layers[files[1]].visible_pixels>10000 && result.layers[files[1]].visible_pixels<1024*1024);
      } finally {
        for (const name of files) {
          const file = path.join(root,name);
          if (fs.existsSync(file)) fs.unlinkSync(file);
        }
        fs.rmdirSync(root);
      }
    }
    assert.deepEqual(errors,[]);
    console.log(engine,browser.version(),'two and three 1024 px PNG icon layers passed');
  } finally { await browser.close(); }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
