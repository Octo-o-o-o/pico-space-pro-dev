// Serve only the fixture's built files in Playwright. Never emulate successful spatial depth.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const {chromium, webkit} = require('playwright');

async function run() {
  const [engine, directory] = process.argv.slice(2);
  assert.ok(['chromium','webkit'].includes(engine));
  const browser = await ({chromium,webkit})[engine].launch({executablePath:process.env.PLAYWRIGHT_EXECUTABLE_PATH});
  try {
    const page = await browser.newPage({viewport:{width:320,height:568},locale:'en'});
    const base = 'http://localhost:18765/';
    const assets = new Set(fs.readdirSync(directory));
    const errors = [];
    page.on('pageerror',e=>errors.push(e.message));
    page.setDefaultTimeout(6000);
    await page.route('**/*',route=>{
      const url = new URL(route.request().url());
      const name = url.pathname.slice(1)||'index.html';
      if (url.origin !== new URL(base).origin || !assets.has(name)) {
        errors.push('Unexpected request: '+name);
        return route.abort();
      }
      return route.fulfill({path:path.join(directory,name)});
    });
    // Model sleep and clock adjustments independently of runner speed.
    await page.addInitScript(()=>{
      let ms = 1750000000000, elapsed = 0;
      Date.now = () => ms;
      Object.defineProperty(performance,'now',{value:()=>elapsed});
      window.advance = (delta, tick=0) => {
        ms += delta;
        elapsed += tick;
        document.dispatchEvent(new Event('visibilitychange'));
      };
    });
    const time = async value => page.waitForFunction(v=>document.querySelector('output')?.textContent===v,value);
    const click = name => page.getByRole('button',{name,exact:true}).click();
    await page.goto(base);
    await time('15:00');
    assert.equal(await page.locator('link[rel=manifest]').getAttribute('href'),'./manifest.json');
    await click('5 min');
    await time('05:00');
    await click('Start');
    await page.getByText('Focusing').waitFor();
    assert.ok(await page.getByRole('button',{name:'25 min'}).isDisabled());
    await page.evaluate(()=>window.advance(2300));
    await time('04:58');
    await page.evaluate(()=>window.advance(-62000));
    await page.evaluate(()=>window.advance(1000,1000));
    await time('04:57');
    await click('Pause');
    await time('04:57');
    await page.evaluate(()=>window.advance(92000));
    await time('04:57');
    await click('Resume');
    await page.getByText('Focusing').waitFor();
    await page.evaluate(()=>window.advance(300000));
    await time('00:00');
    await page.getByText('Take a break').waitFor();
    await click('Start again');
    await time('05:00');
    await click('Reset');
    await click('25 min');
    await time('25:00');
    await page.goto(base+'?flat');
    await page.getByText('Standard view').waitFor();
    await time('15:00');
    await click('Start');
    await page.getByText('Focusing').waitFor();
    for (const [width,height] of [[320,568],[760,390],[1100,720]]) {
      await page.setViewportSize({width,height});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Horizontal overflow');
    }
    assert.deepEqual(errors,[]);
    console.log(engine,browser.version(),'WebSpatial bundle, desktop fallback and timer lifecycle passed');
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
