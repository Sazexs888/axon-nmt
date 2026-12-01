// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {isPilotSubjectInScope, pilotAttemptRow, pilotEventInScope, pilotEventRow, shouldRecordRecommendation, pilotVariant, makePilotExport} from './pilot.js';
import {$, showToast, escapeHTML} from './dom.js';
import {APP_VERSION} from './app_state.js';
import {describeCloudStatus} from './pilot_cloud.js';
import {countUk, FORMS} from './model.js';
import {SUS_ITEMS, susScore} from './pilot_sus.js';

export function createPilotUi(ctx) {
  function schedulePilotFlush(delay = 3000) {
    if (!ctx.pilotCloud.enabled || !ctx.state.pilot?.enabled) return;
    clearTimeout(ctx.pilotFlushTimer);
    ctx.pilotFlushTimer = setTimeout(() => { void ctx.pilotCloud.flush().then(() => renderPilotStatus()); }, delay);
  }

  function queuePilotAttempt(attempt) {
    if (!ctx.pilotCloud.enabled || !ctx.state.pilot?.enabled || !isPilotSubjectInScope(attempt.subject)) return;
    if (ctx.pilotCloud.enqueue('pilot_attempts', {id: attempt.id, participant_code: ctx.state.pilot.code, payload: pilotAttemptRow(attempt, ctx.state.pilot.code)})) schedulePilotFlush();
  }

  async function backfillPilotCloud() {
    if (!ctx.pilotCloud.enabled || !ctx.state.pilot?.enabled) return;
    const flag = `vektor-pilot-cloud-backfill-${ctx.state.pilot.code}`;
    try { if (localStorage.getItem(flag)) { schedulePilotFlush(500); return; } } catch { /* storage disabled */ }
    const all = ctx.attemptStore ? await ctx.attemptStore.getAll().catch(() => ctx.state.attempts) : ctx.state.attempts;
    all.filter(row => row.participantId === ctx.state.pilot.code).forEach(queuePilotAttempt);
    try { localStorage.setItem(flag, new Date().toISOString()); } catch { /* storage disabled */ }
    schedulePilotFlush(500);
  }

  function recordRecommendationEvent(event) {
    if (!ctx.state.pilot?.enabled || !ctx.attemptStore?.putRecommendationEvent) return;
    const row = {id: `r${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`, participantId: ctx.state.pilot.code, timestamp: Date.now(), variant: ctx.state.recommenderVariant, contentVersion: ctx.content.content_version || 'unknown', ...event};
    ctx.recommendationEvents.unshift(row);
    if (ctx.pilotCloud.enabled && pilotEventInScope(row) && ctx.pilotCloud.enqueue('pilot_events', {id: row.id, participant_code: ctx.state.pilot.code, payload: pilotEventRow(row)})) schedulePilotFlush();
    void ctx.attemptStore.putRecommendationEvent(row).catch(error => console.warn('Не вдалося зберегти подію рекомендації', error));
  }

  function maybeRecordRecommendationShown(topicIds, element) {
    if (!ctx.state.pilot?.enabled || !ctx.attemptStore || !element || typeof IntersectionObserver !== 'function') return;
    const now = Date.now();
    if (!shouldRecordRecommendation(ctx.recommendationEvents, topicIds, now)) return;
    const oldObserver = ctx.recommendationObservers.get(element);
    oldObserver?.observer.disconnect(); clearTimeout(oldObserver?.timer);
    const record = {observer: null, timer: null};
    const observer = new IntersectionObserver(entries => {
      const entry = entries[0];
      const visible = entry?.isIntersecting && entry.intersectionRatio >= 0.5 && document.visibilityState === 'visible';
      if (!visible) { clearTimeout(record.timer); record.timer = null; return; }
      if (record.timer) return;
      record.timer = setTimeout(() => {
        observer.disconnect();
        if (element.isConnected && $('#page-home').classList.contains('active') && document.visibilityState === 'visible') {
          recordRecommendationEvent({action: 'shown', shownTopicIds: [...topicIds]});
        }
      }, 1000);
    }, {threshold: [0.5]});
    record.observer = observer;
    ctx.recommendationObservers.set(element, record);
    observer.observe(element);
  }

  async function saveTextFile(text, filename, type, okMessage) {
    if (ctx.inEmbeddedFrame) {
      try {
        await navigator.clipboard.writeText(text);
        showToast(`У вбудованому вікні браузер не дає завантажити файл, тому вміст «${filename}» скопійовано в буфер обміну. Встав його в нотатку або відкрий AXON у звичайній вкладці.`);
      } catch {
        showToast('У вбудованому вікні браузер блокує завантаження файлів. Відкрий AXON у звичайній вкладці, щоб зберегти копію.');
      }
      return false;
    }
    const blob = new Blob([type.startsWith('text/csv') ? '\uFEFF' + text : text], {type});
    const url = URL.createObjectURL(blob); const link = document.createElement('a');
    link.href = url; link.download = filename; link.click(); URL.revokeObjectURL(url);
    if (okMessage) showToast(okMessage);
    return true;
  }

  async function exportPilotFile() {
    const allAttempts = ctx.attemptStore ? await ctx.attemptStore.getAll().catch(() => ctx.state.attempts) : ctx.state.attempts;
    const attempts = allAttempts.filter(row => row.participantId === ctx.state.pilot.code && isPilotSubjectInScope(row.subject));
    const allEvents = ctx.attemptStore ? await ctx.attemptStore.getRecommendationEvents().catch(() => ctx.recommendationEvents) : ctx.recommendationEvents;
    ctx.recommendationEvents = allEvents;
    const participantEvents = allEvents.filter(row => row.participantId === ctx.state.pilot.code
      && (!row.topicId || String(row.topicId).startsWith('math.'))
      && (row.shownTopicIds || []).every(id => String(id).startsWith('math.')));
    const exportedAt = new Date().toISOString();
    // The assignment is deterministic from the participant code.  Do not trust
    // a possibly stale/imported UI preference when exporting a pilot record.
    const assignedVariant = pilotVariant(ctx.state.pilot.code);
    const bundle = makePilotExport({participantId: ctx.state.pilot.code, exportedAt, contentVersion: ctx.content.content_version || 'unknown', bktVersion: ctx.bkt.version, variant: assignedVariant, attempts, recommendationEvents: participantEvents, consentAt: ctx.state.pilot.consentedAt, pilotStartedAt: ctx.state.pilot.startedAt, appVersion: APP_VERSION, sus: ctx.state.pilot.sus || null});
    const saved = await saveTextFile(JSON.stringify(bundle, null, 2), `vektor-pilot-${ctx.state.pilot.code}-${exportedAt.slice(0, 10)}.json`, 'application/json', ctx.pilotCloud.enabled ? 'Файл пілоту завантажено на цей пристрій.' : 'Файл пілоту завантажено на цей пристрій. Дані нікуди не надсилались.');
    if (saved) { ctx.state.pilot.lastExportAt = exportedAt; ctx.saveState(); renderPilotStatus(); }
  }

  function renderPilotStatus() {
    const target = $('#pilot-status');
    if (!target) return;
    const hasArchivedPilot = !ctx.state.pilot?.enabled && Boolean(ctx.state.pilot?.code) && ctx.state.attempts.some(attempt => attempt.participantId === ctx.state.pilot.code);
    $('#export-pilot').hidden = !ctx.state.pilot?.enabled && !hasArchivedPilot;
    $('#export-pilot').textContent = ctx.state.pilot?.enabled ? 'Завантажити дані для дослідження' : 'Завантажити мої дані пілоту';
    $('#leave-pilot').hidden = !ctx.state.pilot?.enabled;
    $('#start-pilot').hidden = !!ctx.state.pilot?.enabled;
    if (!ctx.state.pilot?.enabled) { target.textContent = 'Режим пілоту вимкнено.'; return; }
    const started = Date.parse(ctx.state.pilot.startedAt || '') || Date.now();
    const days = Math.max(1, Math.floor((Date.now() - started) / 86400000) + 1);
    const last = ctx.state.pilot.lastExportAt ? new Date(ctx.state.pilot.lastExportAt).toLocaleDateString('uk-UA') : 'ще не завантажували';
    const count = ctx.state.attempts.filter(attempt => attempt.participantId === ctx.state.pilot.code).length;
    const where = describeCloudStatus(ctx.pilotCloud.status());
    const sus = ctx.state.pilot.sus ? ` Анкету зручності пройдено.` : count >= 20 ? ' Анкета зручності чекає на тебе — 2 хвилини.' : '';
    target.textContent = `Код ${ctx.state.pilot.code} · пілот лише з математики · день ${days} · ${countUk(count, FORMS.answer)} · останній експорт: ${last}. ${where}${sus}`;
    const susButton = $('#pilot-sus-open'); if (susButton) susButton.hidden = !ctx.state.pilot.enabled || Boolean(ctx.state.pilot.sus);
  }

  function applyPilotCloudCopy() {
    if (!ctx.pilotCloud.enabled) return;
    const note = $('#pilot-storage-note');
    if (note) note.textContent = 'Відповіді автоматично надсилаються в захищену базу дослідження лише під твоїм кодом; без інтернету вони чекають на пристрої. Читати їх може лише дослідник у закритій панелі бази.';
    const panel = $('#pilot-panel-note');
    if (panel) panel.textContent = 'Участь добровільна. Відповіді з математики надсилаються в базу дослідження під анонімним кодом.';
  }

  function setupSusDialog() {
    applyPilotCloudCopy();
    const dialog = $('#pilot-sus'); const list = $('#pilot-sus-items'); const open = $('#pilot-sus-open');
    if (!dialog || !list || !open) return;
    const scale = ['зовсім не згоден(на)', 'не згоден(на)', 'важко сказати', 'згоден(на)', 'цілком згоден(на)'];
    list.innerHTML = SUS_ITEMS.map((text, i) => `<fieldset class="sus-item"><legend>${i + 1}. ${escapeHTML(text)}</legend><div class="sus-scale">${scale.map((label, v) => `<label><input type="radio" name="sus-${i}" value="${v + 1}"><span>${v + 1}</span><small>${label}</small></label>`).join('')}</div></fieldset>`).join('');
    open.addEventListener('click', () => { $('#pilot-sus-error').textContent = ''; dialog.showModal(); });
    list.addEventListener('change', () => { $('#pilot-sus-error').textContent = ''; });
    $('#pilot-sus-cancel').addEventListener('click', () => dialog.close());
    $('#pilot-sus-submit').addEventListener('click', () => {
      const answers = SUS_ITEMS.map((_, i) => Number(dialog.querySelector(`input[name="sus-${i}"]:checked`)?.value || 0));
      const score = susScore(answers);
      if (score === null) { $('#pilot-sus-error').textContent = `Дай відповідь на всі 10 тверджень (бракує: ${answers.filter(a => !a).length}).`; return; }
      const at = new Date().toISOString();
      ctx.state.pilot.sus = {answers, score, at}; ctx.saveState();
      if (ctx.pilotCloud.enabled && ctx.state.pilot?.enabled) { ctx.pilotCloud.enqueue('pilot_surveys', {id: `sus-${ctx.state.pilot.code}-${Date.parse(at).toString(36)}`, participant_code: ctx.state.pilot.code, payload: {instrument: 'SUS', answers, score, at}}); schedulePilotFlush(0); }
      dialog.close(); renderPilotStatus(); showToast('Дякуємо! Анкету збережено.');
    });
  }

  return {schedulePilotFlush, queuePilotAttempt, backfillPilotCloud, recordRecommendationEvent, maybeRecordRecommendationShown, saveTextFile, exportPilotFile, renderPilotStatus, applyPilotCloudCopy, setupSusDialog};
}
