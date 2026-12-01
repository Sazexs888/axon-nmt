/* Optional BYOK Claude helper. Disabled by default; key never enters exports. */
const STORE = 'vektor-claude-byok-v1';
// The daily limit resets at local midnight, not at UTC midnight.
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const defaults = {enabled:false, consent:false, model:'claude-opus-5-5', dailyLimit:50, day:today(), count:0};
function read() { try { return {...defaults, ...(JSON.parse(localStorage.getItem(STORE) || '{}'))}; } catch { return {...defaults}; } }
function write(value) { try { localStorage.setItem(STORE, JSON.stringify({...defaults, ...value})); } catch { /* private mode: settings live for this page only */ } }
function current() { const value=read(); if(value.day!==today()) { value.day=today(); value.count=0; write(value); } return value; }
export function getAiSettings() { const value=current(); return {...value, hasKey:Boolean(value.key)}; }
export function saveAiSettings({enabled, consent, model, dailyLimit, key}) {
  const previous=current(); const next={...previous, enabled:Boolean(enabled), model:['claude-opus-5-5','claude-sonnet-5-5','claude-haiku-5-5'].includes(model)?model:defaults.model, dailyLimit:Math.max(1,Math.min(500,Number(dailyLimit)||50))};
  next.consent = Boolean(consent);
  if (!next.consent) next.enabled = false;
  if (typeof key === 'string' && key.trim()) next.key=key.trim();
  write(next); return getAiSettings();
}
export function deleteAiKey() { const value=current(); delete value.key; value.enabled=false; write(value); return getAiSettings(); }
export async function requestAiExplanation(question, selectedAnswer, {attempted=false, exam=false}={}) {
  const settings=current();
  if (exam || !attempted || !settings.enabled || !settings.consent || !settings.key || settings.count >= settings.dailyLimit) return null;
  const safeQuestion={prompt:question?.prompt || '', choices:Array.isArray(question?.choices)?question.choices:[], selected:selectedAnswer};
  const response=await fetch('https://api.anthropic.com/v1/messages',{method:'POST',headers:{'content-type':'application/json','x-api-key':settings.key,'anthropic-version':'2023-06-01','anthropic-dangerous-direct-browser-access':'true'},body:JSON.stringify({model:settings.model,max_tokens:700,system:'Ти навчальний помічник українською. Пояснюй кроками, не вигадуй фактів і не підміняй офіційний ключ. Відповідь коротка й конкретна.',messages:[{role:'user',content:`Поясни після моєї спроби. Умова: ${safeQuestion.prompt}\nВаріанти: ${safeQuestion.choices.join(' | ')}\nМій вибір: ${selectedAnswer}`}]})});
  if (!response.ok) throw new Error(`Claude API HTTP ${response.status}`);
  const data=await response.json(); const text=Array.isArray(data.content)?data.content.filter(x=>x.type==='text').map(x=>x.text).join('\n').trim():'';
  const latest=current(); latest.count=(Number(latest.count)||0)+1; write(latest); return text || null;
}
function bindSettings() {
  const enabled=document.querySelector('#ai-enabled'); if(!enabled) return;
  const key=document.querySelector('#ai-key'), model=document.querySelector('#ai-model'), limit=document.querySelector('#ai-daily-limit'), consent=document.querySelector('#ai-consent'), status=document.querySelector('#ai-status');
  const render=()=>{const s=getAiSettings(); enabled.checked=s.enabled; if (consent) consent.checked=s.consent; model.value=s.model; limit.value=s.dailyLimit; status.textContent=s.hasKey?`Ключ збережено лише на цьому пристрої · ${s.count}/${s.dailyLimit} запитів сьогодні`:'Ключ не додано; працюють офлайн-підказки.';};
  document.querySelector('#ai-save')?.addEventListener('click',()=>{saveAiSettings({enabled:enabled.checked,consent:consent?.checked,model:model.value,dailyLimit:limit.value,key:key.value}); key.value=''; render();});
  document.querySelector('#ai-delete')?.addEventListener('click',()=>{deleteAiKey(); key.value=''; render();});
  render();
}
if (typeof document !== 'undefined') document.addEventListener('DOMContentLoaded', bindSettings, {once:true});
