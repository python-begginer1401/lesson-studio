// Self-signed HTTPS and a fake key on loopback only. No external service.
const {spawn} = require('node:child_process');
const readline = require('node:readline');
const {chromium} = require('../lesson-studio-public/node_modules/playwright');
(async () => {
  const server = spawn('python3', ['browser_fixture.py'], {cwd: __dirname, stdio: ['ignore', 'pipe', 'pipe']});
  const lines = readline.createInterface({input: server.stdout});
  let browser;
  try {
    const port = await new Promise((resolve, reject) => {
      lines.once('line', resolve);
      server.once('exit', code => reject(new Error(`Fixture exited: ${code}`)));
      setTimeout(() => reject(new Error('Fixture startup timed out')), 15000).unref();
    });
    browser = await chromium.launch({headless: true, executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', args: ['--no-sandbox']});
    const context = await browser.newContext({ignoreHTTPSErrors: true});
    const page = await context.newPage();
    await page.goto(`https://localhost:${port}/#access=example_only_random_secret_0123456789ABCDEFG`, {waitUntil:'load'});
    await page.getByText('private content').waitFor({timeout: 10000});
    if (new URL(page.url()).hash) throw new Error('Secret fragment was not removed');
    const cookies = await context.cookies();
    const c = cookies.find(x => x.name === '__Host-lesson_session');
    if (!c || !c.httpOnly || !c.secure || c.sameSite !== 'Strict') throw new Error('Session cookie attributes not correct');
    const fresh = await browser.newContext({ignoreHTTPSErrors: true});
    const denied = await fresh.request.get(`https://localhost:${port}/private`);
    if (denied.status() !== 401) throw new Error('Anonymous protected request not rejected');
    const evil = await context.request.post(`https://localhost:${port}/private`, {headers:{Origin:'https://evil.example'}});
    if (evil.status() !== 403) throw new Error('Cross-origin POST not rejected');
    console.log('HTTPS browser test passed: fragment exchange, private page, secure HttpOnly Strict cookie, anonymous and cross-origin rejection.');
    await fresh.close();
    await context.close();
  } finally {
    if (browser) await browser.close();
    lines.close();
    server.kill('SIGTERM');
  }
})().catch(e => {console.error(e.message);process.exitCode=1;});
