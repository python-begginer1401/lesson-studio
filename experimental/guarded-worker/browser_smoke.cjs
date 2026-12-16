// Guarded worker + mock renderer over local self-signed HTTPS reverse proxy.
// No live video rendering, external service, account, or public exposure.
const {spawn} = require('node:child_process');
const readline = require('node:readline');
const {chromium} = require('../lesson-studio-public/node_modules/playwright');
(async () => {
  const server = spawn('../musetalk-mac/.venv/bin/python', ['browser_fixture.py'], {cwd: __dirname, stdio: ['ignore', 'pipe', 'pipe']});
  const lines = readline.createInterface({input:server.stdout});
  let browser;
  try {
    const port=await new Promise((resolve,reject)=>{lines.once('line',resolve);server.once('exit',code=>reject(new Error(`Fixture exited: ${code}`)));setTimeout(()=>reject(new Error('Fixture timeout')),15000).unref();});
    browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--no-sandbox']});
    const origin=`https://localhost:${port}`;
    const context=await browser.newContext({ignoreHTTPSErrors:true});
    const page=await context.newPage();
    const unauth=await context.request.get(`${origin}/api/health`);
    if (unauth.status()!==401) throw new Error(`Anonymous health: ${unauth.status()}`);
    const anonymousHead=await context.request.head(`${origin}/index.html`);
    if (anonymousHead.status()!==401) throw new Error(`Anonymous HEAD: ${anonymousHead.status()}`);
    await page.goto(`${origin}/#access=example_only_random_secret_0123456789ABCDEFG`);
    await page.getByText('private studio').waitFor({timeout:10000});
    if (new URL(page.url()).hash) throw new Error('Secret remained in address');
    const session=(await context.cookies()).find(x=>x.name==='__Host-lesson_session');
    if (!session || !session.httpOnly || !session.secure || session.sameSite!=='Strict') throw new Error('Incorrect session cookie');
    const health=await context.request.get(`${origin}/api/health`);
    if (health.status()!==200 || !(await health.json()).ready) throw new Error('Authenticated health failed');
    const payload={image_base64:'YQ==', audio_base64:'Yg==', caption:'اختبار'};
    const render=await page.evaluate(async p=>{let r=await fetch('/api/render',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)});return {status:r.status,body:await r.text()};},payload);
    if (render.status!==200 || render.body!=='MOCK RENDER ONLY') throw new Error(`Mock render ${render.status}`);
    const forbidden=await context.request.post(`${origin}/api/render`,{headers:{Origin:'https://evil.example'},data:payload});
    if (forbidden.status()!==403) throw new Error(`Wrong origin: ${forbidden.status()}`);
    const logout=await page.evaluate(async()=>{let r=await fetch('/_access/logout',{method:'POST'});return r.status;});
    if (logout!==204) throw new Error(`Logout ${logout}`);
    const revoked=await context.request.get(`${origin}/api/health`);
    if (revoked.status()!==401) throw new Error(`Revoked session status ${revoked.status()}`);
    console.log('Guarded worker browser test passed via loopback HTTPS proxy, with MOCK renderer only.');
    await context.close();
  } finally {
    if (browser) await browser.close();
    lines.close();server.kill('SIGTERM');
  }
})().catch(e=>{console.error(e.message);process.exitCode=1;});
