// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {installMathRendering} from './math_render.js';
import {loadApplicationContent} from './content_loader.js';
import {bktParamsFrom, findCycle, replayAttempts} from './model.js';
import {$} from './dom.js';

export function createInit(ctx) {
  // ---------- wiring ----------
  // Event wiring, split into five parts by screen area (task 66, stage 3); registration order is unchanged.
  function bindEvents() { ctx.bindEventsA(); ctx.bindEventsB(); ctx.bindEventsC(); ctx.bindEventsD(); ctx.bindEventsE(); }

  async function init() {
    installMathRendering();
    ctx.state = ctx.loadState();
    try { ctx.applyPreferences(); } catch { /* settings controls missing: ignore */ }
    await ctx.initializeAttemptStorage();
    try {
      ctx.content = await loadApplicationContent({pilot: ctx.pilotRequested || ctx.state.pilot.enabled});
      ctx.attachGeneratedVektor1Cards();
      window.vektorLoadGeminiReference = name => ctx.content.ensureGeminiPack2Reference?.(name);
      if (ctx.pilotRequested || ctx.state.pilot.enabled) document.body.dataset.pilotScope = 'math';
    } catch (error) {
      console.error('Не вдалося завантажити контент', error);
      ctx.showLoadError('Не вдалося відкрити матеріали. Перевір інтернет-з’єднання або відкрий застосунок через вебсервер.');
      return;
    }
    try {
      ctx.bkt = bktParamsFrom(ctx.content);
      const versionLabel = document.getElementById('app-build-version');
      if (versionLabel) versionLabel.textContent = `AXON v1.0 · матеріали ${ctx.content.content_version || 'невідомої версії'}`;
    } catch (error) {
      console.error('Некоректні параметри моделі', error);
      ctx.showLoadError(`Контент пошкоджений: ${error.message}. Перевір data/seed_content.json (python3 scripts/check_content.py).`);
      return;
    }
    ctx.placement = ctx.createPlacement();
    ctx.setupStateChannel();
    const cycle = findCycle(ctx.allTopics());
    if (cycle) console.error('Цикл у графі передумов:', cycle.join(' → '));
    ctx.state.mastery = replayAttempts(ctx.state.attempts, ctx.bkt);
    delete ctx.state.migratedFromV1;
    ctx.saveState();
    bindEvents();
    // A Back press fires both popstate and hashchange for the same URL: render once.
    let routeHandled = '';
    const onRouteEvent = () => {
      if (routeHandled === location.href) return;
      routeHandled = location.href;
      setTimeout(() => { routeHandled = ''; }, 60);
      ctx.applyLocationRoute();
    };
    window.addEventListener('popstate', onRouteEvent);
    window.addEventListener('hashchange', onRouteEvent);
    ctx.applyPreferences();
    ctx.updateDashboard();
    if (ctx.pilotRequested && !ctx.state.pilot.enabled && !ctx.state.pilot.declined) {
      $('#pilot-consent').showModal();
    }
    ctx.renderTopics();
    ctx.renderDiagnosticCenter();
    ctx.setMode('learn');
    ctx.applyLocationRoute();
    document.body.dataset.appReady = 'true';
    // The companion (≈100 KB of sprites) is not needed for the first screen: load it once the app is usable.
    const loadPet = () => import('./assistant/pet.js').catch(error => console.warn('Помічник не завантажився:', error));
    if (globalThis.requestIdleCallback) requestIdleCallback(loadPet, {timeout: 3000}); else setTimeout(loadPet, 1500);
    if (!ctx.pilotRequested && !ctx.state.pilot.enabled && !ctx.state.onboardingDone) {
      ctx.renderOnboardingStep(0);
      document.body.classList.add('onboarding-open');
      $('#first-run-dialog').showModal();
    }
    // A waiting worker is applied only after the learner chooses to reload.
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js', {updateViaCache: 'none'}).then(registration => {
      const banner = $('#update-banner');
      const revealUpdate = () => { if (registration.waiting && navigator.serviceWorker.controller && banner) banner.hidden = false; };
      $('#apply-update')?.addEventListener('click', () => {
        if (!registration.waiting) return;
        navigator.serviceWorker.addEventListener('controllerchange', () => location.reload(), {once: true});
        registration.waiting.postMessage('SKIP_WAITING');
      });
      $('#dismiss-update')?.addEventListener('click', () => { if (banner) banner.hidden = true; });
      registration.addEventListener('updatefound', () => {
        const installing = registration.installing;
        installing?.addEventListener('statechange', () => { if (installing.state === 'installed') revealUpdate(); });
      });
      revealUpdate();
      // A PWA can stay open for days: look for a new version when it comes back to the foreground (at most hourly).
      let lastUpdateCheck = Date.now();
      document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && Date.now() - lastUpdateCheck > 60 * 60 * 1000) { lastUpdateCheck = Date.now(); void registration.update().catch(() => {}); } });
    }).catch(error => console.warn('Service worker не зареєстровано', error));
  }

  return {bindEvents, init};
}
