// True local Saudi voice and actual presenter renderer over isolated TLS proxy.
const {spawn} = require('node:child_process');
const readline = require('node:readline');
const fs=require('node:fs');
const {chromium} = require('../lesson-studio-integrated/node_modules/playwright');
(async()=>{
 const server=spawn('../musetalk-mac/.venv/bin/python',['browser_real_fixture.py'],{cwd:__dirname,stdio:['ignore','pipe','pipe']});
 let stderr='';server.stderr.on('data',x=>stderr+=x.toString());
 const lines=readline.createInterface({input:server.stdout});let browser;
 try {
  const port=await new Promise((resolve,reject)=>{lines.once('line',resolve);server.once('exit',code=>reject(new Error(`Fixture exited ${code}: ${stderr.slice(-1200)}`)));setTimeout(()=>reject(new Error('Fixture startup timed out')),45000).unref();});
  const origin=`https://localhost:${port}`;
  browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--no-sandbox']});
  const context=await browser.newContext({ignoreHTTPSErrors:true,viewport:{width:1280,height:900}});
  const page=await context.newPage();
  page.on('pageerror',e=>console.log('pageerror:',e.message));
  const forbidden=await context.request.get(`${origin}/api/health`);
  if(forbidden.status()!==401)throw new Error(`Anonymous health returned ${forbidden.status()}`);
  await page.goto(`${origin}/#access=example_only_random_secret_0123456789ABCDEFG`,{waitUntil:'domcontentloaded'});
  await page.locator('#setup').waitFor({timeout:10000});
  await page.locator('#setup').evaluate(e=>e.open=true);
  await page.locator('#permission').check();
  await page.locator('#text').fill('أهلاً');
  await page.locator('#voice').selectOption('namaa');
  if(!await page.locator('#captions').isChecked())throw new Error('Captions not selected');
  await page.locator('#test').click();
  let last='';
  for(let i=0;i<300;i++){
   await page.waitForTimeout(1000);
   const [status,error,done]=await Promise.all([page.locator('#status').innerText(),page.locator('#error').isVisible(),page.locator('#results').isVisible()]);
   if(status!==last){console.log('status',status);last=status;}
   if(error)throw new Error('Site error: '+await page.locator('#error').innerText());
   if(done){
    const bytes=await page.evaluate(async()=>Array.from(new Uint8Array(await (await fetch(document.querySelector('#video').src)).arrayBuffer())));
    if(bytes.length<1000)throw new Error('Output missing or too small');
    fs.writeFileSync(__dirname+'/real-protected-video.mp4',Buffer.from(bytes));
    const srt=await page.locator('#srt').getAttribute('href');
    console.log('real protected browser success; video bytes',bytes.length,'SRT link',Boolean(srt),'URL fragment removed',!new URL(page.url()).hash);
    return;
   }
  }
  throw new Error('Render timed out');
 } finally {if(browser)await browser.close();lines.close();server.kill('SIGTERM');}
})().catch(e=>{console.error(e.stack||e);process.exitCode=1;});
