// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {showToast, $, $$} from './dom.js';
import {defaultState, APP_VERSION} from './app_state.js';
import {renderProfile} from './appearance.js';
import {TEXTURES} from './visual_textures.js';
import {withFutureParticipantCode, attemptsToCsv, makeParticipantId, DEFAULT_RECOMMENDER} from './model.js';
import {validPilotCode, pilotVariant} from './pilot.js';
import {createAccountUi} from './app_account.js';
import {createEmailAuthUi} from './email_auth.js';
import {bindCustomMediaControls} from './media_prefs.js';

export function createSettingsEvents(ctx) {
  function bindEventsC() {
    const toggleSound = () => { ctx.state.sound = !ctx.state.sound; ctx.saveState(); ctx.applyPreferences(); showToast(ctx.state.sound ? 'Звук увімкнено' : 'Звук вимкнено'); };
    $('#sound-toggle').addEventListener('click', toggleSound);
    $('#sound-setting').addEventListener('click', toggleSound);
    $$('[data-theme-choice]').forEach(b => b.addEventListener('click', () => { ctx.state.theme = b.dataset.themeChoice; ctx.state.themeMode = 'manual'; $('#theme-mode').value = 'manual'; ctx.saveState(); ctx.applyPreferences(); }));
    $('#theme-mode').addEventListener('change', e => { ctx.state.themeMode = ['manual','system','time'].includes(e.target.value) ? e.target.value : 'manual'; ctx.saveState(); ctx.applyPreferences(); ctx.scheduleTimedThemeRefresh(); });
    $$('.color-dot[data-accent]').forEach(b => b.addEventListener('click', () => { ctx.state.accent = b.dataset.accent; ctx.saveState(); ctx.applyPreferences(); }));
    $('#exam-mode-cancel')?.addEventListener('click', () => $('#exam-mode-dialog')?.close());
    // Cancel, Esc or a backdrop close leave the running session as it was: un-highlight the card that was not started.
    $('#exam-mode-dialog')?.addEventListener('close', () => {
      if (!ctx.pendingExamType) return;
      ctx.pendingExamType = null;
      ctx.setMode(ctx.session.mode === 'exam' ? ctx.session.examType : (ctx.session.mode || 'learn'));
    });
    $$('[data-exam-mode]').forEach(button => button.addEventListener('click', () => {
      if (!ctx.pendingExamType) return;
      const type = ctx.pendingExamType; const studyMode = button.dataset.examMode === 'teacher' ? 'teacher' : 'exam';
      ctx.pendingExamType = null; $('#exam-mode-dialog')?.close(); ctx.setMode(type); ctx.startExam(type, studyMode);
    }));
    $('#custom-accent')?.addEventListener('input', e => { const value=e.target.value; if (/^#[0-9a-f]{6}$/i.test(value)) { ctx.state.profile.customAccent=value.toLowerCase(); ctx.saveState(); ctx.applyPreferences(); } });
    $('#reset-custom-accent')?.addEventListener('click', () => { ctx.state.profile.customAccent=''; ctx.saveState(); ctx.applyPreferences(); showToast('Акцент повернено до палітри теми.'); });
    $('#pet-character')?.addEventListener('change', event => { ctx.state.profile.petCharacter = event.target.value; ctx.saveState(); ctx.applyPreferences(); document.dispatchEvent(new CustomEvent('vektor:pet-character', {detail: {id: event.target.value}})); showToast('Персонажа помічника змінено.'); });
    const petSettingChange = () => { ctx.state.profile.petEnabled = Boolean($('#pet-enabled')?.checked); ctx.state.profile.petScale = Number($('#pet-scale')?.value) || 3; ctx.state.profile.petOpacity = (Number($('#pet-opacity')?.value) || 100) / 100; ctx.state.profile.petStyle = $('#pet-style')?.value === 'pixel' ? 'pixel' : 'hd'; ctx.state.profile.petRememberPosition = Boolean($('#pet-remember-position')?.checked); ctx.saveState(); ctx.applyPreferences(); };
    ['#pet-enabled','#pet-scale','#pet-opacity','#pet-style','#pet-remember-position'].forEach(sel => $(sel)?.addEventListener('change', petSettingChange));
    document.addEventListener('vektor:pet-disable', () => { ctx.state.profile.petEnabled = false; ctx.saveState(); ctx.applyPreferences(); showToast('Помічника сховано. Увімкнути назад можна в Налаштуваннях → Помічник.'); });
    $('#pet-reset-settings')?.addEventListener('click', () => { ctx.state.profile.petEnabled = true; ctx.state.profile.petCharacter = 'atomik'; ctx.state.profile.petScale = 3; ctx.state.profile.petOpacity = 1; ctx.state.profile.petStyle = 'hd'; ctx.state.profile.petRememberPosition = true; ctx.saveState(); ctx.applyPreferences(); document.dispatchEvent(new CustomEvent('vektor:pet-character', {detail: {id: 'atomik'}})); showToast('Налаштування помічника скинуто.'); });
    $('#pet-reset-position')?.addEventListener('click', () => { document.dispatchEvent(new CustomEvent('vektor:pet-reset-position')); const pet=document.querySelector('[data-pet-widget]'); if (pet) pet.dataset.petPosition='right'; showToast('Помічника повернуто в куток.'); });
    const customThemeSnapshot = name => ({name: name.trim().slice(0,24), theme: ctx.state.theme, themeMode: 'manual', accent: ctx.state.accent, customAccent: ctx.state.profile.customAccent || '', texture: ctx.state.profile.texture || 'none', textureIntensity: Number(ctx.state.profile.textureIntensity) || 0.04});
    $('#save-custom-theme')?.addEventListener('click', () => {
      const name = $('#custom-theme-name')?.value?.trim();
      if (!name) { showToast('Дай темі коротку назву.'); return; }
      const themes = Array.isArray(ctx.state.profile.customThemes) ? ctx.state.profile.customThemes : [];
      const item = customThemeSnapshot(name);
      const existing = themes.findIndex(row => row.name.toLocaleLowerCase('uk') === name.toLocaleLowerCase('uk'));
      if (existing >= 0) themes[existing] = item; else themes.push(item);
      ctx.state.profile.customThemes = themes.slice(-10); ctx.saveState(); ctx.applyPreferences();
      $('#custom-theme-name').value = ''; showToast('Тему збережено на цьому пристрої.');
    });
    $('#custom-theme-select')?.addEventListener('change', event => {
      const item = ctx.state.profile.customThemes?.[Number(event.target.value)];
      if (!item) return;
      ctx.state.theme = item.theme; ctx.state.themeMode = 'manual'; ctx.state.accent = item.accent || 'violet'; ctx.state.profile.customAccent = item.customAccent || ''; ctx.state.profile.texture = item.texture || 'none'; ctx.state.profile.textureIntensity = Number(item.textureIntensity) || 0.04;
      ctx.saveState(); ctx.applyPreferences(); showToast(`Тему «${item.name}» застосовано.`);
    });
    $('#delete-custom-theme')?.addEventListener('click', () => {
      const select = $('#custom-theme-select'); const index = Number(select?.value);
      if (!Number.isInteger(index) || index < 0 || !Array.isArray(ctx.state.profile.customThemes?.slice())) { showToast('Спочатку обери збережену тему.'); return; }
      ctx.state.profile.customThemes.splice(index,1); ctx.saveState(); ctx.applyPreferences(); showToast('Збережену тему видалено.');
    });
    const updateRgbAccent = () => {
      const values = ['r','g','b'].map(key => Math.max(0,Math.min(255,Number($(`#accent-${key}`)?.value || 0))));
      const hex = `#${values.map(value => value.toString(16).padStart(2,'0')).join('')}`;
      ctx.state.profile.customAccent = hex; ctx.saveState(); ctx.applyPreferences();
    };
    ['r','g','b'].forEach(key => $(`#accent-${key}`)?.addEventListener('input', updateRgbAccent));
    const saveTypography = field => {
      const key = field.dataset.typography;
      if (!key) return;
      const numeric = ['uiScale','uiWeight','readingScale','lineHeight','letterSpacing','columnWidth'].includes(key);
      ctx.state.profile.typography[key] = numeric ? Number(field.value) : field.value;
      ctx.saveState(); ctx.applyPreferences();
      if(key==='uiScale') $('#ui-scale-output').value = `${field.value}%`;
      if(key==='readingScale') $('#reading-scale-output').value = `${field.value}%`;
    };
    $$('[data-typography]').forEach(field => { field.addEventListener('input', () => saveTypography(field)); field.addEventListener('change', () => saveTypography(field)); });
    $('#reset-typography').addEventListener('click', () => { ctx.state.profile.typography = {...defaultState().profile.typography}; ctx.saveState(); ctx.applyPreferences(); showToast('Рекомендовані налаштування читання відновлено.'); });
    $('#ui-style-mode')?.addEventListener('change', e => { ctx.state.profile.uiStyle = ['classic', 'editorial', 'cushion', 'swiss', 'glass'].includes(e.target.value) ? e.target.value : 'classic'; ctx.saveState(); ctx.applyPreferences(); });
    bindCustomMediaControls({showToast, onChange: () => renderProfile(ctx.state)});
    document.querySelector('.settings-gear-link')?.addEventListener('click', () => {
      setTimeout(() => document.getElementById('settings-tab-look')?.click(), 60);
    });
    $('#profile-name').addEventListener('input', e => { ctx.state.profile.name = e.target.value.trim().slice(0,40); ctx.saveState(); renderProfile(ctx.state); });
    $('#profile-class-code')?.addEventListener('input', e => { ctx.state.profile.classCode = e.target.value.trim().slice(0,32); ctx.saveState(); });
    $('#profile-avatar').addEventListener('change', e => { ctx.state.profile.avatarColor = e.target.value; ctx.saveState(); renderProfile(ctx.state); });
    for (const id of ['math','ukrainian','history','english']) $(`#profile-goal-${id}`).addEventListener('change', e => {
      const value = e.target.value ? Number(e.target.value) : null;
      if(value!==null && (!Number.isInteger(value)||value<100||value>200)){e.target.value=ctx.state.planner.targetScores[id]||'';showToast('Ціль має бути цілим числом від 100 до 200.');return;}
      ctx.state.planner.targetScores[id]=value;ctx.saveState();
    });
    $('#profile-exam-date').addEventListener('change', e => {
      const value=e.target.value;
      if(value){const chosen=new Date(`${value}T00:00:00`),today=new Date();today.setHours(0,0,0,0);const limit=new Date(today);limit.setFullYear(limit.getFullYear()+2);if(!Number.isFinite(chosen.getTime())||chosen<today||chosen>limit){e.target.value=ctx.state.planner.examDate||'';showToast('Обери дату від сьогодні до двох років наперед.');return;}}
      ctx.state.planner.examDate=value;ctx.saveState();$('#exam-date').value=value;ctx.renderPlanner();
    });
    $('#profile-minutes-per-day').addEventListener('change', e => {ctx.state.planner.minutesPerDay=Math.max(5,Math.min(180,Number(e.target.value)||20));e.target.value=String(ctx.state.planner.minutesPerDay);ctx.saveState();$('#plan-minutes').value=String(ctx.state.planner.minutesPerDay);ctx.renderPlanner();});
    $('#feedback-sound-style').addEventListener('change', e => { ctx.state.soundStyle = e.target.value === 'classic' ? 'classic' : 'soft'; ctx.saveState(); });
    $('#soundscape-choice').addEventListener('change', async e => { ctx.state.soundscape.kind = e.target.value; ctx.saveState(); if(ctx.ambientSound.getState()!=='off'){ if(e.target.value==='off') await ctx.ambientSound.stop(); else await ctx.ambientSound.start(e.target.value,{volume:ctx.state.soundscape.volume,sleepMinutes:ctx.state.soundscape.sleepMinutes}); } });
    $('#soundscape-volume').addEventListener('input', e => { ctx.state.soundscape.volume = Number(e.target.value)/100; ctx.ambientSound.setVolume(ctx.state.soundscape.volume); ctx.saveState(); });
    $('#soundscape-timer').addEventListener('change', e => { ctx.state.soundscape.sleepMinutes = Number(e.target.value); ctx.saveState(); });
    $('#soundscape-toggle').addEventListener('click', async () => {
      if(ctx.ambientSound.getState()!=='off'){await ctx.ambientSound.stop();showToast('Фоновий звук зупинено.');return;}
      const kind=$('#soundscape-choice').value;
      if(kind==='off'){showToast('Спочатку обери звук.');return;}
      const ok=await ctx.ambientSound.start(kind,{volume:ctx.state.soundscape.volume,sleepMinutes:ctx.state.soundscape.sleepMinutes});
      if(!ok)showToast('Цей браузер не підтримує фонове відтворення звуку.');
    });
    const systemTheme = globalThis.matchMedia?.('(prefers-color-scheme: light)');
    systemTheme?.addEventListener?.('change', () => { if(ctx.state.themeMode==='system') ctx.applyPreferences(); });
    document.addEventListener('visibilitychange', () => {
      document.body.classList.toggle('motion-paused', document.hidden);
      if(ctx.state.themeMode==='time' && !document.hidden) { ctx.applyPreferences(); ctx.scheduleTimedThemeRefresh(); }
    });
    $('#motion-setting').addEventListener('click', () => { ctx.state.reduceMotion = !ctx.state.reduceMotion; ctx.saveState(); ctx.applyPreferences(); });
    $('#background-texture').addEventListener('change', event => { ctx.state.profile.texture = Object.hasOwn(TEXTURES, event.target.value) ? event.target.value : 'none'; ctx.saveState(); ctx.applyPreferences(); });
    $('#texture-intensity').addEventListener('input', event => { ctx.state.profile.textureIntensity = Math.max(0, Math.min(0.12, Number(event.target.value) / 100)); ctx.applyPreferences(); });
    $('#texture-intensity').addEventListener('change', () => ctx.saveState());
    $('#background-motion').addEventListener('change', event => {
      ctx.state.profile.visualMotion = event.target.value === 'aurora' ? 'aurora' : 'calm';
      ctx.saveState(); ctx.applyPreferences();
    });
    $('#daily-goal').addEventListener('change', e => { ctx.state.dailyGoal = Number(e.target.value); ctx.saveState(); ctx.updateDashboard(); showToast('Ціль на день оновлено'); });

    createAccountUi(ctx).bind();
    ctx.emailAuth = createEmailAuthUi(ctx);
    ctx.emailAuth.bind();
  }

  function bindEventsD() {
    $('#save-participant-code').addEventListener('click', async () => {
      const code = $('#participant-code').value.trim();
      if (!/^[A-Za-z0-9_-]{4,64}$/.test(code)) { showToast('Введи код з 4–64 латинських літер, цифр, дефісів або підкреслень.'); return; }
      if (code === ctx.state.participantId) { showToast('Цей код уже використовується.'); return; }
      if (ctx.state.pilot?.enabled) { showToast('Щоб змінити код пілоту, спершу заверши участь.'); return; }
      if (!await ctx.askConfirm('Новий код використовуватиметься лише для майбутніх відповідей. Старі записи залишаться зі старим псевдонімом. Продовжити?', {ok: 'Продовжити'})) return;
      ctx.state = withFutureParticipantCode(ctx.state, code);
      ctx.saveState(); showToast('Код учасника оновлено для історії на цьому пристрої.');
    });
    $('#export-attempts').addEventListener('click', async () => {
      const attempts = ctx.attemptStore ? await ctx.attemptStore.getAll().catch(() => ctx.state.attempts) : ctx.state.attempts;
      await ctx.saveTextFile(attemptsToCsv(attempts, ctx.state.participantId), `vektor-attempts-${new Date().toISOString().slice(0, 10)}.csv`, 'text/csv;charset=utf-8',ctx.attemptStore ? `${attempts.length} спроб експортовано локально.` : 'Експортовано останні доступні спроби.');
    });
    $('#export-pilot').addEventListener('click', ctx.exportPilotFile);
    $('#start-pilot').addEventListener('click', () => {
      ctx.state.pilot.declined = false; ctx.saveState(); $('#pilot-consent-error').textContent = ''; $('#pilot-code').value = '';
      $('#pilot-consent').showModal();
    });
    $('#leave-pilot').addEventListener('click', async () => {
      if (!await ctx.askConfirm('Завершити участь у пілоті? Локальні спроби залишаться на пристрої; перед виходом можна завантажити файл для керівника.', {ok: 'Завершити участь', danger: true})) return;
      ctx.state.pilot.enabled = false; ctx.state.pilot.declined = true; ctx.state.recommenderVariant = DEFAULT_RECOMMENDER; ctx.state.participantId = makeParticipantId(); ctx.saveState();
      $('#participant-code').value = ctx.state.participantId;
      ctx.renderPilotStatus(); ctx.updateDashboard(); showToast('Участь у пілоті завершено. Нові відповіді збережуться окремо.');
    });
    $('#pilot-accept').addEventListener('click', async () => {
      const rawCode = $('#pilot-code').value.trim();
      const code = rawCode.toUpperCase();
      const error = $('#pilot-consent-error');
      if (!$('#pilot-consent-check').checked) { error.textContent = 'Потрібно підтвердити ознайомлення та наявність згоди.'; return; }
      if (/^Р\d{2}$/i.test(rawCode)) { error.textContent = 'Використай латинську літеру P, не кириличну «Р». Наприклад: P07.'; return; }
      if (!validPilotCode(code)) { error.textContent = 'Введи виданий керівником код від P01 до P99.'; return; }
      if (!await ctx.askConfirm(`Твій код ${code}? Перевір, що це саме код, виданий керівником.`, {ok: 'Так, мій код', cancel: 'Змінити'})) return;
      if (!ctx.attemptStore) { error.textContent = 'Для пілоту потрібне повне локальне сховище IndexedDB. На цьому пристрої його немає; користуйся застосунком поза пілотом.'; return; }
      if (ctx.pilotCloud.enabled && await ctx.pilotCloud.checkCode(code) === false) { error.textContent = `Код ${code} не знайдено серед виданих. Перевір його з керівником.`; return; }
      const now = new Date().toISOString();
      ctx.state.pilot = {enabled: true, declined: false, code, startedAt: now, consentedAt: now, lastExportAt: null};
      ctx.state.participantId = code; ctx.state.recommenderVariant = pilotVariant(code); ctx.saveState();
      $('#participant-code').value = code;
      if (ctx.pilotCloud.enabled) {
        ctx.pilotCloud.enqueue('pilot_sessions', {id: `s-${code}-${Date.parse(now).toString(36)}`, participant_code: code, payload: {variant: ctx.state.recommenderVariant, consent_at: now, app_version: APP_VERSION, content_version: ctx.content.content_version || 'unknown', bkt_version: ctx.bkt.version}});
        void ctx.backfillPilotCloud();
      }
      $('#pilot-consent').close(); ctx.renderPilotStatus(); ctx.updateDashboard(); showToast(ctx.pilotCloud.enabled ? 'Пілот увімкнено. Відповіді надсилатимуться в базу дослідження під твоїм кодом.' : 'Пілот увімкнено. Відповіді зберігаються локально.');
    });
    ctx.setupSusDialog();
    $('#pilot-decline').addEventListener('click', () => {
      ctx.state.pilot.declined = true; ctx.saveState(); $('#pilot-consent').close();
      showToast('Пілот не увімкнено. Можеш користуватися застосунком без участі.');
    });
    $('#reset-progress').addEventListener('click', async () => {
      if (!await ctx.askConfirm('Очистити локальний прогрес, журнал помилок і попередні сигнали? Налаштування, план і вибрані предмети залишаться.', {ok: 'Очистити', danger: true})) return;
      await ctx.ambientSound.stop();
      // Reset learning data while preserving preferences and any legacy local files.
      const keep = {theme: ctx.state.theme, themeMode: ctx.state.themeMode, accent: ctx.state.accent, sound: ctx.state.sound, soundStyle: ctx.state.soundStyle, soundscape: {...ctx.state.soundscape, enabled:false}, profile: ctx.state.profile, reduceMotion: ctx.state.reduceMotion, dailyGoal: ctx.state.dailyGoal, onboardingDone: ctx.state.onboardingDone, selectedSubjects: ctx.state.selectedSubjects, planner: {...ctx.state.planner, focusTopics: []}};
      if (ctx.attemptStore) {
        try { await ctx.attemptStore.clear(); }
        catch (error) { showToast('Не вдалося повністю очистити історію. Спробуй ще раз.'); return; }
        try { await ctx.attemptStore.clearRecommendationEvents?.(); } catch { showToast('Спроби очищено, але журнал показів рекомендацій видалити не вдалося.'); return; }
      }
      ctx.recommendationEvents = [];
      ctx.stateStore.markHealthy();
      ctx.state = {...defaultState(), ...keep};
      $('#participant-code').value = ctx.state.participantId;
      ctx.saveState(); ctx.updateDashboard(); ctx.renderTopics(); showToast('Локальний прогрес очищено');
    });
  }

  return {bindEventsC, bindEventsD};
}
