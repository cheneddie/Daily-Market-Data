import { chromium } from 'playwright';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';

const browser = await chromium.launch({headless:true});
try {
  const page = await browser.newPage({ viewport: {width:1440,height:900}, acceptDownloads:true });
  const errors = [], requests = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => { if(m.type()==='error') errors.push(m.text()); });
  page.on('request', r => { if(/^https?:/.test(r.url())) requests.push(r.url()); });
  await page.goto(pathToFileURL(resolve('dashboard/index.html')).href);
  assert.match(await page.locator('#subtitle').innerText(),/08:20/);
  assert.match(await page.locator('#banner').innerText(),/示範資料/);
  await page.locator('#pm').click();
  assert.match(await page.locator('#subtitle').innerText(),/14:40/);
  await page.locator('#symbol').selectOption('2330 股期');
  assert.match(await page.locator('#subtitle').innerText(),/2330/);
  await page.locator('#date').selectOption('2');
  await page.locator('[data-page="actors"]').click();
  await page.locator('#actortable [data-actor="0"]').click();
  assert.equal(await page.locator('#detail').isVisible(),true);
  await page.locator('#close').click();
  await page.locator('[data-page="stocks"]').click();
  await page.locator('#sortstocks').selectOption('contrib');
  assert.equal(await page.locator('#stocktable tbody tr').count(),5);
  await page.locator('[data-page="options"]').click();
  for(const mode of ['oi','delta','volume']) {
    await page.locator('#optmode').selectOption(mode);
    for(const exp of ['0','1','2']) {
      await page.locator('#expiry').selectOption(exp);
      assert.equal(await page.locator('#opttable tbody tr').count(),9);
      assert.equal(await page.locator('#optchart svg').isVisible(),true);
    }
  }
  for(const p of ['auction','research','health','overview']){
    await page.locator('[data-page="'+p+'"]').click();
    assert.equal(await page.locator('#'+p).isVisible(),true);
  }
  for(const [d,label] of [['0','價值區內'],['1','價值區上方'],['2','價值區下方']]){
    await page.locator('#date').selectOption(d);
    assert.match(await page.locator('#metrics').innerText(),new RegExp(label));
  }
  await page.locator('#quality').selectOption('volume');
  assert.equal(await page.locator('#map svg').count(),0);
  assert.match(await page.locator('#map').innerText(),/VOLUME_QUARANTINE/);
  await page.locator('[data-page="auction"]').click();
  assert.equal(await page.locator('#profile svg').count(),0);
  await page.locator('#quality').selectOption('oi');
  await page.locator('[data-page="options"]').click();
  assert.equal(await page.locator('#optchart svg').count(),0);
  assert.equal(await page.locator('#pain').innerText(),'UNKNOWN');
  await page.locator('[data-page="actors"]').click();
  assert.match(await page.locator('#exposuretable').innerText(),/OI 不可用/);
  await page.locator('#quality').selectOption('flow');
  assert.match(await page.locator('#actortable').innerText(),/現貨流量缺失/);
  await page.locator('[data-page="health"]').click();
  assert.match(await page.locator('#clock').innerText(),/逾截止/);
  await page.locator('#quality').selectOption('normal');
  await page.locator('[data-page="overview"]').click();
  const download = page.waitForEvent('download');
  await page.locator('#export').click();
  assert.equal((await download).suggestedFilename(),'dmd-synthetic-snapshot.json');
  await page.screenshot({path:'dashboard-desktop.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:'dashboard-mobile.png',fullPage:true});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  assert.deepEqual(errors,[]);
  assert.deepEqual(requests,[]);
  console.log('Dashboard browser smoke test passed');
} finally { await browser.close(); }
