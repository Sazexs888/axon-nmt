import {makeOfflineAssistant} from './explainer.js';
const root = document.querySelector('[data-offline-assistant]');
let question = null; let selected = null; let attempted = false; let exam = false;
const buttons = [['start','З чого почати'],['more','Ще підказку'],['wrong','Чому мій варіант неправильний'],['simple','Поясни простіше'],['similar','Схожий приклад'],['full','Повний розв’язок']];
function render(text='') { if (!root) return; root.hidden = exam || !question; root.querySelector('[data-assistant-output]').textContent = text; }
function refresh() { if (!root || !question) return; const a=makeOfflineAssistant(question,selected,attempted); root.querySelector('[data-assistant-output]').textContent=''; root.querySelectorAll('[data-assistant-action]').forEach(b=>b.disabled=!attempted && b.dataset.assistantAction==='full'); }
if (root) {
  root.innerHTML='<button type="button" class="assistant-toggle" data-assistant-toggle aria-expanded="false"><span aria-hidden="true">✦</span> Підказки помічника</button><div class="assistant-sheet" hidden><div class="assistant-title"><span class="assistant-avatar" aria-hidden="true">✦</span><strong>Помічник AXON</strong></div><div class="assistant-actions">'+buttons.map(([id,label])=>`<button type="button" class="subtle-button" data-assistant-action="${id}">${label}</button>`).join('')+'</div><p class="assistant-output" data-assistant-output role="status" aria-live="polite"></p></div>';
  root.querySelector('[data-assistant-toggle]').addEventListener('click',()=>{const sheet=root.querySelector('.assistant-sheet'); sheet.hidden=!sheet.hidden; root.classList.toggle('open',!sheet.hidden); root.querySelector('[data-assistant-toggle]').setAttribute('aria-expanded',String(!sheet.hidden)); if(!sheet.hidden) refresh();});
  root.addEventListener('click',e=>{const b=e.target.closest('[data-assistant-action]'); if(!b||!question)return; const a=makeOfflineAssistant(question,selected,attempted); root.querySelector('[data-assistant-output]').textContent=a[b.dataset.assistantAction]||'';});
}
document.addEventListener('vektor:question',e=>{question=e.detail?.question||null; selected=null; attempted=false; exam=Boolean(e.detail?.exam); render();});
document.addEventListener('vektor:answer',e=>{selected=e.detail?.selected ?? null; attempted=true; exam=Boolean(e.detail?.exam); refresh();});
