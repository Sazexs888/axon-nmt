import {masteryPercent} from './dom.js';
export function createPlacementController(deps) {
  const {allQuestions, content, bkt, hasPurpose, placementPoolIsSufficient, placementShouldStop, choosePlacementQuestion,
    topicById, $, escapeHTML, percent, pluralUk, resultRing, placementDeltaMarkup, bktUpdate,
    recordAnswer, saveState, refreshAfterAnswer, renderQuiz} = deps;
  let run = null;
  let starting = false;
  let timer = null;
  function candidates() {
    return allQuestions().filter(q => q.subjectId === 'math' && hasPurpose(q, 'diagnostic') && Array.isArray(q.skills) && q.skills.length && q.type === 'single_choice');
  }
  function hasRun() { return Boolean(run); }
  async function start() {
    if (starting) return; // a double click must not start two runs
    starting = true;
    try { await begin(); } finally { starting = false; }
  }
  async function begin() {
    // Generated diagnostic items live in a lazily loaded bank; without them the pool
    // covers far fewer topics, so wait for it before choosing the first question.
    try { await content.ensureGeneratedMathLoaded?.(); } catch (error) { console.warn('Діагностичні завдання не завантажено:', error); }
    const pool = candidates();
    const skills = content.math_skills || [];
    if (!placementPoolIsSufficient(pool, skills)) {
      $('#placement-start').hidden = true; $('#placement-result').hidden = false;
      $('#placement-result').innerHTML = '<h2>Поки недостатньо даних</h2><p>Для коректної вхідної діагностики потрібні щонайменше 8 доступних завдань із розміткою навичок. Звичайні тренувальні питання не підставляються.</p>'; return;
    }
    run = {candidates: pool, skills, states: new Map(), initialStates: new Map(), used: [], startedAt: Date.now(), answered: 0, correct: 0, evidence: new Map(), topicQuestions: new Map(), topicWrong: new Map()};
    for (const skill of skills) run.states.set(skill.id, bkt.p_init);
    run.initialStates = new Map(run.states);
    $('#placement-start').hidden = true; $('#placement-result').hidden = true; $('#placement-session').hidden = false;
    clearInterval(timer); timer = setInterval(() => { if (!run) return; const elapsed = Date.now() - run.startedAt; $('#placement-clock').textContent = `${String(Math.floor(elapsed / 60000)).padStart(2, '0')}:${String(Math.floor(elapsed / 1000) % 60).padStart(2, '0')}`; if (elapsed >= 15 * 60 * 1000) finish('Часовий ліміт досягнуто.'); }, 1000);
    renderQuestion();
  }
  function finish(note = '') {
    if (!run) return;
    clearInterval(timer); timer = null;
    const current = run; const byTopic = new Map();
    // A topic's level is the mean over the skills that were actually tested; untested
    // skills keep the prior and must not drag a fully correct topic below the bar.
    // `observed` counts distinct questions of the topic, not skill tags.
    for (const skill of current.skills) {
      const row = byTopic.get(skill.topic) || {p: 0, n: 0, observed: 0};
      if (current.evidence.get(skill.id)) { row.p += current.states.get(skill.id) ?? bkt.p_init; row.n++; }
      byTopic.set(skill.topic, row);
    }
    for (const [topicId, row] of byTopic) { row.observed = current.topicQuestions.get(topicId)?.size || 0; row.p = row.n ? row.p / row.n : bkt.p_init; }
    const rows = [...byTopic].map(([id, value]) => ({id, ...value, topic: topicById(id)})).filter(row => row.topic);
    // Only an observed error makes a topic a starting point; a topic answered without
    // errors is either safe to skip (enough evidence) or simply «checked briefly».
    for (const row of rows) row.wrong = current.topicWrong.get(row.id) || 0;
    const canSkip = rows.filter(row => row.observed > 0 && !row.wrong && row.p >= 0.8).sort((a,b) => b.p-a.p);
    // Every topic with an observed error is kept; the first three are the suggested start.
    const withErrors = rows.filter(row => row.wrong > 0).sort((a,b) => a.p-b.p || b.wrong-a.wrong);
    const startFrom = withErrors.slice(0,3);
    const alsoErrors = withErrors.slice(3);
    const briefOnly = rows.filter(row => row.observed > 0 && !row.wrong && row.p < 0.8);
    const unchecked = rows.filter(row => !row.observed).sort((a,b) => a.topic.title.localeCompare(b.topic.title, 'uk'));
    const actionRow = row => `<li><b>${escapeHTML(row.topic.title)}</b> · ${row.observed} ${pluralUk(row.observed, ['запитання', 'запитання', 'запитань'])} · ${row.wrong} ${pluralUk(row.wrong, ['помилка', 'помилки', 'помилок'])} · попередній рівень ${masteryPercent(row.p)}% <div class="quiz-actions"><button class="lesson-link" data-open-lesson="${escapeHTML(row.id)}">Урок з нуля</button><button class="subtle-button" data-placement-practice="${escapeHTML(row.id)}">Тренувати 5 завдань</button><button class="lesson-link" data-placement-plan="${escapeHTML(row.id)}">Додати в план</button></div></li>`;
    const scoreAllRight = current.answered > 0 && current.correct === current.answered;
    const recommendations = startFrom.map(actionRow).join('') + (alsoErrors.length ? `<li class="placement-more">Також були помилки: ${alsoErrors.map(row => escapeHTML(row.topic.title)).join(', ')}.</li>` : '');
    const state = deps.getState(); state.lastPlacementResult = {at: Date.now(), answered: current.answered, suggested: withErrors.map(x => x.id), skipped: canSkip.map(x => x.id), briefOnly: briefOnly.map(x => x.id), unchecked: unchecked.map(x => x.id)}; saveState();
    const evidenceNote = current.answered < 8 ? 'Виконано менше мінімальних 8 завдань, тому даних недостатньо для стійкого висновку.' : '';
    $('#placement-session').hidden = true; $('#placement-result').hidden = false;
    $('#placement-result').innerHTML = `${resultRing(current.correct, current.answered, 'Вхідна діагностика')}${placementDeltaMarkup(current)}<div class="eyebrow">ПОПЕРЕДНЯ ОЦІНКА · НАВЧАЛЬНИЙ ОРІЄНТИР</div><h2>${scoreAllRight ? 'Пробілів у перевірених навичках не знайдено' : startFrom.length ? 'Почати з цього' : 'Даних поки недостатньо'}</h2>${scoreAllRight ? '<p>У перевірених завданнях усе правильно: можеш перейти до складніших вправ або демоваріанта.</p>' : recommendations ? `<ol>${recommendations}</ol>` : '<p>Не було отримано достатньо відповідей, щоб запропонувати тему для повторення.</p>'}${canSkip.length ? `<h3>Можна попередньо пропустити</h3><ul>${canSkip.map(row=>`<li>${escapeHTML(row.topic.title)} · ${masteryPercent(row.p)}% · ${row.observed} ${pluralUk(row.observed, ['запитання', 'запитання', 'запитань'])} без помилок</li>`).join('')}</ul>` : ''}${briefOnly.length ? `<h3>Перевірено коротко, помилок немає</h3><ul>${briefOnly.map(row=>`<li>${escapeHTML(row.topic.title)} · ${row.observed} ${pluralUk(row.observed, ['запитання', 'запитання', 'запитань'])} — для впевненого висновку замало даних</li>`).join('')}</ul>` : ''}${unchecked.length ? `<details><summary>Ще не перевірено (${unchecked.length})</summary><ul>${unchecked.map(row=>`<li>${escapeHTML(row.topic.title)}</li>`).join('')}</ul></details>` : ''}<p>Виконано ${current.answered} ${pluralUk(current.answered, ['запитання', 'запитання', 'запитань'])}. Результат — лише підказка, не діагноз і не прогноз бала НМТ.${evidenceNote ? ` ${escapeHTML(evidenceNote)}` : ''}${note ? ` ${escapeHTML(note)}` : ''}</p><button class="subtle-button" id="restart-placement">Пройти ще раз</button>`;
  }
  function renderQuestion() {
    if (!run) return; const elapsed = Date.now() - run.startedAt;
    if (placementShouldStop(run.states, run.skills.map(s => s.id), run.answered, elapsed)) return finish();
    const skillTopic = new Map(run.skills.map(skill => [skill.id, skill.topic]));
    const question = choosePlacementQuestion(run.candidates, run.skills, run.states, bkt, run.used, {probedTopics: new Set(run.topicQuestions.keys())});
    if (question && !question.topic) question.topic = skillTopic.get(question.skills[0]);
    if (!question) return finish(run.answered < 8 ? 'Доступний набір діагностичних завдань вичерпався до мінімуму; висновок може бути недостатньо обґрунтованим.' : 'Набір діагностичних завдань завершився.');
    run.used.push(question.id); $('#placement-question').dataset.placementQuestion = question.id; $('#placement-progress').textContent = `Запитання ${run.answered + 1} · не більше 15`; $('#placement-clock').textContent = `${String(Math.floor(elapsed / 60000)).padStart(2, '0')}:${String(Math.floor(elapsed / 1000) % 60).padStart(2, '0')}`;
    renderQuiz($('#placement-question'), question, ({correct, chosen, seconds}) => {
      const attempt = recordAnswer(question, 'math', correct, seconds, {chosen, mode: 'placement'}); let targets = question.skills;
      if (!correct && attempt.misconceptionId) { const row = (content.math_misconceptions || []).find(m => m.id === attempt.misconceptionId); const implicated = (row?.related_skills || []).filter(id => targets.includes(id)).sort(); if (implicated.length) targets = [implicated[0]]; }
      for (const id of targets) { run.states.set(id, bktUpdate(run.states.get(id) ?? bkt.p_init, correct, bkt)); run.evidence.set(id, (run.evidence.get(id) || 0) + 1); }
      for (const topicId of new Set(question.skills.map(id => skillTopic.get(id)).filter(Boolean))) { const ids = run.topicQuestions.get(topicId) || new Set(); ids.add(question.id); run.topicQuestions.set(topicId, ids); if (!correct) run.topicWrong.set(topicId, (run.topicWrong.get(topicId) || 0) + 1); }
      run.answered++; if (correct) run.correct++; saveState(); refreshAfterAnswer(); return '<div class="quiz-actions"><button class="primary-button" data-placement-next>Наступне запитання <span aria-hidden="true">→</span></button></div>';
    });
  }
  function reset() { run = null; clearInterval(timer); timer = null; }
  return {start, finish, renderQuestion, reset, hasRun};
}
