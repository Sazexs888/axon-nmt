// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {$, escapeHTML, showToast, $$} from './dom.js';

export function createOnboarding(ctx) {
  function showLoadError(message) {
    $('#question-prompt').textContent = 'Матеріали не завантажилися.';
    $('#recommendation-list').innerHTML = `<div class="empty-copy">${escapeHTML(message)}</div>`;
    showToast(message);
  }

  function renderOnboardingStep(step = ctx.onboardingStep) {
    ctx.onboardingStep = Math.max(0, Math.min(ctx.ONBOARDING_STEPS.length - 1, step));
    const row = ctx.ONBOARDING_STEPS[ctx.onboardingStep];
    $('#first-run-step').textContent = `Крок ${ctx.onboardingStep + 1} з ${ctx.ONBOARDING_STEPS.length}`;
    const brand = $('#first-run-brand'); if (brand) brand.hidden = ctx.onboardingStep !== 0;
    $('#first-run-title').textContent = row.title;
    $('#first-run-copy').textContent = row.copy;
    const last = ctx.onboardingStep === ctx.ONBOARDING_STEPS.length - 1;
    $('#onboarding-preferences').hidden = !last;
    if (last) {
      $('#onboarding-exam-date').value = ctx.state.planner.examDate || '';
      $('#onboarding-target-score').value = ctx.state.planner.targetScore || '';
      $$('[data-onboarding-subject]').forEach(input => { input.checked = (ctx.state.selectedSubjects || []).includes(input.dataset.onboardingSubject); });
    }
    $('#onboarding-next').hidden = last;
    // A way back to re-read the previous step (there was only «Далі» or «Пропустити»).
    if ($('#onboarding-back')) $('#onboarding-back').hidden = ctx.onboardingStep === 0;
    $('#onboarding-to-placement').hidden = !last;
    $('#onboarding-to-subjects').hidden = !last;
    showOnboardingError('');
    // Enter continues the tour instead of skipping it: focus the primary action.
    requestAnimationFrame(() => (last ? $('#onboarding-to-placement') : $('#onboarding-next'))?.focus({preventScroll: true}));
  }

  function showOnboardingError(message, field = null) {
    // Mark and focus the field that needs fixing; the message alone sat below the fold on phones.
    ['#onboarding-exam-date', '#onboarding-target-score'].forEach(id => $(id)?.removeAttribute('aria-invalid'));
    if (field) { field.setAttribute('aria-invalid', 'true'); field.setAttribute('aria-describedby', 'onboarding-error'); }
    let box = $('#onboarding-error');
    if (!box && message) {
      box = document.createElement('p');
      box.id = 'onboarding-error'; box.className = 'form-error'; box.setAttribute('role', 'alert');
      $('#onboarding-preferences')?.append(box);
    }
    if (box) { box.textContent = message; box.hidden = !message; }
    if (message) (field || box)?.focus?.({preventScroll: false});
  }

  function onboardingProblem() {
    if (!$$('[data-onboarding-subject]:checked').length) return {message: 'Обери хоча б один предмет.', field: $('[data-onboarding-subject]')};
    const date = $('#onboarding-exam-date')?.value || '';
    if (date && date < ctx.localDayKey()) return {message: 'Дата НМТ уже минула — вкажи майбутню дату або залиш поле порожнім.', field: $('#onboarding-exam-date')};
    const raw = $('#onboarding-target-score')?.value || '';
    const score = Number(raw);
    if (raw && !(Number.isInteger(score) && score >= 100 && score <= 200)) return {message: 'Ціль — ціле число від 100 до 200.', field: $('#onboarding-target-score')};
    return null;
  }

  function completeOnboarding(page = 'home', {skip = false} = {}) {
    if (!skip) {
      const problem = onboardingProblem();
      if (problem) { showOnboardingError(problem.message, problem.field); return; }
      ctx.state.selectedSubjects = $$('[data-onboarding-subject]:checked').map(input => input.dataset.onboardingSubject);
      const selectedDate = $('#onboarding-exam-date')?.value || '';
      if (selectedDate) ctx.state.planner.examDate = selectedDate;
      const raw = $('#onboarding-target-score')?.value || '';
      ctx.state.planner.targetScore = raw ? Number(raw) : null;
    }
    ctx.state.onboardingDone = true;
    ctx.saveState();
    $('#first-run-dialog').close();
    document.body.classList.remove('onboarding-open');
    if (page === 'subjects' && ctx.state.selectedSubjects.length === 1) { void ctx.openSubjectHub(ctx.state.selectedSubjects[0]); return; }
    if (page) ctx.navigate(page);
  }

  return {showLoadError, renderOnboardingStep, showOnboardingError, onboardingProblem, completeOnboarding};
}
