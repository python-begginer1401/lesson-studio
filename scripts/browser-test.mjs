import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';

const browser = await chromium.launch({ headless: true, args: ['--no-sandbox'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const errors = [];
const cloudRequests = [];
page.on('pageerror', error => errors.push(error.message));
page.on('request', request => {
  if (/\.hf\.space\//i.test(request.url())) cloudRequests.push(request.url());
});
try {
  await page.goto('http://127.0.0.1:5173/', { waitUntil: 'networkidle' });
  await mkdir('browser-test-output', { recursive: true });
  await page.screenshot({ path: 'browser-test-output/desktop-ar.png', fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: 'browser-test-output/mobile-ar.png', fullPage: true });
  await page.setViewportSize({ width: 1280, height: 900 });
  assert.equal(await page.locator('.avatar-tile').count(), 6, 'all six presenters must be available');
  assert.equal(await page.locator('#voice').inputValue(), 'namaa', 'Saudi voice should be selected by default');
  await page.locator('#text').fill('يا أهلاً وسهلاً بكم في درس اليوم.');
  await page.locator('#listen').click();
  await page.waitForFunction(() => !document.querySelector('#audioPreview').hidden || !document.querySelector('#error').hidden, { timeout: 180000 });
  const error = await page.locator('#error').innerText();
  assert.equal(await page.locator('#error').isHidden(), true, `voice preview failed: ${error}`);
  const duration = await page.locator('#audioPreview').evaluate(async audio => {
    if (audio.readyState < 1) await new Promise((resolve, reject) => { audio.addEventListener('loadedmetadata', resolve, { once: true }); audio.addEventListener('error', reject, { once: true }); });
    return audio.duration;
  });
  assert.ok(Number.isFinite(duration) && duration > 0.25, 'preview must contain actual audio');
  assert.equal(cloudRequests.length, 0, 'voice preview must not call external inference services');
  assert.deepEqual(errors, [], 'page must not throw');
  console.log(`Saudi voice preview generated ${duration.toFixed(2)} seconds of audio in Chromium.`);
} finally {
  await browser.close();
}
