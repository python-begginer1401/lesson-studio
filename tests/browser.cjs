// Disposable CI instance only. No personal cookies, lessons or real account.
const { chromium }=require('playwright');
const assert=require('node:assert/strict'), fs=require('node:fs');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const sizes=[[375,812],[390,844],[430,932],[768,1024],[820,1180],[1024,1366],[1366,768],[1440,900],[1920,1080]];
const origin='https://localhost';
const motion=process.env.TEST_MOTION==='1';
const dir='evidence';
fs.mkdirSync(dir,{recursive:true});
(async()=>{
 const browser=await chromium.launch({args:['--no-sandbox']});
 const errors=[], overflow=[];
 const ctx=await browser.newContext({baseURL:origin,ignoreHTTPSErrors:true,locale:'ar-SA'});
 try {
  const p=await ctx.newPage();
  p.on('pageerror',e=>{console.error(e.message);errors.push(e.message)});
  const external=new Set();
  p.on('request',req=>{if(!req.url().startsWith(origin+'/')&&!req.url().startsWith('blob:'))external.add(new URL(req.url()).origin)});
  await p.goto('/');
  assert.equal((await ctx.request.get('/api/jobs')).status(),401);
  await p.fill('#password',fs.readFileSync(process.env.STUDIO_PASSWORD_PATH,'utf8').trim());
  await p.click('#login');
  await p.waitForSelector('#script',{timeout:12000});
  await p.fill('#title','آداب الحوار');
  const script=motion?'السَّلَامُ عَلَيْكُمْ.':'السلام عليكم ورحمة الله وبركاته، أهلاً بكم في درس اليوم. سنتحدث عن آداب الحوار، وأهمية الاستماع إلى الآخرين واحترام آرائهم.';
  await p.setInputFiles('#file',{name:'script.txt',mimeType:'text/plain',buffer:Buffer.from(script)});
  await p.waitForFunction(t=>document.querySelector('#script').value===t,script,{timeout:8000});
  assert.equal(await p.locator('#avatarGrid button[data-avatar]').count(),6);
  await p.click('#avatarGrid button[data-avatar=fatima]');
  await p.click('#avatarGrid button[data-avatar=zainab]');
  if(motion) {
   assert.equal(await p.locator('#mode-avatar').getAttribute('aria-pressed'),'true');
  } else {
   assert.equal(await p.locator('#slideText').isVisible(),true);
   assert.match(await p.locator('#slideText').innerText(),/السلام/);
  }
  for(const lang of ['ar','en']){
   if(lang==='en')await p.click('#language');
   assert.equal(await p.locator('html').getAttribute('lang'),lang);
   for(const [width,height] of sizes){
    await p.setViewportSize({width,height});
    await p.evaluate(async()=>{window.scrollTo(0,0);await document.fonts.ready; await Promise.all([...document.images].filter(i=>i.offsetWidth).map(i=>i.decode()));});
    await wait(200);
    const audit=await p.evaluate(()=>{
      const bad=[];
      if(document.documentElement.scrollWidth>innerWidth+1)bad.push('page');
      const rects=[];
      for(const b of document.querySelectorAll('button,input,select,textarea')){
       if(b.offsetWidth<5)continue;
       const r=b.getBoundingClientRect(),k=b.id||b.dataset.avatar||b.textContent.slice(0,12);
       if(r.left< -1||r.right>innerWidth+1)bad.push('boundary:'+k);
       if(b.tagName==='BUTTON' && (b.scrollWidth>b.clientWidth+2||b.scrollHeight>b.clientHeight+2))bad.push('text:'+k+' size '+b.clientWidth+'x'+b.clientHeight+' scroll '+b.scrollWidth+'x'+b.scrollHeight);
       for(const [m,a] of rects)if(Math.min(a.bottom,r.bottom)-Math.max(a.top,r.top)>3&&Math.min(a.right,r.right)-Math.max(a.left,r.left)>3)bad.push('overlap:'+m+'/'+k);
       rects.push([k,r]);
      }
      return bad;
    });
    console.log('Layout',lang,width,height,JSON.stringify(audit));
    if(audit.length)overflow.push({lang,width,audit});
    await p.screenshot({path:dir+'/'+lang+'-'+width+'.jpg',quality:86,fullPage:true});
   }
  }
  await p.click('#language');
  const response=p.waitForResponse(r=>r.url().endsWith('/api/voice'));
  await p.click('#listen');
  assert.equal((await response).status(),200);
  await p.waitForTimeout(300);
  await p.keyboard.press('Escape');
  let submitted=p.waitForResponse(r=>r.request().method()==='POST' && r.url().endsWith('/api/jobs'));
  await p.click('#generate');
  const res=await submitted;
  assert.equal(res.status(),202);
  const {id}=await res.json();
  await p.close();
  console.log('Submission page closed');
  for(let i=0;i<300;i++){
    const data=await (await ctx.request.get('/api/jobs')).json();
    const j=data.jobs.find(x=>x.id===id);
    assert.equal(j.mode,motion?'avatar':'slides');
    if(i%5===0||j.status==='completed')console.log('Server phase',j.status,j.done,j.total,j.error);
    if(j.status==='completed')break;
    assert.notEqual(j.status,'failed');
    await wait(1500);
  }
  if(!motion){
   require('node:child_process').execFileSync('docker',['compose','restart','studio'],{stdio:'inherit'});
   for(let i=0;i<50;i++){
    try{if((await ctx.request.get('/health')).status()===200)break}catch{}
    await wait(1000);
   }
   console.log('Restarted backend before reopening');
  }
  const p2=await ctx.newPage();
  await p2.goto('/');
  await p2.click('#nav-library');
  await p2.waitForSelector('#jobList a[href*="video.mp4"]',{timeout:10000});
  await p2.screenshot({path:dir+'/library.jpg',quality:86,fullPage:true});
  const url='/api/jobs/'+id+'/video.mp4';
  const mp4=await ctx.request.get(url+'?download=1');
  assert.equal(mp4.status(),200);
  fs.writeFileSync(dir+'/test.mp4',await mp4.body());
  const srt=await (await ctx.request.get('/api/jobs/'+id+'/subtitles.srt')).text();
  assert.equal(srt.split('\n').filter(s=>s&&!/^\d|-->/.test(s)).join(' '),script);
  assert.equal((await ctx.request.get(url,{headers:{range:'bytes=100-199'}})).status(),206);
  const other=await browser.newContext({baseURL:origin,ignoreHTTPSErrors:true});
  assert.equal((await other.request.get(url)).status(),401);
  const ok=await other.request.post('/api/login',{headers:{Origin:origin},
    data:{password:fs.readFileSync(process.env.STUDIO_PASSWORD_PATH,'utf8').trim()}});
  assert.equal(ok.status(),200);
  assert.equal((await other.request.get(url)).status(),200);
  assert.equal((await other.request.get('/api/jobs/'+id+'/narration.wav')).status(),200);
  await other.close();
  console.log('MP4, SRT, private range access passed');
  assert.deepEqual([...external],[]);
  assert.deepEqual(errors,[]); assert.deepEqual(overflow,[]);
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
