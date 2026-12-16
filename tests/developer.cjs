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
  // Keep actual file downloads for the round trips. Avoid triggering download limits in loops.
  const snapshot = () => page.evaluate(()=>({...draft}));
  async function load(data, discard=false) {
    if (discard) page.once('dialog',d=>d.accept());
    await el('file').setInputFiles({
      name:'本机 draft.json', mimeType:'application/json',
      buffer:Buffer.isBuffer(data) ? data : Buffer.from(JSON.stringify(data))
    });
    await page.waitForFunction(() => document.getElementById('file').value === '');
    if (discard) assert.equal(await el('feedback').evaluate(e=>e.classList.contains('bad')),false);
  }
  async function save() {
    const [download] = await Promise.all([page.waitForEvent('download'), action('save')]);
    assert.equal(download.suggestedFilename(),'pico-developer.private.json');
    const result = JSON.parse(await fs.readFile(await download.path(), 'utf8'));
    await download.delete();
    return result;
  }

  assert.equal(await el('official').getAttribute('href'), 'https://developer-cn.picoxr.com/newconsole/');
  await step(2);
  assert.match(await el('advice').innerText(), /返回旧版/);
  await step(1);
  await page.locator('.choices button').nth(2).click();
  assert.match(await el('advice').innerText(), /邀请/);
  await select('region','other');
  assert.equal(await el('official').getAttribute('href'), 'https://developer.picoxr.com/newconsole/');
  await step(2);
  assert.doesNotMatch(await el('advice').innerText(), /返回旧版/);
  await step(1);
  await select('region','cn');
  await page.locator('.choices button').nth(1).click();
  await select('entity','enterprise');
  await action('next');
  assert.match(await el('advice').innerText(), /原组织/);
  assert.match(await el('advice').innerText(), /对公/);
  await fill('organization','Example Studio 示例');
  await fill('description','First line\n第二行');
  await select('role','finance');
  assert.match(await el('note').innerText(), /不能编辑/);
  await select('role','app');
  await select('qualification','pending');
  assert.match(await el('advice').innerText(), /无需重提/);
  assert.match(await el('advice').innerText(), /主体资质/);
  await select('qualification','returned');
  assert.match(await el('advice').innerText(), /原组织/);
  await select('qualification','approved');
  assert.match(await el('advice').innerText(), /已认证.*我的应用/);
  await fill('developerId','0001234');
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
  assert.equal(await el('count').innerText(),'6 / 7');
  await fill('website','https://example.invalid/');
  await fill('agreement','https://example.invalid/policy?invalid=yes');
  assert.equal(await el('count').innerText(),'6 / 7');
  await fill('agreement','');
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
  // A duplicate (including a Unicode-escaped key) must not replace an ID on import.
  const raw=JSON.stringify(data);
  for (const invalid of [
    Buffer.from('{"appId":"123",'+raw.slice(1)),
    Buffer.from('{"app\\u0049d":"123",'+raw.slice(1)),
    Buffer.from([0xff]), Buffer.alloc(32769,32),
    Buffer.from(JSON.stringify({...data,package:'org.class.app'})),
    Buffer.from(JSON.stringify({...data,terms:'https://example.invalid/terms'}))
  ]) {
    await load(invalid);
    assert.equal(await el('feedback').evaluate(e=>e.classList.contains('bad')),true);
    assert.deepEqual(await snapshot(),data);
  }
  const windows={...data,description:'Text "appId": \\\\ \r\n第二行'};
  await load(Buffer.from('\uFEFF'+JSON.stringify(windows,null,2).replaceAll('\n','\r\n')));
  assert.deepEqual(await save(),{...windows,description:windows.description.replace('\r\n','\n')});
  // Finish an older read after a newer file or a reset has already been chosen.
  async function slowImport() {
    await page.evaluate(() => {
      const read=File.prototype.arrayBuffer;
      File.prototype.arrayBuffer=function() {
        File.prototype.arrayBuffer=read;
        return new Promise(resolve=>{window.finishRead=()=>resolve(read.call(this));});
      };
      const input=document.getElementById('file');
      const change=input.onchange;
      input.onchange=function(event) {
        input.onchange=change;
        window.pendingImport=change.call(input,event);
      };
    });
    await el('file').setInputFiles({name:'earlier.json',mimeType:'application/json',
      buffer:Buffer.from(JSON.stringify({...data,organization:'Earlier draft'}))});
    await page.waitForFunction(()=>!!window.finishRead);
  }
  const finishImport = () => page.evaluate(async()=>{
    window.finishRead();
    delete window.finishRead;
    await window.pendingImport;
  });
  await slowImport();
  await load(data);
  await finishImport();
  assert.deepEqual(await snapshot(),data,'A late read must not replace the newer draft');
  await slowImport();
  await action('reset');
  await finishImport();
  assert.equal((await snapshot()).organization,'','A late read must not undo Reset');
  await load(data);
  await step(2);
  for (const key of ['organization','developerId']) {
    page.once('dialog',d=>d.dismiss());
    await fill(key,'changed');
    assert.equal(await value(key),data[key]);
  }
  page.once('dialog',d=>d.accept());
  await fill('organization','Same Studio');
  const renamed={...data,organization:'Same Studio'};
  assert.deepEqual(await snapshot(),renamed);
  page.once('dialog',d=>d.dismiss());
  await action('switchOrg');
  assert.deepEqual(await snapshot(),renamed);
  page.once('dialog',d=>d.accept());
  await action('switchOrg');
  const switched=await save();
  assert.equal(switched.region,'cn');
  assert.equal(switched.entity,'enterprise');
  assert.equal(switched.qualification,'unknown');
  assert.equal(switched.role,'unknown');
  for (const k of ['organization','description','developerId','appName','appType','package','appId',
                   'developer','publisher','email','website','privacy','agreement','terms']) assert.equal(switched[k],'');
  for (const pkg of ['com.test.orbit','com.unitysample.demo','org.example.Orbit','org.example.windowpair',
                     'org.example.windowpair.model','org.example.windowpair.os62','org.example.windowpair.model.os62',
                     'org.example.lightgrove','org.example.lightgrove.os62','org.example.handsignal']) {
    await load({...data,package:pkg});
    await step(3);
    assert.equal(await el('count').innerText(),'6 / 7');
    assert.match(await el('packageHelp').innerText(),/受限|示例/);
    assert.equal((await snapshot()).package,pkg);
  }
  // A legacy package can identify an existing app even if it needs review for a new listing.
  for (const [role,pkg] of [['app','org.example.Orbit'],['finance','com.test.orbit'],['data','org.example.lightgrove']]) {
    const legacy={...data,role,package:pkg,appId:'',privacy:''};
    await load(legacy);
    await step(3);
    page.once('dialog',d=>d.dismiss());
    await fill('package','org.example.second');
    assert.deepEqual(await snapshot(),legacy,'Cancelling must keep the original app and role');
    page.once('dialog',d=>d.accept());
    await fill('package','org.example.second');
    assert.equal((await snapshot()).role,'unknown','A different app needs a fresh role check');
    await save();
  }
  await load(data);
  await step(3);
  page.once('dialog',d=>d.accept());
  await fill('appId','not valid');
  assert.equal(await el('appId').getAttribute('aria-invalid'),'true');
  page.once('dialog',d=>d.accept());
  await fill('package','org.example.second');
  assert.equal(await el('appId').getAttribute('aria-invalid'),'false');
  assert.equal(await el('appIdError').textContent(),'');
  for (const [key,next] of [['package','org.example.another'],['appName','New App'],['appId','6789']]) {
    await load(data,true);
    await step(3);
    page.once('dialog',d=>d.dismiss());
    await fill(key,next);
    assert.deepEqual(await snapshot(),data);
    page.once('dialog',d=>d.accept());
    await fill(key,next);
    if (key==='appId') {
      assert.deepEqual(await snapshot(),{...data,appId:next});
    } else {
      assert.equal(await value('appId'),'');
      assert.deepEqual(await snapshot(),{...data,[key]:next,appId:'',role:'unknown',privacy:''});
      await fill('appId','000123');
      assert.equal((await snapshot()).appId,'000123');
    }
  }
  for (const role of ['owner','admin','app','finance','data']) {
    await load({...data,role,agreement:'https://example.invalid/agreement'},true);
    await step(3);
    page.once('dialog',d=>d.accept());
    await action('reuse');
    const copy=await snapshot();
    assert.equal(copy.role,['owner','admin'].includes(role)?role:'unknown');
    assert.equal(copy.qualification,'approved');
    assert.equal(copy.developerId,data.developerId);
    assert.equal(copy.agreement,'');
  }
  await load(data,true);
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
  assert.equal(web.role,'unknown');
  assert.equal(web.privacy,'');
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
