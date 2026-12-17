import { chromium } from 'playwright';
import { spawn,execFileSync } from 'node:child_process';
import { mkdtempSync,rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import assert from 'node:assert/strict';
const dir=mkdtempSync(join(tmpdir(),'dmd-synthetic-e2e-'));
const base='http://127.0.0.1:18765';
let process, browser;
try{
 execFileSync('python',['-m','tests.slice00_fixture',dir],{stdio:'inherit'});
 process=spawn('python',['-m','dmd_local.app','start','--data',dir,'--port','18765'],{stdio:'inherit'});
 for(let i=0;i<80;i++){try{if((await fetch(base+'/api/status')).ok)break}catch{} await new Promise(r=>setTimeout(r,250))}
 const status=await (await fetch(base+'/api/status')).json();
 assert.equal(status.schedule_status,'DISABLED_CALENDAR_AND_SOURCE_NOT_ADMITTED');
 assert.equal(status.reports.length,2);
 assert.equal(status.coverage.fut_daily.scopes,2);
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 const errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('request',r=>{if(!r.url().startsWith(base))external.push(r.url())});
 await page.goto(base);
 await page.waitForFunction(()=>document.querySelector('#files').textContent==='2');
 assert.equal(await page.locator('#report option').count(),2);
 assert.match(await page.locator('#reportmeta').innerText(),/PM.*14:25/);
 assert.equal(await page.locator('#frozenqa tbody td').first().innerText(),'2');
 await page.locator('#report').selectOption({label:'AM 2026-12-17T08:20'});
 assert.match(await page.locator('#reportmeta').innerText(),/AM.*08:10/);
 assert.equal(await page.locator('#frozenqa tbody td').first().innerText(),'1');
 assert.equal(await page.locator('#qa tbody td').first().innerText(),'2');
 assert.equal(await page.locator('#scenarios tbody tr').count(),6);
 assert.equal(await page.locator('#scenarios tbody td:nth-child(2)').allTextContents().then(x=>x.every(v=>v==='UNKNOWN')),true);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 await page.screenshot({path:'dashboard-local-synthetic.png',fullPage:true});
 console.log('Local browser E2E PASS (synthetic archive, fixed cutoff, frozen report switching, latest data isolation, null forecasts, no external browser requests)');
}finally{if(browser)await browser.close();if(process){process.kill();await new Promise(r=>process.once('exit',r));}rmSync(dir,{recursive:true,force:true})}
