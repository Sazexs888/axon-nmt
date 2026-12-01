// Progress backup: collect the full local progress and restore it with confirmation and rollback.
// Moved out of app_events_study.js (task 68) so the file backup and the encrypted account vault share
// one tested restore path. Behaviour of the file backup is unchanged.
import {showToast} from './dom.js';
import {makeBackup, parseBackupText, validateBackup, makeParticipantId, replayAttempts, DEFAULT_RECOMMENDER} from './model.js';
import {STORE_KEY, defaultState} from './app_state.js';

export function createBackupFlow(ctx) {
  /** Full progress (all stored attempts and own recommendation events) as a backup object. */
  async function collectBackup() {
    const attempts = ctx.attemptStore ? await ctx.attemptStore.getAll().catch(() => ctx.state.attempts) : ctx.state.attempts;
    const events = ctx.attemptStore?.getRecommendationEvents ? await ctx.attemptStore.getRecommendationEvents().catch(() => ctx.recommendationEvents) : ctx.recommendationEvents;
    const participantId = ctx.state.pilot?.enabled ? ctx.state.pilot.code : ctx.state.participantId;
    const ownEvents = events.filter(event => event.participantId === participantId);
    return makeBackup({...ctx.state, attempts, recommendationEvents: ownEvents});
  }

  /**
   * Replace local progress with a backup (JSON text or object) after the learner confirms.
   * Any failure rolls back IndexedDB and localStorage. Returns true when progress was replaced.
   */
  async function restoreBackup(source, confirmText = 'Замінити поточний локальний прогрес даними з резервної копії?') {
    let previousAttempts = null, previousEvents = null, previousState = ctx.state;
    const previousRawState = ctx.storageGet(STORE_KEY);
    try {
      const result = typeof source === 'string' ? parseBackupText(source) : validateBackup(source);
      if (!result.ok) throw new Error(result.reason);
      if (!await ctx.askConfirm(confirmText, {ok: 'Замінити', danger: true})) return false;
      const restored = ctx.repairState({...defaultState(), ...result.state});
      restored.planner.focusTopics = restored.planner.focusTopics.filter(id => ctx.topicById(id));
      const wasPilotBackup = Boolean(restored.pilot.enabled);
      if (wasPilotBackup) {
        restored.pilot = {...defaultState().pilot};
        restored.participantId = makeParticipantId();
        restored.recommenderVariant = DEFAULT_RECOMMENDER;
      }
      const importedAttempts = restored.attempts.map(a => ({...a, participantId: a.participantId || restored.participantId}));
      previousAttempts = ctx.attemptStore ? await ctx.attemptStore.getAll().catch(() => []) : [...ctx.state.attempts];
      previousEvents = ctx.attemptStore?.getRecommendationEvents ? await ctx.attemptStore.getRecommendationEvents().catch(() => [...ctx.recommendationEvents]) : [...ctx.recommendationEvents];
      if (ctx.attemptStore) await ctx.attemptStore.replaceAll(importedAttempts);
      else restored.attempts = importedAttempts.slice(0, 200);
      const importedEvents = Array.isArray(result.state.recommendationEvents) ? result.state.recommendationEvents.filter(row => row && typeof row === 'object') : [];
      if (ctx.attemptStore?.clearRecommendationEvents) {
        await ctx.attemptStore.clearRecommendationEvents();
        for (const event of importedEvents) await ctx.attemptStore.putRecommendationEvent(event);
      }
      ctx.recommendationEvents = importedEvents;
      ctx.stateStore.markHealthy();
      restored.mastery = replayAttempts(restored.attempts, ctx.bkt);
      ctx.state = restored;
      if (!ctx.saveState()) throw new Error('Не вдалося атомарно записати резервну копію.');
      ctx.applyPreferences(); ctx.renderAttemptStorageStatus(); ctx.renderPilotStatus(); ctx.updateDashboard(); ctx.renderTopics(); ctx.renderCards(); ctx.renderErrorLog(); ctx.renderDiagnosticCenter(); showToast(wasPilotBackup ? 'Копію відновлено. Пілот вимкнено; для участі потрібна нова згода.' : 'Прогрес відновлено.');
      return true;
    } catch (error) {
      // Restore IndexedDB if localStorage failed after it was replaced.
      try {
        if (previousAttempts && ctx.attemptStore) await ctx.attemptStore.replaceAll(previousAttempts);
        if (previousEvents && ctx.attemptStore?.clearRecommendationEvents) {
          await ctx.attemptStore.clearRecommendationEvents();
          for (const event of previousEvents) await ctx.attemptStore.putRecommendationEvent(event);
        }
      } catch (rollbackError) { console.error('Не вдалося відкотити імпорт резервної копії', rollbackError); }
      ctx.state = previousState;
      ctx.recommendationEvents = previousEvents || ctx.recommendationEvents;
      try {
        if (previousRawState == null) localStorage.removeItem(STORE_KEY);
        else localStorage.setItem(STORE_KEY, previousRawState);
        ctx.stateStore.markHealthy();
      } catch (restoreError) { console.error('Не вдалося відновити локальний стан після імпорту', restoreError); }
      showToast(error.message || 'Не вдалося прочитати цей файл.');
      return false;
    }
  }

  return {collectBackup, restoreBackup};
}
