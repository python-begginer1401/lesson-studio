'use strict';

const $ = id => document.getElementById(id);
const all = (query, root = document) => Array.from(root.querySelectorAll(query));
const make = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
const messages = {
  email:['البريد الإلكتروني','Email'],
  access:['إعداد الحساب أو استعادة كلمة المرور','Set up or reset my password'],
  activate:['تعيين كلمة المرور','Set password'],
  sent:['تحققي من بريدك لاستكمال إعداد الحساب.','Check your email for the private setup link.'],
  weak:['اختاري كلمة مرور من ١٢ حرفًا على الأقل.','Use at least 12 characters.'],
  expired:['الرابط غير صالح أو منتهي الصلاحية.','This link is invalid or expired.'],
  mail:['تعذّر إرسال الرسالة.','Could not send email.'],
  family:['بريد إحدى أفراد العائلة','Family email'],
  invite:['إرسال دعوة خاصة','Send invitation'],
  revoke:['إلغاء الوصول','Revoke access'],
  revoked:['أُلغي الوصول.','Access revoked.'],
  denied:['هذه العملية متاحة للمالك فقط.','Only the owner can do that.'],
  prepare:['إعداد الدرس','Prepare lesson'],
  makeVideo:['المعاينة والإنشاء','Preview and create'],
  saved:['حُفظ تلقائيًا','Saved'],
  conflict:['تم تعديل المسودة على جهاز آخر. احفظي نسخة قبل إعادة التحميل.','Changed on another device. Save a copy before reloading.'],
  budget:['توقّف الصوت عند حد الاستخدام. اختاري صوتًا آخر.','Speech limit reached. Choose another voice.'],
  audio:['الصوت','Audio'],
  rename:['إعادة التسمية','Rename'],
  'ar-SA-ZariyahNeural':['زارية · السعودية','Zariyah · Saudi Arabia'],
  'ar-EG-SalmaNeural':['سلمى · مصر','Salma · Egypt'],
  'ar-AE-FatimaNeural':['فاطمة · الإمارات','Fatima · UAE'],
  'en-US-JennyNeural':['جيني · الإنجليزية الأمريكية','Jenny · US'],
  'en-GB-SoniaNeural':['سونيا · الإنجليزية البريطانية','Sonia · UK'],
  credits: ['حقوق الاستخدام','Credits'],
  creditNote: ['للاستخدام العائلي غير التجاري. أضفنا معالجة للتشكيل وأوقات الكلمات.','For noncommercial family use. We adapted vowel handling and word timing.'],
  brand: ['استوديو الدروس', 'Lesson Studio'],
  language: ['English', 'العربية'],
  privacy: ['استوديو خاص', 'Private studio'],
  loading: ['جارٍ التحميل…','Loading…'],
  signIn: ['تسجيل الدخول', 'Sign in'],
  password: ['كلمة المرور', 'Password'],
  create: ['إنشاء فيديو', 'Create video'],
  library: ['فيديوهاتي', 'My videos'],
  presenters: ['المقدّمات', 'Presenters'],
  settings: ['الإعدادات', 'Settings'],
  title: ['عنوان الدرس', 'Lesson title'],
  optional: ['(اختياري)', '(optional)'],
  titleHint: ['أدخلي عنوان الدرس', 'Enter a lesson title'],
  script: ['نص الدرس', 'Lesson script'],
  upload: ['رفع ملف', 'Upload file'],
  paste: ['اكتبي نص الدرس هنا أو الصقيه…', 'Type or paste your Arabic lesson here…'],
  voice: ['الصوت', 'Narrator'],
  jata: ['راوية • فصحى', 'Standard Arabic'],
  nabra: ['راوية سعودية', 'Saudi Arabic'],
  nf2: ['مذيعة فصحى', 'Newsreader'],
  sf1: ['راوية قصص', 'Storyteller'],
  synced: ['تتضمّن الشرائح نصّ الدرس المتزامن مع الصوت', 'Slides show the script in sync with the narration'],
  listen: ['معاينة الصوت', 'Listen'],
  stop: ['إيقاف', 'Stop'],
  preview: ['المعاينة', 'Preview'],
  enlarge: ['تكبير المعاينة', 'Enlarge preview'],
  mode: ['نوع الفيديو', 'Video format'],
  talking: ['مقدّمة متحرّكة', 'Talking presenter'],
  slides: ['العرض التعليمي', 'Presentation'],
  slideLabel: ['العرض التعليمي · صورة ثابتة', 'Narrated slides · still portrait'],
  noText: ['سيظهر نص الدرس هنا', 'Your script will appear here'],
  choose: ['اختيار المقدّمة', 'Choose your presenter'],
  galleryHint: ['اختاري مقدّمة للعودة إلى درسِك.', 'Select a presenter to return to your lesson.'],
  captions: ['إظهار النص على الفيديو', 'Show captions'],
  saveDraft: ['حفظ مسودة', 'Save draft'],
  generate: ['إنشاء الفيديو', 'Generate video'],
  subtitleStyle: ['تنسيق النص على الفيديو', 'Caption style'],
  large: ['خط كبير', 'Large type'],
  background: ['خلفية داكنة للنص', 'Dark caption background'],
  dictionary: ['ضبط النطق', 'Pronunciation'],
  dictHint: ['اكتبي الكلمة كما وردت في النص ثم أضيفي نطقها بالتشكيل. يُحفظ ضبط النطق مع الدرس من دون تغيير النص المعروض.', 'Enter a word as written, then its pronunciation with vowel marks. Corrections are saved with each lesson and leave the displayed script unchanged.'],
  original: ['الكلمة', 'Word'],
  spoken: ['النطق', 'Pronunciation'],
  addWord: ['إضافة كلمة', 'Add a word'],
  duplicate: ['أكملي كل سطر بكلمتين وتجنّبي تكرار الكلمة الأصلية.', 'Complete each pair and remove any duplicate words.'],
  apply: ['العودة إلى الدرس', 'Back to lesson'],
  logout: ['تسجيل الخروج', 'Sign out'],
  refresh: ['تحديث', 'Refresh'],
  emptyLibrary: ['ستجدين هنا فيديوهاتك ومسوداتك.', 'Saved drafts and videos will appear here.'],
  underway: ['يمكنكِ إغلاق الصفحة والعودة لاحقًا لمتابعة الدرس.', 'You can close this page and return later to check your lesson.'],
  history: ['الدروس المحفوظة', 'Saved lessons'],
  untitled: ['درس بلا عنوان', 'Untitled lesson'],
  draft: ['مسودة', 'Draft'],
  waiting: ['بانتظار الدور', 'Waiting'],
  narration: ['جارٍ إعداد التعليق الصوتي', 'Generating narration'],
  animation: ['جارٍ تحريك المقدّمة', 'Animating presenter'],
  makingSlides: ['جارٍ إعداد الشرائح', 'Creating slides'],
  captionsStatus: ['جارٍ مزامنة النص', 'Synchronizing captions'],
  finalizing: ['جارٍ تجهيز الملف', 'Finalizing video'],
  completed: ['الفيديو جاهز', 'Video ready'],
  failed: ['تعذّر إكمال الفيديو', 'Video failed'],
  cancelled: ['أُلغي الطلب', 'Cancelled'],
  saveOK: ['حُفظت المسودة في «فيديوهاتي».', 'Draft saved in My videos.'],
  queued: ['تم استلام الدرس. يمكنكِ متابعة تقدّمه هنا.', 'Lesson received. Follow its progress here.'],
  replacing: ['استبدال النص الحالي؟', 'Replace your current script?'],
  replaceHint: ['أي تغييرات لم تحفظيها ستُفقد.', 'Any unsaved edits will be lost.'],
  replace: ['استبدال', 'Replace'],
  retry: ['إعادة المحاولة', 'Retry'],
  edit: ['متابعة الكتابة', 'Continue editing'],
  reuse: ['إعادة الإنشاء', 'Regenerate'],
  reusing: ['راجعي النص ثم اختاري إنشاء الفيديو.', 'Review your script, then select Generate video.'],
  download: ['تحميل الفيديو', 'Download MP4'],
  subtitles: ['تحميل الترجمة', 'Download captions'],
  share: ['مشاركة الفيديو', 'Share video'],
  shareUnavailable: ['حمّلي الفيديو ثم شاركيه من الملفات.', 'Download the video, then share it from Files.'],
  delete: ['حذف', 'Delete'],
  confirmDelete: ['حذف هذا الدرس وجميع ملفاته نهائيًا؟', 'Delete this lesson and its files permanently?'],
  deleted: ['حُذف الدرس.', 'Lesson deleted.'],
  cancel: ['إلغاء الطلب', 'Cancel job'],
  confirmCancel: ['إيقاف إنشاء هذا الفيديو؟', 'Stop creating this video?'],
  confirmExit: ['تسجيل الخروج؟', 'Sign out?'],
  close: ['إغلاق', 'Close'],
  back: ['تراجع', 'Go back'],
  review: ['راجعي ترتيب النص والتشكيل قبل إنشاء الفيديو.', 'Please review reading order and vowel marks before generating.'],
  reading: ['جارٍ قراءة الملف…', 'Reading file…'],
  document: ['تعذّرت قراءة الملف. اختاري ملف TXT أو DOCX أو PDF بنص قابل للتحديد، أو الصقي النص هنا.', 'Use a TXT, DOCX or selectable-text PDF, or paste your text here.'],
  tooBig: ['اختاري ملفًا بحجم ١٠ ميغابايت أو أقل.', 'Choose a file of 10 MB or less.'],
  empty: ['أدخلي نص الدرس أولًا.', 'Enter your lesson script first.'],
  tooLong: ['النص أطول من ١٠٠ ألف حرف. قسّميه إلى درسين قبل المتابعة.', 'This script exceeds 100,000 characters. Divide it into shorter lessons.'],
  invalid: ['راجعي نص الدرس. استخدمي كلمات عربية واكتبي نطق الاختصارات والرموز بالحروف.', 'Check the script. The narrators read Arabic. Spell out abbreviations and special symbols in Arabic.'],
  missing: ['الدرس غير متاح. حدّثي قائمة الفيديوهات.', 'Lesson not found. Refresh My videos.'],
  fileHint: ['ملف نصّي أو مستند وورد أو PDF قابل للقراءة، حتى ١٠ ميغابايت.', 'TXT, DOCX or text PDF, up to 10 MB.'],
  unavailable: ['هذا الخيار غير متاح الآن. اختاري خيارًا آخر أو حاولي لاحقًا.', 'This option is unavailable. Choose another option or try later.'],
  busy: ['هناك طلبات كثيرة. انتظري قليلًا ثم أعيدي المحاولة.', 'Too many requests. Please wait a moment, then retry.'],
  timeout: ['استغرق الطلب وقتًا طويلًا. أعيدي المحاولة.', 'This took too long. Please retry.'],
  storage: ['لا توجد مساحة كافية. احذفي درسًا لم تعودي بحاجة إليه ثم أعيدي المحاولة.', 'Storage is full. Remove an unwanted lesson before retrying.'],
  render: ['تعذّر تجهيز الدرس. جرّبي إعادة المحاولة.', 'Could not process this lesson. Please retry.'],
  login: ['تحققي من كلمة المرور وحاولي مجددًا.', 'Check your password and try again.'],
  session: ['انتهت الجلسة. سجّلي الدخول مجددًا.', 'Your session expired. Please sign in again.'],
  network: ['تعذّر الاتصال. تحققي من الإنترنت ثم أعيدي المحاولة.', 'Connection lost. Check your internet connection and retry.'],
  playback: ['تعذّر تشغيل المعاينة. جرّبي التحميل.', 'Unable to play the preview. Try downloading the file.'],
  listenFailed: ['تعذّر تشغيل عيّنة الصوت. أعيدي المحاولة.', 'Could not play the voice sample. Please retry.']
};
const people = {
  zainab: ['زينب','Zainab'], fatima: ['فاطمة','Fatima'], ruqayya: ['رقية','Ruqayya'],
  sakina: ['سكينة','Sakina'], masouma: ['معصومة','Masouma'], narjis: ['نرجس','Narjis']
};
const paths = {
  globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
  add:'M12 7v10M7 12h10M7 3h10q4 0 4 4v10q0 4-4 4H7q-4 0-4-4V7q0-4 4-4Z',
  library:'M5 6h14q2 0 2 2v11q0 2-2 2H5q-2 0-2-2V8q0-2 2-2ZM7 2h10M10 10.5l5 3-5 3Z',
  people:'M13 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM2 20q0-5 7-5t7 5M16 4.5q6 3.5 0 7M18 15q4 1 4 5',
  settings:'M4 6h5m4 0h7M4 12h9m4 0h3M4 18h3m4 0h9M13 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  upload:'M12 15V3m-5 5 5-5 5 5M3 15v3q0 3 3 3h12q3 0 3-3v-3',
  wave:'M3 10v4M7.5 6v12M12 3v18M16.5 8v8M21 10v4',
  clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  expand:'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5',
  slides:'M3 4h18v13H3zM7 21h10m-5-4v4M7 9h10m-10 4h6',
  save:'M4 5q0-2 2-2h10l5 5v11q0 2-2 2H6q-2 0-2-2ZM8 3v6h8V3M8 21v-7h9v7',
  video:'M5 5h9q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V7q0-2 2-2Zm11 5 6-3v10l-6-3',
  play:'M7 4l12 8-12 8Z',
  stop:'M6 6h12v12H6z',
  close:'M6 6l12 12M6 18 18 6',
  check:'M4 12l5 5L20 6',
  refresh:'M20 11a8 8 0 0 0-14-5L3 9m0-5v5h5m-4 4a8 8 0 0 0 14 5l3-3m0 5v-5h-5',
  lock:'M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2ZM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  exit:'M10 4H5q-2 0-2 2v12q0 2 2 2h5M9 12h12m-5-5 5 5-5 5',
  download:'M12 3v13m-5-5 5 5 5-5M4 17v2q0 2 2 2h12q2 0 2-2v-2',
  delete:'M3 6h18m-2 0-1 13q0 2-2 2H8q-2 0-2-2L5 6m4 0V3h6v3m-5 4v7m4-7v7'
};
function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns,'svg'), p = document.createElementNS(ns,'path');
  for (const [key,value] of Object.entries({viewBox:'0 0 24 24',width:21,height:21,fill:'none',stroke:'currentColor','stroke-width':1.85,'stroke-linejoin':'round','stroke-linecap':'round','aria-hidden':true})) svg.setAttribute(key,value);
  p.setAttribute('d',paths[name]); svg.append(p);
  return svg;
}
for (const box of all('.brand')) box.append($('logo').content.cloneNode(true));
for (const el of all('[data-i]')) el.prepend(icon(el.dataset.i));

// Preferences only. Scripts, dictionary entries, and credentials stay out of web storage.
const pref = {
  get(key, fallback) { try { return localStorage.getItem('studio.'+key) ?? fallback; } catch { return fallback; } },
  set(key, value) { try { localStorage.setItem('studio.'+key, String(value)); } catch {} }
};
let en = pref.get('language','ar') === 'en';
const t = key => messages[key]?.[en ? 1 : 0] || messages.network[en ? 1 : 0];
const nameOf = id => people[id]?.[en ? 1 : 0] || '';
const locale = () => en ? 'en-US' : 'ar-SA-u-ca-gregory';
const num = n => Number(n).toLocaleString(locale());
const avatarPath = id => '/avatars/' + id + '.jpg';
const pages = ['create','library','presenters','settings'];
let page='create', chosen=pref.get('avatar','zainab'), mode='slides', voices=[], avatars=false;
if (!Object.hasOwn(people, chosen)) chosen='zainab';
let jobs=[], loggedIn=false, epoch=0, pageError=false, previewAudio, toastTimeout, fetching=false, sending=false;
let setupToken=new URLSearchParams(location.hash.slice(1)).get('setup');
if(setupToken) history.replaceState(null,'',location.pathname);
let revision=0, autoTimer, lastSave=Promise.resolve();
let activeRequest=null, activePreview=null, dirty=false;
const canShare = !!(navigator.share && navigator.canShare);
const inProgress = j => ['waiting','narration','animation','captions','finalizing'].includes(j.status);
const shortTitle = job => job.title || t('untitled');
const issue = err => t(Object.hasOwn(messages, err?.message) ? err.message : 'network');
const mobile = matchMedia('(max-width:759px)');
function locateToggle(){
  const control = $('captions').parentNode;
  if (mobile.matches) $('avatarGrid').after(control);
  else $('saveDraft').before(control);
}
locateToggle(); mobile.addEventListener('change', locateToggle);
function notify(msg, failed=false) {
  const el=$('toast'); clearTimeout(toastTimeout);
  el.classList.toggle('fault',failed); el.textContent=msg; el.hidden=false;
  toastTimeout=setTimeout(()=>{el.hidden=true},failed?6500:4000);
}
function control(label, callback, cls='secondary', glyph) {
  const b=make('button',t(label),cls); b.type='button';
  if(glyph) b.prepend(icon(glyph));
  b.onclick=callback; return b;
}
function openDialog(title, ...items) {
  const dlg=$('dialog');
  if(dlg.open) dlg.close();
  dlg.classList.remove('media');
  $('dialogTitle').textContent=title;
  $('dialogContent').replaceChildren(...items);
  $('dialogActions').replaceChildren();
  dlg.showModal();
}
$('close').onclick=()=>$('dialog').close();
$('dialog').onclose=()=>{
  if ($('dialog').open) return;
  const v=$('dialogContent').querySelector('video');
  if (v) { v.pause(); v.removeAttribute('src'); v.load(); }
  $('dialogContent').replaceChildren();
  $('dialogActions').replaceChildren();
};
function confirmAction(title, description, label, callback){
  openDialog(title,make('p',description));
  $('dialogActions').append(
    control('back',()=>$('dialog').close()),
    control(label,()=>{ $('dialog').close(); callback(); },label==='delete'?'secondary danger':'primary')
  );
}
function warnBeforeReplace(callback) {
  if (!dirty) return callback();
  confirmAction(t('replacing'),t('replaceHint'),'replace',callback);
}
function showPage(dest, focus=true){
  page=dest;
  for (const id of pages) {
    $(id).hidden=id!==dest;
    const link=$('nav-'+id);
    if(id===dest) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  $('heading').textContent=t(dest);
  document.title=t(dest)+' · '+t('brand');
  if (dest!=='create') stopVoice();
  if (dest==='library') { paintJobs(); updateJobs(); }
  if (focus) {
    window.scrollTo({top:0,behavior:'instant'});
    (getComputedStyle($('heading')).display==='none' ? $('nav-'+dest) : $('heading')).focus({preventScroll:true});
  }
}
for(const b of all('[data-page]')) b.onclick=()=>{
  if (page==='settings' && b.dataset.page!=='settings' && !dictionary()) return;
  showPage(b.dataset.page);
};
function translate(){
  const root=document.documentElement;
  root.dir=en?'ltr':'rtl'; root.lang=en?'en':'ar';
  for(const el of all('[data-t]')) el.textContent=t(el.dataset.t);
  for(const el of all('[data-placeholder]')) el.placeholder=t(el.dataset.placeholder);
  $('language').lang=$('gateLanguage').lang=en?'ar':'en';
  $('mode').setAttribute('aria-label',t('mode'));
  $('close').setAttribute('aria-label',t('close'));
  $('preview').setAttribute('aria-label',t('enlarge'));
  $('file').setAttribute('aria-label',t('upload'));
  $('upload').title=$('formats').textContent=t('fileHint');
  for(const el of all('.entry input')) el.setAttribute('aria-label',t(el.dataset.placeholder));
  for(const el of all('.entry button')) el.setAttribute('aria-label',t('delete'));
  document.title=t('brand');
  if (!loggedIn) return;
  voiceOptions($('voice').value);
  galleries(); preview(); showPage(page,false);
}
function switchLanguage(){
  stopVoice(); en=!en; pref.set('language',en?'en':'ar');
  $('loginError').hidden=true; $('toast').hidden=true;
  $('fileInfo').hidden=true; $('network').textContent=t('network');
  translate();
}
$('language').onclick=$('gateLanguage').onclick=switchLanguage;
function galleries(){
  for(const root of [$('avatarGrid'),$('gallery')]){
    root.replaceChildren();
    for (const id of Object.keys(people)) {
      const btn=make('button',null,'person'), shot=make('span',null,'shot');
      const img=make('img'), check=make('span',null,'tick');
      img.src=avatarPath(id); img.alt=''; check.append(icon('check')); shot.append(img,check);
      btn.type='button'; btn.dataset.avatar=id;
      btn.append(shot,make('span',nameOf(id)));
      btn.onclick=()=>{
        chosen=id; pref.set('avatar',id); preview();
        if (root.id==='gallery') showPage('create');
      };
      root.append(btn);
    }
  }
}
function preview(){
  for (const b of all('[data-avatar]')) b.setAttribute('aria-pressed',String(b.dataset.avatar===chosen));
  for (const b of all('[data-mode]')) b.setAttribute('aria-pressed',String(b.dataset.mode===mode));
  $('mode').hidden=!avatars; $('slidesOnly').hidden=avatars;
  $('captions').parentNode.hidden=$('background').parentNode.hidden=mode==='slides';
  $('synced').hidden=mode!=='slides';
  $('preview').classList.toggle('large',$('large').checked);
  const src=avatarPath(chosen);
  if($('portrait').getAttribute('src')!==src) $('portrait').src=src;
  $('portrait').alt=nameOf(chosen);
  $('preview').classList.toggle('slides',mode==='slides');
  const script=$('script').value.trim();
  const words=script?script.split(/\s+/u):[];
  const seconds=Math.ceil(words.length*60/125);
  const mins=Math.floor(seconds/60), rest=seconds%60;
  const duration=fmtTime(mins,rest);
  const count=words.length;
  const unit=count%100>=3 && count%100<=10?' كلمات':' كلمة';
  $('wordCount').textContent=en?num(count)+(count===1?' word':' words'):num(count)+unit;
  $('estimate').textContent=(en?'Est. ':'حوالي ')+duration;
  const sample=(text,limit)=>{
    const a=Array.from(text);
    if(a.length<=limit) return text;
    const prefix=a.slice(0,limit).join('');
    return (prefix.lastIndexOf(' ')>limit*.55?prefix.slice(0,prefix.lastIndexOf(' ')):prefix)+'…';
  };
  $('slideTitle').textContent=sample($('title').value.trim()||(script?'استوديو الدروس':t('title')),40);
  $('slideText').textContent=sample(script||t('noText'),49);
  const cap=$('captionText');
  cap.textContent=$('captions').checked && mode==='avatar'?sample(script,48):'';
  cap.classList.toggle('large',$('large').checked); cap.classList.toggle('shade',$('background').checked);
}
function fmtTime(minutes,seconds){
  const pad=n=>n.toLocaleString(locale(),{minimumIntegerDigits:2,useGrouping:false});
  return '\u2066'+pad(minutes)+':'+pad(seconds)+'\u2069';
}
$('preview').onclick=()=>{
  const frame=make('div',null,$('preview').className);
  for (const child of all('#preview > :not(.enlarge)')){
    const copy=child.cloneNode(true);
    for(const node of [copy,...all('[id]',copy)]) node.removeAttribute('id');
    frame.append(copy);
  }
  openDialog(t('preview'),frame); $('dialog').classList.add('media');
};
for(const input of [$('script'),$('title')]) input.oninput=()=>{dirty=true; preview()};
for (const key of ['large','captions','background']){
  $(key).checked=pref.get(key,key==='large'?'false':'true')==='true';
  $(key).onchange=()=>{pref.set(key,$(key).checked); preview()};
}
for(const b of all('[data-mode]')) b.onclick=()=>{
  if(b.dataset.mode==='avatar' && !avatars) return;
  mode=b.dataset.mode; pref.set('mode',mode); preview();
};

async function request(path,{body, method, type='json', signal, format}={}){
  const headers={Accept:type==='blob'?'*/*':'application/json'};
  if (format) {headers['X-Format']=format; headers['Content-Type']='application/octet-stream'}
  else if (body!==undefined) {headers['Content-Type']='application/json'; body=JSON.stringify(body)}
  const res=await fetch('/api/'+path,{method:method || (body===undefined?'GET':'POST'), headers, body, signal, cache:'no-store',credentials:'same-origin',redirect:'error'});
  if (!res.ok){
    const reason=await res.json().catch(()=>({}));
    if(res.status===401 && loggedIn){ signInScreen('session'); throw new Error('session'); }
    throw new Error(res.status===429?'busy':reason.error || 'network');
  }
  if(type==='response') return res;
  if(type==='blob') return res.blob();
  if(res.status===204) return {};
  const s=await res.text(); return s?JSON.parse(s):{};
}
function signInScreen(reason){
  clearTimeout(autoTimer); $('auto').textContent=''; $('email').value=$('familyEmail').value='';
  epoch++; loggedIn=false; jobs=[]; dirty=false; fetching=false; activeRequest=null;
  stopVoice(); $('dialog').close();
  for (const id of ['script','title','password','file']) $(id).value='';
  for (const id of ['corrections','jobList']) $(id).replaceChildren();
  for (const id of ['app','opening','toast','network','fileInfo']) $(id).hidden=true;
  preview(); $('gate').hidden=false;
  $('loginError').textContent=reason?t(reason):''; $('loginError').hidden=!reason;
  document.title=t('brand');
}
async function boot(){
  const session=await request('session');
  $('byEmail').hidden=$('access').hidden=!session.accounts;
  $('email').required=session.accounts;
  $('family').hidden=session.role!=='owner';
  if(!session.authenticated){
    signInScreen();
    if(setupToken){$('login').textContent=t('activate'); $('password').autocomplete='new-password'}
    return;
  }
  epoch++; loggedIn=true;
  voices=session.voices.filter(id=>Object.hasOwn(messages,id));
  avatars=session.avatars===true;
  mode=avatars && pref.get('mode','avatar')==='avatar'?'avatar':'slides';
  voiceOptions(pref.get('voice',voices[0]));
  page='create'; translate();
  $('gate').hidden=$('opening').hidden=true; $('app').hidden=false;
  const snapshot=await request('workspace');
  revision=snapshot.revision;
  if(snapshot.note && !dirty) reuse(snapshot.note);
  const loaded=await updateJobs();
  if (loaded && jobs.length && !$('corrections').children.length && page!=='settings' && !dirty) setDictionary(jobs[0].dictionary);
}
$('signin').onsubmit=async e=>{
  e.preventDefault(); $('login').disabled=true; $('loginError').hidden=true;
  try {
    const body={email:$('email').value,password:$('password').value};
    if(setupToken) {await request('redeem',{body:{...body,token:setupToken}});setupToken=null}
    await request('login',{body});
    $('password').value=''; await boot();
  } catch (err){
    $('loginError').textContent=issue(err); $('loginError').hidden=false;
  } finally { $('login').disabled=false; }
};
async function familyAction(action,field){
  if(!$(field).value||!$(field).reportValidity())return $(field).focus();
  try{
    await request(action,{body:{email:$(field).value}});
    notify(t(action==='access'?'sent':action==='invite'?'invite':'revoked'));
    if(field==='familyEmail')$(field).value='';
  }catch(err){notify(issue(err),true)}
}
$('access').onclick=()=>familyAction('access','email');
$('invite').onclick=()=>familyAction('invite','familyEmail');
$('revoke').onclick=()=>confirmAction(t('revoke'),$('familyEmail').value,'revoke',()=>familyAction('revoke','familyEmail'));
$('logout').onclick=()=>confirmAction(t('confirmExit'),dirty?t('replaceHint'):'','logout',async ()=>{
  try { await request('logout',{body:{}}); signInScreen(); }
  catch(err){notify(issue(err),true)}
});
function voiceOptions(selected){
  $('voice').replaceChildren(...voices.map(id=>new Option(t(id),id)));
  $('voice').value=voices.includes(selected)?selected:(voices[0]||'');
  $('voice').disabled=voices.length<2;
  $('listen').disabled=$('generate').disabled=$('saveDraft').disabled=!voices.length||sending;
}
$('voice').onchange=()=>{pref.set('voice',$('voice').value); stopVoice()};
function stopVoice(){
  if(activePreview){activePreview.abort(); activePreview=null}
  if(previewAudio){
    previewAudio.pause(); URL.revokeObjectURL(previewAudio.src); previewAudio=null;
  }
  $('listen').replaceChildren(icon('play'),make('span',t('listen')));
}
$('listen').onclick=async ()=>{
  if (activePreview || previewAudio) return stopVoice();
  const controller=activePreview=new AbortController();
  $('listen').replaceChildren(icon('stop'),make('span',t('stop')));
  try{
    const blob=await request('voice',{type:'blob',body:{voice:$('voice').value},signal:controller.signal});
    if(controller!==activePreview) return;
    const a=previewAudio=new Audio(URL.createObjectURL(blob));
    a.onended=()=>{if(a===previewAudio)stopVoice()};
    try { await a.play(); }
    catch {
      if(a!==previewAudio) return;
      // Safari may require a second tap after a long network round-trip.
      const player=make('audio'); player.controls=true; player.src=URL.createObjectURL(blob);
      player.onerror=()=>notify(t('listenFailed'),true);
      $('dialog').addEventListener('close',()=>{player.pause();URL.revokeObjectURL(player.src)},{once:true});
      stopVoice(); openDialog(t('listen'),player);
    }
  } catch(err){
    if(activePreview===controller){ stopVoice(); notify(issue(err),true); }
  }
};
$('upload').onclick=()=>$('file').click();
$('file').onchange=async ()=>{
  const file=$('file').files[0]; $('file').value='';
  if(!file) return;
  const format=file.name.split('.').at(-1).toLowerCase();
  if(!['txt','docx','pdf'].includes(format) || !file.size) return notify(t('document'),true);
  if(file.size>10*1024*1024) return notify(t('tooBig'),true);
  const stamp=epoch;
  $('fileInfo').hidden=false; $('fileInfo').textContent=t('reading');
  $('upload').disabled=$('generate').disabled=$('saveDraft').disabled=true;
  try{
    const {text}=await request('extract',{body:file,format});
    if(stamp!==epoch) return;
    if(!text?.trim()) throw new Error('document');
    if(Array.from(text).length>100000) throw new Error('tooLong');
    $('fileInfo').hidden=true;
    const useText=()=>{
      $('script').value=text; $('fileInfo').textContent=t('review'); $('fileInfo').hidden=false;
      dirty=true; preview(); autosave(); $('script').focus();
    };
    if($('script').value.trim()) confirmAction(t('replacing'),t('replaceHint'),'replace',useText);
    else useText();
  } catch(err){ $('fileInfo').hidden=true; notify(issue(err),true) }
  finally {
    $('upload').disabled=sending;
    $('generate').disabled=$('saveDraft').disabled=sending||!voices.length;
  }
};
function addEntry(key='',value=''){
  if($('corrections').children.length>=100) return;
  const entry=make('div',null,'entry');
  for(const [id,val] of [['original',key],['spoken',value]]){
    const field=make('input'); field.type='text'; field.value=val; field.dir='auto';
    field.autocomplete='off'; field.maxLength=80;
    field.placeholder=t(id); field.dataset.placeholder=id; field.setAttribute('aria-label',t(id));
    field.oninput=()=>{dirty=true};
    entry.append(field);
  }
  const remove=control('delete',()=>{
    entry.remove(); dirty=true; $('addWord').hidden=false;
  },'plain danger');
  remove.replaceChildren(icon('delete')); remove.setAttribute('aria-label',t('delete'));
  entry.append(remove); $('corrections').append(entry);
  $('addWord').hidden=$('corrections').children.length>=100;
  return entry;
}
$('addWord').onclick=()=>addEntry()?.firstChild.focus();
function setDictionary(obj){
  $('corrections').replaceChildren(); $('addWord').hidden=false;
  for(const [key,value] of Object.entries(obj||{})) addEntry(key,value);
}
function dictionary(){
  const out=Object.create(null);
  for(const row of all('.entry')){
    const [key,value]=all('input',row).map(i=>i.value.trim());
    if(!key && !value) continue;
    if(!key || !value || Object.hasOwn(out,key)){
      notify(t('duplicate'),true); row.firstChild.focus(); return null;
    }
    out[key]=value;
  }
  return out;
}
$('apply').onclick=()=>{ if(dictionary()) showPage('create') };
function autosave(){
  if(!loggedIn||sending)return;
  clearTimeout(autoTimer); $('auto').textContent='';
  const mark=epoch;
  autoTimer=setTimeout(()=>{
    if(mark!==epoch||sending)return;
    const script=$('script').value, corrections=dictionary();
    if(!corrections || script.length>100000)return;
    const note=script.trim()?{title:$('title').value,script,mode,avatar:chosen,voice:$('voice').value,
      size:$('large').checked?'large':'normal',background:$('background').checked,
      captions:$('captions').checked,dictionary:corrections}:null;
    lastSave=lastSave.then(async()=>{
      if(mark!==epoch)return;
      const result=await request('workspace',{body:{revision,note}});
      if(mark!==epoch)return;
      revision=result.revision;
      if(script===$('script').value)$('auto').textContent=note?t('saved'):'';
    }).catch(err=>notify(issue(err),true));
  },1100);
}
for(const node of [$('script'),$('title'),$('voice'),$('large'),$('background'),$('captions')])
  node.addEventListener('input',autosave);
for(const node of [$('avatarGrid'),$('apply'),$('mode')])node.addEventListener('click',autosave);
async function submit(draft){
  if(sending) return;
  const script=$('script').value;
  if(!script.trim() || Array.from(script).length>100000) {
    notify(t(!script.trim()?'empty':'tooLong'),true); $('script').focus(); return;
  }
  const corrections=dictionary();
  if(!corrections){showPage('settings'); return}
  const data={
    title:$('title').value.trim(),script,mode,avatar:chosen,voice:$('voice').value,
    size:$('large').checked?'large':'normal',background:$('background').checked,
    captions:mode==='slides'||$('captions').checked,dictionary:corrections,draft
  };
  // Only retry the same key after an ambiguous response to the same payload.
  const payload=JSON.stringify(data);
  if(activeRequest?.payload!==payload) activeRequest={payload,id:crypto.randomUUID()};
  const stamp=epoch;
  stopVoice();
  sending=$('saveDraft').disabled=$('generate').disabled=$('upload').disabled=true;
  try{
    clearTimeout(autoTimer); await lastSave;
    if(stamp!==epoch)return;
    await request('jobs',{body:{...data,request_id:activeRequest.id}});
    if(stamp!==epoch) return;
    activeRequest=null;
    if(script===$('script').value && data.title===$('title').value.trim()) {
      dirty=false;
      if(!draft){$('script').value=$('title').value=''; $('fileInfo').hidden=true; preview()}
    }
    if (fetching) {fetchId++; fetching=false}
    showPage('library'); notify(t(draft?'saveOK':'queued'));
    if(!draft&&!$('script').value){
      const cleared=await request('workspace',{body:{revision,note:null}});
      if(stamp===epoch){revision=cleared.revision;$('auto').textContent=''}
    }
  } catch(err){notify(issue(err),true)}
  finally { sending=$('saveDraft').disabled=$('generate').disabled=$('upload').disabled=false; }
}
$('generate').onclick=()=>submit(false);
$('saveDraft').onclick=()=>submit(true);
function reuse(job){
  warnBeforeReplace(()=>{
    const needsChanges=!voices.includes(job.voice) || (job.mode==='avatar'&&!avatars);
    $('script').value=job.script; $('title').value=job.title||'';
    if(voices.includes(job.voice)) $('voice').value=job.voice;
    $('captions').checked=job.captions;
    $('large').checked=job.size==='large'; $('background').checked=job.background;
    if(job.mode==='slides'||avatars) mode=job.mode;
    chosen=job.avatar; setDictionary(job.dictionary);
    dirty=false; $('fileInfo').hidden=true; preview(); showPage('create');
    if(needsChanges){
      $('fileInfo').hidden=false;
      $('fileInfo').textContent=en?'The previous voice or format is unavailable. Check the current choices before generating.':'الصوت السابق أو نوع الفيديو غير متاح. راجعي الخيارات الحالية قبل إنشاء الفيديو.';
    } else notify(t('reusing'));
    $('script').focus();
  });
}
function resource(job,file){
  return '/api/jobs/'+encodeURIComponent(job.id)+'/'+file;
}
function download(job,file,label){
  const link=make('a',label,'button secondary');
  link.href=resource(job,file)+'?download=1';
  link.download='lesson-'+job.id.slice(0,8)+'.'+file.split('.').pop();
  return link;
}
function watch(job) {
  const v=make('video'); v.controls=true; v.playsInline=true; v.preload='metadata';
  v.poster=resource(job,'poster.jpg'); v.src=resource(job,'video.mp4');
  v.onerror=()=>{ if (v.hasAttribute('src')) $('dialogContent').append(make('p',t('playback'),'fault')) };
  const track=make('track'); track.kind='captions'; track.label='العربية';
  track.srclang='ar'; track.src=resource(job,'subtitles.vtt'); v.append(track);
  openDialog(shortTitle(job),v); $('dialog').classList.add('media');
  const dl=download(job,'video.mp4',t('download')); dl.prepend(icon('download'));
  $('dialogActions').append(dl);
  v.play().catch(()=>{});
}
async function share(job,btn){
  btn.disabled=true;
  try {
    const res=await request('jobs/'+encodeURIComponent(job.id)+'/video.mp4',{type:'response'});
    const bytes=Number(res.headers.get('Content-Length'));
    if(!bytes || bytes>48*1024*1024) {
      await res.body?.cancel(); throw new Error('shareUnavailable');
    }
    const file=new File([await res.blob()],'lesson.mp4',{type:'video/mp4'});
    const data={title:shortTitle(job),files:[file]};
    if(!navigator.canShare(data)) throw new Error('shareUnavailable');
    openDialog(t('share'),make('p',shortTitle(job)));
    $('dialogActions').append(control('share',async ()=>{
      try { await navigator.share(data); $('dialog').close(); }
      catch(err){if(err.name!=='AbortError') $('dialogContent').textContent=t('shareUnavailable')}
    },'primary'));
  } catch(err) {notify(issue(err),true)}
  finally {btn.disabled=false}
}
async function act(job,action,btn){
  btn.disabled=true;
  try {
    const path='jobs/'+encodeURIComponent(job.id);
    if(action==='delete') await request(path,{method:'DELETE'});
    else await request(path+'/'+action,{body:{}});
    await updateJobs(true); notify(t(action==='delete'?'deleted':action==='retry'?'queued':'cancelled'));
  } catch(err){notify(issue(err),true)}
  finally {btn.disabled=false}
}
function card(job){
  const complete=job.status==='completed';
  const row=make('article'), body=make('div'), actions=make('div',null,'actions');
  row.dataset.id=job.id;
  const img=make('img'); img.alt=''; img.loading='lazy';
  img.src=complete?resource(job,'poster.jpg'):avatarPath(job.avatar);
  const title=make('h2',shortTitle(job)); title.dir='auto';
  const date=new Date(job.created*1000).toLocaleDateString(locale(),{day:'numeric',month:'short',year:'numeric'});
  const info=[date,nameOf(job.avatar),t(job.voice),t(job.mode==='slides'?'slides':'talking')];
  if(job.duration>0){
    const seconds=Math.round(job.duration);
    info.push(fmtTime(Math.floor(seconds/60), seconds%60));
  }
  const status=job.status==='captions'?'captionsStatus':job.status==='animation'&&job.mode==='slides'?'makingSlides':job.status;
  const message=make('strong',t(status),complete?'success':job.status==='failed'?'fault':'');
  body.append(title,make('p',info.join(' · '),'muted'),message);
  if(inProgress(job)){
    if(job.total>0){
      const progress=make('progress'); progress.max=job.total; progress.value=job.done||0;
      progress.setAttribute('aria-label',t(status)); body.append(progress);
      message.textContent+=' · '+num(job.done||0)+' / '+num(job.total);
    }
    actions.append(control('cancel',e=>{
      const btn=e.currentTarget;
      confirmAction(t('confirmCancel'),shortTitle(job),'cancel',()=>act(job,'cancel',btn));
    },'plain danger'));
  } else {
    if(complete){
      const link=download(job,'video.mp4',t('download')); link.prepend(icon('download'));
      actions.append(control('preview',()=>watch(job),'primary','play'),link);
      actions.append(download(job,'narration.wav',t('audio')));
      if(canShare) actions.append(control('share',e=>share(job,e.currentTarget)));
      const subs=make('span',t('subtitles'),'sr-only');
      actions.append(subs);
      for (const [file,label] of [['subtitles.srt','SRT'],['subtitles.vtt','VTT']]){
        const a=download(job,file,label); a.setAttribute('aria-label',t('subtitles')+' '+label); actions.append(a);
      }
    } else if(job.status==='failed'||job.status==='cancelled'){
      if(job.status==='failed')body.append(make('p',t(Object.hasOwn(messages,job.error)?job.error:'render'),'fault'));
      actions.append(control('retry',e=>act(job,'retry',e.currentTarget),'primary','refresh'));
    }
    actions.append(control(job.status==='draft'?'edit':'reuse',()=>reuse(job),job.status==='draft'?'primary':'secondary'));
    actions.append(control('rename',()=>{
      const input=make('input');input.maxLength=140;input.value=job.title;input.dir='auto';input.setAttribute('aria-label',t('title'));
      openDialog(t('rename'),input);
      $('dialogActions').append(control('rename',async()=>{
        try{await request('jobs/'+job.id+'/rename',{body:{title:input.value}});$('dialog').close();await updateJobs(true)}
        catch(err){notify(issue(err),true)}
      },'primary'));
    }));
    actions.append(control('delete',e=>{
      const btn=e.currentTarget;
      confirmAction(t('confirmDelete'),shortTitle(job),'delete',()=>act(job,'delete',btn));
    },'plain danger','delete'));
  }
  body.append(actions); row.append(img,body); return row;
}
function paintJobs(){
  $('historyHint').textContent=t(jobs.some(inProgress)?'underway':jobs.length?'history':fetching?'loading':'emptyLibrary');
  const list=$('jobList'), existing=new Map(all('article',list).map(el=>[el.dataset.id,el]));
  let prev=null;
  for(const job of jobs) {
    let row=existing.get(job.id);
    existing.delete(job.id);
    const key=JSON.stringify([en,job.title,job.status,job.done,job.total,job.error,job.duration]);
    if(!row || row.dataset.key!==key){
      const fresh=card(job); fresh.dataset.key=key;
      if(row) row.replaceWith(fresh);
      row=fresh;
    }
    if(row.parentNode!==list||row.previousElementSibling!==prev)list.insertBefore(row,prev?prev.nextSibling:list.firstChild);
    prev=row;
  }
  for(const stale of existing.values()) stale.remove();
}
let fetchId=0;
async function updateJobs(force=false){
  if(!loggedIn || (fetching&&!force))return false;
  const id=++fetchId, stamp=epoch;
  fetching=true; $('refresh').disabled=true;
  try{
    const data=await request('jobs');
    if(id!==fetchId || epoch!==stamp) return false;
    jobs=data.jobs.slice().sort((a,b)=>b.created-a.created);
    $('network').hidden=true; pageError=false; return true;
  } catch(err) {
    if(loggedIn&&id===fetchId){ pageError=true; $('network').hidden=false; $('network').textContent=issue(err) }
    return false;
  } finally {
    if(id===fetchId){
      fetching=false; $('refresh').disabled=false;
      if(loggedIn && page==='library')paintJobs();
    }
  }
}
$('refresh').onclick=()=>updateJobs();
setInterval(()=>{
  if(document.hidden || !loggedIn || $('dialog').open) return;
  if(pageError || page==='library' && jobs.some(inProgress)) updateJobs();
},4500);
document.addEventListener('visibilitychange',()=>{ if(!document.hidden && page==='library') updateJobs() });
window.addEventListener('online',()=>{ if(loggedIn) updateJobs(); else boot().catch(()=>signInScreen('network')) });
translate();
boot().catch(()=>signInScreen('network'));
