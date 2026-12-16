// Independent browser contexts. Only generated fixtures, no console access or saved credentials.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium, webkit} = require('playwright');

const engine = process.argv[2] || 'chromium';
const browsers = {chromium, webkit, msedge: chromium};
const settings = engine === 'msedge' ? {channel:'msedge'} : {};
if (process.env.PLAYWRIGHT_EXECUTABLE_PATH) settings.executablePath = process.env.PLAYWRIGHT_EXECUTABLE_PATH;
const pageURL = pathToFileURL(path.resolve(__dirname, '../assets/developer.html')).href;
const sampleId = '00012345678901234567890';

async function check(browser) {
  const errors = [];
  const ctx = await browser.newContext({locale:'zh-CN', viewport:{width:1280, height:890}});
  await ctx.route(/^https?:/, route => {
    errors.push('Unexpected network access');
    return route.abort();
  });
  const page = await ctx.newPage();
  page.setDefaultTimeout(6500);
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(pageURL);
  const el = id => page.locator('#' + id);
  const action = id => el(id).click();
  const step = i => el('steps').locator('button').nth(i-1).click();
  const select = (id, val) => el(id).selectOption(val);
  const value = id => el(id).inputValue();
  const fill = (id, val) => el(id).fill(val);
  async function load(data) {
    await el('file').setInputFiles({
      name:'本机 draft.json', mimeType:'application/json', buffer:Buffer.from(JSON.stringify(data))
    });
    await page.waitForFunction(() => document.getElementById('file').value === '');
  }
  async function save() {
    const [download] = await Promise.all([page.waitForEvent('download'), action('save')]);
    assert.equal(download.suggestedFilename(),'pico-developer.private.json');
    const result = JSON.parse(await fs.readFile(await download.path(), 'utf8'));
    await download.delete();
    return result;
  }

  assert.equal(await el('official').getAttribute('href'), 'https://developer-cn.picoxr.com/newconsole/');
  await page.locator('.choices button').nth(2).click();
  assert.match(await el('advice').innerText(), /邀请/);
  await select('region','other');
  assert.equal(await el('official').getAttribute('href'), 'https://developer.picoxr.com/newconsole/');
  await select('region','cn');
  await page.locator('.choices button').nth(1).click();
  await select('entity','enterprise');
  await action('next');
  assert.match(await el('advice').innerText(), /对公/);
  await fill('organization','Example Studio 示例');
  await fill('description','First line\n第二行');
  await select('role','finance');
  assert.match(await el('note').innerText(), /不能编辑/);
  await select('role','app');
  await select('qualification','pending');
  assert.match(await el('advice').innerText(), /无需重提/);
  await select('qualification','approved');
  await action('next');
  await select('appType','spatial');
  await fill('appName','Orbit');
  await fill('package','bad.package');
  await action('save');
  assert.equal(await el('package').getAttribute('aria-invalid'),'true');
  await fill('package','com.test.orbit');
  assert.match(await el('packageHelp').innerText(), /受限/);
  await fill('package','org.example.orbit');
  await fill('appId',sampleId);
  await action('next');
  assert.equal(await el('developer').getAttribute('placeholder'),'Example Studio 示例');
  await fill('email','help@example.invalid');
  await fill('privacy','https://example.invalid/privacy');
  await fill('website','https://name:pw@example.invalid/');
  assert.equal(await el('website').getAttribute('aria-invalid'),'true');
  await fill('website','https://example.invalid/');
  await action('language');
  assert.equal(await value('email'),'help@example.invalid');
  assert.equal(await el('count').innerText(),'7 / 7');
  const data = await save();
  assert.equal(data.appId,sampleId);
  assert.equal(data.schema,'pico-developer/v1');
  assert.equal(data.organization,'Example Studio 示例');
  assert.equal(data.route,'existing');

  await page.reload();
  await step(2);
  assert.equal(await value('organization'),'');
  await load({...data,appSecret:'unexpected-field'});
  await page.waitForSelector('#feedback.bad');
  assert.equal(await value('organization'),'');
  await load(data);
  await page.waitForSelector('#feedback:not(.bad)');
  assert.deepEqual(await save(),data);
  await load({...data,appId:123});
  await page.waitForSelector('#feedback.bad');
  assert.deepEqual(await save(),data);
  await step(3);
  page.once('dialog',d=>d.dismiss());
  await select('appType','web');
  assert.equal(await value('appId'),sampleId);
  page.once('dialog',d=>d.accept());
  await select('appType','web');
  assert.equal(await value('appId'),'');
  assert.equal(await el('package').count(),0);
  assert.match(await el('advice').innerText(),/Web/);
  await step(4);
  await fill('terms','https://example.invalid/terms');
  const web = await save();
  assert.equal(web.package,'');
  assert.equal(web.appType,'web');
  await step(3);
  page.once('dialog',d=>d.accept());
  await action('reuse');
  const reuse=await save();
  for (const key of ['appName','appId','appType','privacy','terms','agreement','package']) assert.equal(reuse[key],'');
  assert.equal(reuse.email,data.email);
  await step(1);
  page.once('dialog',d=>d.accept());
  await select('entity','individual');
  const changed=await save();
  assert.equal(changed.organization,'');
  assert.equal(changed.email,'');
  assert.equal(changed.qualification,'unknown');
  await load({...data, organization:'<b>plain text</b>'});
  await page.waitForSelector('#feedback:not(.bad)');
  await step(2);
  assert.equal(await value('organization'),'<b>plain text</b>');
  assert.equal(await page.locator('b').count(),0);
  await page.setViewportSize({width:360,height:740});
  for(const i of [1,2,3,4]) {
    await step(i);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
  assert.deepEqual(errors,[]);
  await ctx.close();
}

(async()=>{
  const browser=await browsers[engine].launch(settings);
  try {
    await check(browser);
    console.log(engine,browser.version(),'PASS: developer access, local files, identity changes, mobile and no HTTP');
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
