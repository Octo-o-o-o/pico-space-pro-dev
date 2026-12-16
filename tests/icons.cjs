// Export our template shapes offline and inspect the bytes produced by the actual browser.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {inflateSync} = require('node:zlib');
const {chromium,webkit} = require('playwright');

function verifyBackground(file,sample) {
  const colors = {stage:['0a3134','21605c'],windows:['15253d','284a64'],hands:['133749','235671']};
  const png = fs.readFileSync(file);
  assert.equal(png[25],2,'RGB background without an alpha channel');
  assert.equal(png.toString('ascii',37,41),'IDAT');
  const size = png.readUInt32BE(33);
  assert.equal(png.toString('ascii',49+size,53+size),'IEND','no transparency chunk');
  const stride = 1024*3+1;
  const pixels = inflateSync(png.subarray(41,41+size),{maxOutputLength:1024*stride});
  assert.equal(pixels.length,1024*stride);
  for (let y=0;y<1024;y++) assert.equal(pixels[y*stride],0);
  const at = (x,y)=>pixels.toString('hex',y*stride+x*3+1,y*stride+x*3+4);
  assert.deepEqual([at(0,1023),at(1023,0)],colors[sample]);
}

async function run() {
  const engine = process.argv[2] || 'chromium';
  assert.ok(['chromium','webkit'].includes(engine));
  const browser = await ({chromium,webkit})[engine].launch({executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH});
  try {
    const page = await browser.newPage({viewport:{width:380,height:820}});
    page.setDefaultTimeout(6000);
    const errors = [];
    page.on('pageerror',err=>errors.push(err.message));
    page.on('request',r=>{ if (!/^(file|blob):/.test(r.url())) errors.push('External request'); });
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
        // Several choices can be made while the previous background compresses.
        await page.evaluate(sample=>{
          for (const id of ['windows','hands',sample]) document.getElementById(id).click();
        },sample);
        assert.equal(await page.locator('#'+sample).getAttribute('aria-pressed'),'true');
        await page.locator('#two').setChecked(count===2);
        assert.equal(await page.locator('#icon canvas').count(),count-1);
        const preview = await page.waitForSelector('#icon img[src]');
        assert.deepEqual(await preview.evaluate(async img=>{
          await img.decode();
          return [img.naturalWidth,img.naturalHeight];
        }),[1024,1024]);
        for (const name of files) {
          const waiting = page.waitForEvent('download');
          await page.locator('#save button',{hasText:name}).click();
          const file = await waiting;
          assert.equal(file.suggestedFilename(),name);
          await file.saveAs(path.join(root,name));
          await file.delete();
        }
        verifyBackground(path.join(root,files[0]),sample);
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
    await page.addInitScript(()=>Object.defineProperty(window,'CompressionStream',{value:undefined}));
    await page.reload();
    await page.locator('#status',{hasText:'CompressionStream'}).waitFor();
    assert.ok(await page.locator('#save button').first().isDisabled());
    assert.equal(await page.locator('#icon img[src]').count(),0);
    assert.deepEqual(errors,[]);
    console.log(engine,browser.version(),'two and three 1024 px PNG icon layers passed');
  } finally { await browser.close(); }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
