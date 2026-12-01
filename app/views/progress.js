import {masteryPercent} from '../dom.js';
export function createProgressView({$, getState, getContent, emptyStateMarkup,
  allTopics, getProgressSubject = () => 'all', getMastery, confidenceLabel, percent, escapeHTML, escapeAttr,
  pluralUk, activitySummary, topicById, getSubject}) {
  function renderMastery() {
    const state = getState();
    const list = $('#mastery-list');
    if (!state.attempts.length) {
      list.innerHTML = emptyStateMarkup('Тут з’явиться карта тем', 'Після перших відповідей побачиш, які розділи вже перевірені.', 'Обрати предмет');
      return;
    }
    const selected = getProgressSubject();
    const ordered = allTopics().filter(topic => selected === 'all' || topic.subjectId === selected)
      .sort((a, b) => (getMastery(a).n ? getMastery(a).p : 2) - (getMastery(b).n ? getMastery(b).p : 2));
    const row = topic => {
      const mastery = getMastery(topic);
      const score = mastery.n >= 3 ? `${masteryPercent(mastery.p)}%` : mastery.n ? `${mastery.n} ${pluralUk(mastery.n, ['відповідь', 'відповіді', 'відповідей'])} — ще замало даних` : '—';
      const width = mastery.n >= 3 ? masteryPercent(mastery.p) : 0;
      // 1–2 answers: no bar at all (an empty bar reads as «0 %»); the note takes the bar's place.
      if (mastery.n > 0 && mastery.n < 3) return `<div class="mastery-item"><span>${escapeHTML(topic.title)} <small>· ${escapeHTML(topic.subjectTitle)} · ${confidenceLabel(mastery.n).text}</small></span><small class="mastery-few">${score}</small></div>`;
      return `<div class="mastery-item"><span>${escapeHTML(topic.title)} <small>· ${escapeHTML(topic.subjectTitle)} · ${confidenceLabel(mastery.n).text}</small></span><span class="topic-bar"><i style="width:${width}%"></i></span><small>${score}</small></div>`;
    };
    // Untouched topics are collapsed: on a phone the full list of every topic was several screens long.
    const started = ordered.filter(topic => getMastery(topic).n > 0);
    const untouched = ordered.filter(topic => !getMastery(topic).n);
    list.innerHTML = started.map(row).join('')
      + (untouched.length ? `<details class="mastery-untouched"><summary>Ще не розпочаті теми (${untouched.length})</summary>${untouched.map(row).join('')}</details>` : '');
  }

  function renderActivityAndAchievements() {
    const state = getState();
    const byDay = new Map();
    for (const event of [...state.attempts, ...(state.studyEvents || [])]) {
      const date = new Date(Number(event.timestamp));
      if (!Number.isFinite(date.getTime())) continue;
      const key = `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
      byDay.set(key, (byDay.get(key) || 0) + 1);
    }
    const days = [];
    for (let ago = 83; ago >= 0; ago--) {
      const date = new Date(); date.setHours(0, 0, 0, 0); date.setDate(date.getDate() - ago);
      const count = byDay.get(`${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`) || 0;
      const level = count ? Math.min(4, Math.ceil(count / 3)) : 0;
      days.push(`<span class="heat-cell level-${level}" title="${escapeAttr(date.toLocaleDateString('uk-UA'))}: ${count} відповідей" aria-hidden="true"></span>`);
    }
    $('#activity-heatmap').innerHTML = days.join('');
    const activeDays = [...byDay.values()].filter(count => count > 0).length;
    $('#activity-heatmap').setAttribute('aria-label', `Календар активності за 12 тижнів. ${pluralUk(activeDays, ['Активний день', 'Активні дні', 'Активних днів'])}: ${activeDays}.`);
    const activity = activitySummary(state.attempts, new Date(), state.studyEvents);
    const lessonSubjects = new Set(state.attempts.filter(attempt => attempt.mode === 'lesson').map(attempt => attempt.subject));
    const reviews = Object.values(state.cardSchedule).reduce((total, row) => total + Number(row.reviews || 0), 0);
    const subjects = getContent().subjects;
    const earned = [
      activity.streak >= 7 && 'Тиждень навчання поспіль',
      subjects.every(subject => lessonSubjects.has(subject.id)) && 'Відкрито урок кожного предмета',
      reviews >= 100 && '100 активних повторень карток',
    ].filter(Boolean);
    $('#achievement-list').innerHTML = earned.length
      ? earned.map(label => `<span class="achievement-chip">✦ ${escapeHTML(label)}</span>`).join('')
      : emptyStateMarkup('Відзнаки ще попереду', 'Вони з’являються за навчальні кроки й не впливають на оцінки.', 'Почати навчання');
  }

  function renderHistory() {
    const state = getState();
    const attempts = state.attempts.slice(0, 7);
    $('#attempt-history').innerHTML = attempts.length
      ? attempts.map(attempt => `<div class="attempt-row"><span class="attempt-symbol ${attempt.correct ? 'good' : ''}" aria-hidden="true">${attempt.correct ? '✓' : '↗'}</span><span><b>${escapeHTML(topicById(attempt.topic)?.title || attempt.topic)}</b><small>${escapeHTML(getSubject(attempt.subject)?.title || '')} · ${escapeHTML(attempt.errorType || (attempt.correct ? 'Правильно' : 'Потрібен розбір'))}</small></span><time>${new Date(attempt.timestamp).toLocaleDateString('uk-UA', {day: 'numeric', month: 'short'})}</time></div>`).join('')
      : emptyStateMarkup('Історія поки порожня', 'Перша відповідь збереже тут твій навчальний крок.', 'Обрати предмет');
  }

  function renderExamHistory() {
    const box = $('#exam-history');
    if (!box) return;
    const rows = getState().examHistory || [];
    box.innerHTML = rows.length ? rows.slice().reverse().map(row => {
      const mistakes = (row.errorQuestionIds || []).length, skipped = (row.skippedQuestionIds || []).length;
      const percent = row.maxScore ? Math.round(100 * Number(row.score) / Number(row.maxScore)) : 0;
      const when = new Date(Number(row.finishedAt)).toLocaleString('uk-UA', {day:'numeric', month:'short', hour:'2-digit', minute:'2-digit'});
      const label = mistakes && skipped ? 'Розібрати помилки й пропущені' : skipped ? 'Розв’язати пропущені' : 'Повторити помилки';
      return `<article class="exam-history-row"><div class="exam-history-copy"><b>${escapeHTML(row.title || 'Пробний НМТ')}</b><span class="exam-history-meta">${escapeHTML(row.subjectTitle || '')}</span><small>${escapeHTML(when)} · ${Math.max(1, Math.round(Number(row.seconds) / 60))} хв${skipped ? ` · без відповіді: ${skipped}` : ''}</small></div><div class="exam-history-score"><strong>${row.score} з ${row.maxScore}</strong><small>${percent}% тестових балів</small></div>${mistakes || skipped ? `<button class="lesson-link" data-exam-review="${escapeAttr(row.id)}">${label}</button>` : '<span class="muted">Без помилок</span>'}</article>`;
    }).join('') : emptyStateMarkup('Пробників ще немає', 'Завершений варіант зʼявиться тут із балами та часом.', 'Відкрити пробні НМТ', 'practice');
  }

  return {renderMastery, renderActivityAndAchievements, renderHistory, renderExamHistory};
}
