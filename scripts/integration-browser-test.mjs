// Tests browser wiring with a deliberately synthetic backend response, not presenter quality.
import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
const browser = await chromium.launch({headless:true, channel:'chrome', args:['--no-sandbox']});
const page = await browser.newPage({viewport:{width:1280,height:900}});
const errors=[]; let requests=0;
page.on('pageerror', error=>errors.push(error.message));
await page.route('**/api/models/saudi/*', async route=>{const name=new URL(route.request().url()).pathname.split('/').pop();assert.ok(['model.onnx','voices.bin'].includes(name));await route.fulfill({status:200,contentType:'application/octet-stream',body:await readFile('/tmp/lesson-saudi-'+name)});});
await page.route('**/api/render', async route=>{
  const data=route.request().postDataJSON();
  assert.ok(data.image_base64?.length>100 && data.audio_base64?.length>100, 'renderer must receive image and narration');
  assert.ok(data.caption?.includes('أهلاً'), 'renderer must receive the caption');
  requests++;
  await route.fulfill({status:200,contentType:'video/mp4',body:await readFile('/tmp/lesson-synthetic-fixture.mp4')});
});
try {
  await page.goto('http://127.0.0.1:5173/', {waitUntil:'networkidle'});
  assert.equal(await page.locator('.avatar-tile').count(),6);
  assert.equal(await page.locator('#voice').inputValue(),'namaa');
  await page.locator('#text').fill('أهلاً. أهلاً.');
  await page.locator('#setup summary').click();
  await page.locator('#permission').check();
  await page.locator('#go').click();
  await page.waitForFunction(()=>!document.querySelector('#results').hidden || !document.querySelector('#error').hidden,{timeout:240000});
  const error=await page.locator('#error').innerText();
  assert.equal(await page.locator('#error').isHidden(),true,`render flow failed: ${error}`);
  assert.equal(requests,2,'frontend should request both rendered scenes');
  assert.ok((await page.locator('#download').getAttribute('href')).startsWith('blob:'),'must offer an MP4 download');
  assert.ok((await page.locator('#srt').getAttribute('href')).startsWith('blob:'),'must offer an SRT download');
  const subtitles=await page.locator('#srt').evaluate(async a=>await (await fetch(a.href)).text());
  assert.equal((subtitles.match(/أهلاً/g)||[]).length,2,'SRT should contain both scene captions');
  assert.deepEqual(errors,[]);
  console.log('PASS: browser narration, mock scene response, caption request, MP4 and SRT assembly.');
} finally {await browser.close();}
