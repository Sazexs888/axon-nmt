// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {STORE_KEY, defaultState} from './app_state.js';
import {replayAttempts} from './model.js';
import {$, $$} from './dom.js';
import {initializeAttemptHistory} from './attempt_store.js';
import {applyAppearance, renderProfile} from './appearance.js';
import {TEXTURES} from './visual_textures.js';

export function createStorageAndPreferences(ctx) {
  function setupStateChannel() {
    if (typeof BroadcastChannel !== 'function') return;
    ctx.stateChannel = new BroadcastChannel('vektor');
    ctx.stateChannel.onmessage = async () => {
      try {
        const saved = JSON.parse(ctx.storageGet(STORE_KEY) || 'null');
        if (!saved) return;
        ctx.state = ctx.repairState({...defaultState(), ...saved});
        const indexedAttempts = ctx.attemptStore ? await ctx.attemptStore.getAll().catch(() => []) : [];
        ctx.state.attempts = [...new Map([...ctx.state.attempts, ...indexedAttempts].map(row => [row.id, row])).values()]
          .sort((a, b) => Number(b.timestamp || 0) - Number(a.timestamp || 0));
        ctx.state.mastery = replayAttempts(ctx.state.attempts, ctx.bkt);
        ctx.recommendationEvents = ctx.attemptStore?.getRecommendationEvents ? await ctx.attemptStore.getRecommendationEvents().catch(() => ctx.recommendationEvents) : ctx.recommendationEvents;
        $('#participant-code').value = ctx.state.participantId;
        ctx.renderPilotStatus(); applyPreferences(); ctx.updateDashboard(); ctx.renderTopics(); ctx.renderCards(); ctx.renderErrorLog(); ctx.renderDiagnosticCenter();
      } catch (error) { console.warn('Не вдалося оновити стан з іншої вкладки', error); }
    };
    window.addEventListener('storage', event => { if (event.key === STORE_KEY) ctx.stateChannel?.postMessage({type: 'state'}); });
  }

  async function initializeAttemptStorage() {
    const result = await initializeAttemptHistory({
      localAttempts: [...ctx.state.attempts], participantId: ctx.state.participantId,
      pendingAttempts: () => ctx.pendingAttemptWrites.splice(0),
    });
    ctx.attemptStore = result.store; ctx.attemptStorageMode = result.mode; ctx.state.attempts = result.attempts;
    if (ctx.attemptStore?.getRecommendationEvents) ctx.recommendationEvents = await ctx.attemptStore.getRecommendationEvents().catch(() => []);
    ctx.attemptStorageReady = true;
    void ctx.backfillPilotCloud();
    if (result.warning) console.warn('IndexedDB недоступна; історія обмежена локальним сховищем', result.warning);
    ctx.saveState();
    renderAttemptStorageStatus();
  }

  function renderAttemptStorageStatus() {
    const el = $('#attempt-storage-status');
    if (!el) return;
    const full = ctx.attemptStorageMode === 'indexeddb';
    const starting = ctx.attemptStorageMode === 'starting';
    el.textContent = starting ? 'Перевіряємо локальне сховище…' : full
      ? `Повна історія зберігається на цьому пристрої · ${ctx.state.attempts.length} спроб.`
      : 'Повне сховище недоступне. У цьому браузері зберігаються лише останні 200 спроб.';
    el.classList.toggle('storage-warning', !full && !starting);
  }

  // ---------- preferences ----------
  function applyPreferences() {
    const palette = applyAppearance(ctx.state);
    document.documentElement.dataset.reduceMotion = String(Boolean(ctx.state.reduceMotion));
    document.body.dataset.backgroundMotion = ctx.state.profile.visualMotion === 'aurora' && !ctx.motionIsReduced() ? 'aurora' : 'calm';
    const petWidget = document.querySelector('[data-pet-widget]'); if (petWidget) { const petCharacter = ctx.state.profile.petCharacter || 'atomik'; petWidget.dataset.petCharacter = petCharacter; petWidget.style.opacity = String(Math.max(0.4, Math.min(1, Number(ctx.state.profile.petOpacity ?? 1)))); document.dispatchEvent(new CustomEvent('vektor:pet-settings', {detail: {enabled: ctx.state.profile.petEnabled !== false, scale: Math.max(2, Math.min(4, Number(ctx.state.profile.petScale) || 3)), opacity: Number(ctx.state.profile.petOpacity ?? 1), style: ctx.state.profile.petStyle || 'hd', rememberPosition: ctx.state.profile.petRememberPosition !== false}})); document.dispatchEvent(new CustomEvent('vektor:pet-character', {detail: {id: petCharacter}})); }
    const textureId = ctx.state.profile.texture || 'none';
    document.body.dataset.texture = textureId;
    const textureIntensity = Math.max(0, Math.min(1, Number(ctx.state.profile.textureIntensity ?? 0.04) * 8));
    const textureColor = getComputedStyle(document.body).getPropertyValue('--accent').trim() || '#64748b';
    document.documentElement.style.setProperty('--texture-image', TEXTURES[textureId]?.css(textureColor, textureIntensity) || 'none');
    document.documentElement.style.setProperty('--texture-opacity', String(Number(ctx.state.profile.textureIntensity ?? 0.04)));
    $('#background-texture').value = ctx.state.profile.texture || 'none';
    $('#texture-intensity').value = String(Math.round(Number(ctx.state.profile.textureIntensity ?? 0.04) * 100));
    $('#background-motion').value = ctx.state.profile.visualMotion === 'aurora' ? 'aurora' : 'calm';
    $('#background-motion').disabled = ctx.motionIsReduced();
    $('#sound-setting').setAttribute('aria-checked', String(ctx.state.sound));
    $('#motion-setting').setAttribute('aria-checked', String(ctx.state.reduceMotion));
    $$('[data-theme-choice]').forEach(b => { const on = b.dataset.themeChoice === palette; b.classList.toggle('selected', on); b.setAttribute('aria-pressed', String(on)); });
    $$('.color-dot[data-accent]').forEach(b => { const on = b.dataset.accent === ctx.state.accent && !ctx.state.profile.customAccent; b.classList.toggle('active', on); b.setAttribute('aria-pressed', String(on)); });
    const customAccent = $('#custom-accent'); if (customAccent) customAccent.value = /^#[0-9a-f]{6}$/i.test(ctx.state.profile.customAccent || '') ? ctx.state.profile.customAccent : '#9a81ff';
    const rgbHex = /^#[0-9a-f]{6}$/i.test(ctx.state.profile.customAccent || '') ? ctx.state.profile.customAccent : '#9a81ff';
    const rgb = [1,3,5].map(i => parseInt(rgbHex.slice(i,i+2),16));
    ['r','g','b'].forEach((key,i) => { const slider=$(`#accent-${key}`), output=$(`#accent-${key}-value`); if(slider) slider.value=String(rgb[i]); if(output) { output.value=String(rgb[i]); output.textContent=String(rgb[i]); } });
    const hexOutput=$('#accent-hex-value'); if(hexOutput) hexOutput.textContent=rgbHex.toLowerCase();
    $('#daily-goal').value = String(ctx.state.dailyGoal);
    $('#feedback-sound-style').value = ctx.state.soundStyle || 'soft';
    $('#sound-toggle').style.color = ctx.state.sound ? 'var(--accent)' : '';
    $('#sound-toggle').setAttribute('aria-pressed', String(ctx.state.sound));
    renderProfile(ctx.state);
  }

  function scheduleTimedThemeRefresh() {
    clearTimeout(ctx.timedThemeRefresh); ctx.timedThemeRefresh = null;
    if (ctx.state.themeMode !== 'time') return;
    const now=new Date(),next=new Date(now); next.setMinutes(0,0,0); next.setHours(next.getHours()+1);
    ctx.timedThemeRefresh=setTimeout(()=>{applyPreferences();scheduleTimedThemeRefresh();},Math.max(1000,next.getTime()-now.getTime()));
  }

  return {setupStateChannel, initializeAttemptStorage, renderAttemptStorageStatus, applyPreferences, scheduleTimedThemeRefresh};
}
