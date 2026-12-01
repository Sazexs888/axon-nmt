const {chromium}=require('playwright');
// Contrast audit (WCAG AA) of every screen for one palette. Usage:
//   python3 -m http.server 8123  (from the project root)
//   node scripts/contrast_audit.cjs white [http://127.0.0.1:8123/app/]
// Prints text styles below 4.5:1 (3:1 for large text), worst first. Decorative separators (/, ·, ›) are expected.
const palette=process.argv[2]||'white';
const BASE=process.argv[3]||'http://127.0.0.1:8123/app/';
(async()=>{const b=await chromium.launch();
const c=await b.newContext({viewport:{width:1280,height:900}});const p=await c.newPage();
await p.goto(BASE+'#/home');await p.waitForTimeout(2000);
const skip=await p.$('#onboarding-skip');if(skip&&await skip.isVisible()){await skip.click();await p.waitForTimeout(800);}
await p.evaluate(()=>document.querySelector('button[data-page="settings"]').click());await p.waitForTimeout(800);
await p.click('.settings-tab[data-settings-tab="look"]');await p.click(`[data-theme-choice="${palette}"]`);await p.waitForTimeout(500);
const agg={};
for (const pg of ['home','subjects','course','practice','insights','cards','summaries','planner','search','errors','diagnostics','settings']){
 await p.evaluate(x=>document.querySelector(`button[data-page="${x}"]`).click(),pg);await p.waitForTimeout(1500);
 await p.evaluate(()=>Promise.all(document.getAnimations().filter(a=>a.effect?.getTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>{}))));
 const res=await p.evaluate(()=>{
  const cvs=document.createElement('canvas');cvs.width=cvs.height=1;const cv=cvs.getContext('2d',{willReadFrequently:true});const rgba=c=>{cv.clearRect(0,0,1,1);cv.fillStyle='rgba(0,0,0,0)';cv.fillStyle=c;cv.fillRect(0,0,1,1);const d=cv.getImageData(0,0,1,1).data;return [d[0],d[1],d[2],d[3]/255]};
  const lum=([r,g,b])=>{const f=x=>{x/=255;return x<=.03928?x/12.92:((x+.055)/1.055)**2.4};return .2126*f(r)+.7152*f(g)+.0722*f(b)};
  const bgOf=el=>{let layers=[];for(let a=el;a;a=a.parentElement){const cs=getComputedStyle(a);if(cs.backgroundImage!=='none'&&!cs.backgroundImage.startsWith('url'))return null;const c=rgba(cs.backgroundColor);if(c[3]>0){layers.push(c);if(c[3]>=1)break}}let base=[255,255,255];for(const l of layers.reverse()){base=base.map((v,i)=>v*(1-l[3])+l[i]*l[3])}return base};
  const out=[];const scope=document.querySelectorAll('.page.active *, .sidebar *, .topbar *');
  for(const el of scope){if(!el.childNodes.length||![...el.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))continue;const txt=el.textContent.trim();if(txt.length<=1&&!/[\p{L}\d]/u.test(txt))continue;const r=el.getBoundingClientRect();if(!r.width||!r.height)continue;const cs=getComputedStyle(el);if(cs.visibility==='hidden'||+cs.opacity===0)continue;
   const fg=rgba(cs.color);const bg=bgOf(el);if(!bg)continue;const f=fg.slice(0,3).map((v,i)=>v*fg[3]+bg[i]*(1-fg[3]));const L1=lum(f),L2=lum(bg);const ratio=(Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
   const big=parseFloat(cs.fontSize)>=24||(parseFloat(cs.fontSize)>=18.6&&+cs.fontWeight>=700);
   if(ratio<(big?3:4.5)){const sel=el.tagName.toLowerCase()+(el.id?'#'+el.id:'')+(el.classList.length?'.'+[...el.classList].slice(0,2).join('.'):'')+' in .'+(el.parentElement.classList[0]||el.parentElement.tagName);out.push([sel,ratio.toFixed(2),cs.color,el.textContent.trim().slice(0,25)])}}
  return out});
 for(const [sel,r,col,t] of res){agg[sel]=agg[sel]||{n:0,min:9,col,t,pages:new Set()};agg[sel].n++;agg[sel].min=Math.min(agg[sel].min,+r);agg[sel].pages.add(pg)}}
const rows=Object.entries(agg).sort((a,b)=>a[1].min-b[1].min);
console.log('palette',palette,'distinct',rows.length);
process.exitCode=rows.some(([,v])=>v.min<3)?1:0;
for(const [s,v] of rows.slice(0,60))console.log(v.min.toFixed(2),s,'|',v.col,'|',v.t,'|',[...v.pages].join(','));
await b.close();})();
