// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {replayAttempts, pluralUk, hasPurpose, randomSample, confidenceLabel, activitySummary, selectCardSession, DEFAULT_RECOMMENDER} from '../model.js';
import {masteryPercent, escapeHTML, percent, $, escapeAttr, $$, emptyStateMarkup, showToast, resultRing} from '../dom.js';
import {dashboardRecommendations} from '../recommenders.js';
import {EXAM_DRAFT_KEY} from '../session_draft.js';

export function createDashboard(ctx) {
  function masteryDeltaMarkup(topicIds, startedAt) {
    const ids = [...new Set(topicIds)].filter(Boolean);
    const attempts = ctx.learnerAttempts();
    const before = replayAttempts(attempts.filter(a => Number(a.timestamp) < startedAt), ctx.bkt);
    const after = replayAttempts(attempts, ctx.bkt);
    const rows = ids.map(id => {
      const prior = before[id] || {p: ctx.bkt.p_init, n: 0};
      const current = after[id] || {p: ctx.bkt.p_init, n: 0};
      return {id, prior, current};
    }).filter(row => row.current.n >= 3);
    if (!rows.length) return '<section class="mastery-delta"><h3>Зміна оцінки тем</h3><p>Замало даних: для показу потрібні щонайменше 3 відповіді на тему.</p></section>';
    return `<section class="mastery-delta"><h3>Зміна попередньої оцінки тем</h3><p>Оцінка моделі до та після сесії; це не доказ причинного ефекту навчання.</p><ul>${rows.map(({id,prior,current}) => {
      const delta = Math.round((current.p - prior.p) * 100);
      const beforeText = prior.n >= 3 ? `${masteryPercent(prior.p)}%` : 'ще замало даних';
      return `<li><b>${escapeHTML(ctx.topicById(id)?.title || id)}</b>: ${beforeText} → ${masteryPercent(current.p)}% (${delta > 0 ? '+' : ''}${delta} в. п.; ${current.n} ${pluralUk(current.n, ['відповідь', 'відповіді', 'відповідей'])})</li>`;
    }).join('')}</ul></section>`;
  }

  function placementDeltaMarkup(run) {
    const rows = new Map();
    for (const skill of run.skills) {
      const row = rows.get(skill.topic) || {before: 0, after: 0, skills: 0, observed: 0};
      row.before += run.initialStates.get(skill.id) ?? ctx.bkt.p_init;
      row.after += run.states.get(skill.id) ?? ctx.bkt.p_init;
      row.skills++;
      row.observed += run.evidence.get(skill.id) || 0;
      rows.set(skill.topic, row);
    }
    const eligible = [...rows].filter(([, row]) => row.observed >= 3);
    if (!eligible.length) return '<section class="mastery-delta"><h3>Зміна оцінки тем</h3><p>Замало даних: під час цієї діагностики потрібно щонайменше 3 відповіді на тему.</p></section>';
    return `<section class="mastery-delta"><h3>Зміна оцінки тем</h3><p>Власні оцінки діагностичної моделі до та після відповідей, не доказ причинного ефекту навчання.</p><ul>${eligible.map(([id,row]) => {
      const before = row.before / row.skills, after = row.after / row.skills, delta = Math.round((after - before) * 100);
      return `<li><b>${escapeHTML(ctx.topicById(id)?.title || id)}</b>: ${percent(before)}% → ${percent(after)}% (${delta > 0 ? '+' : ''}${delta} в. п.; ${row.observed} ${pluralUk(row.observed, ['відповідь', 'відповіді', 'відповідей'])})</li>`;
    }).join('')}</ul></section>`;
  }

  // ---------- recommendations & dashboard ----------
  function renderRecommendations() {
    const recs = nextFocusTopics(1);
    ctx.maybeRecordRecommendationShown(recs.map(topic => topic.id), $('#recommendation-list'));
    const icons = ['↗', '⌁', '✦'];
    $('#recommendation-list').innerHTML = recs.map((t, i) => `<div class="recommendation-row"><span class="recommendation-badge" aria-hidden="true">${icons[i]}</span><span class="recommendation-copy"><b>${escapeHTML(t.title)}</b><small>${escapeHTML(t.subjectTitle)} · ${escapeHTML(t.reason)}${t.observations ? ` · ${escapeHTML(t.confidence.text)}` : ''}</small></span><span class="recommendation-actions"><button class="recommendation-cta" data-recommend-topic="${escapeAttr(t.id)}" aria-label="Тренувати тему ${escapeAttr(t.title)}">Тренувати →</button><button class="lesson-link" data-route-topic="${escapeAttr(t.id)}" aria-label="Урок з нуля: ${escapeAttr(t.title)}">Урок з нуля</button></span></div>`).join('');
    $$('[data-recommend-topic]').forEach(b => b.addEventListener('click', async () => {
      ctx.recordRecommendationEvent({action: 'open', topicId: b.dataset.recommendTopic, shownTopicIds: recs.map(topic => topic.id)});
      const t = ctx.topicById(b.dataset.recommendTopic);
      if (!await ctx.ensureSubjectContent(t.subjectId)) return;
      ctx.selectedSubject = t.subjectId; ctx.setMode('learn'); ctx.startPractice(t.subjectId, t.id); ctx.navigate('practice');
    }));
  }

  function renderLearningRoute() {
    const panel=$('#learning-route'); if(!panel) return;
    // The next topic itself is shown once, in «Наступний крок» (#recommendation-list).
    // This block only appears to resume a started zero-to-hero route.
    const resumeTopic = ctx.state.zeroRoute && ctx.topicById(ctx.state.zeroRoute.topicId);
    panel.hidden=Boolean(ctx.state.pilot?.enabled) || !resumeTopic;
    if(panel.hidden) return;
    const recommendations=cachedRecommendations(3).slice(0,1);
    const resume = ctx.state.zeroRoute && ctx.topicById(ctx.state.zeroRoute.topicId);
    $('#route-items').innerHTML = resume
      ? `<div class="recommendation-row"><span class="recommendation-badge" aria-hidden="true">↻</span><span class="recommendation-copy"><b>Продовжити: ${escapeHTML(resume.title)}</b><small>Маршрут збережено на кроці «${escapeHTML(ctx.state.zeroRoute.stage === 'lesson' ? 'урок' : ctx.state.zeroRoute.stage === 'base' ? 'базові завдання' : 'коротка перевірка')}».</small></span><button class="recommendation-cta" data-zero-resume>Продовжити →</button><button class="lesson-link" data-zero-cancel>Скинути</button></div>`
      : recommendations.length ? recommendations.map(topic=>`<div class="recommendation-row"><span class="recommendation-badge" aria-hidden="true">1</span><span class="recommendation-copy"><b>${escapeHTML(topic.title)}</b><small>${escapeHTML(topic.subjectTitle)} · ${escapeHTML(topic.reason)}</small></span><button class="recommendation-cta" data-route-topic="${escapeHTML(topic.id)}">Вчити з нуля →</button><button class="lesson-link" data-weak-topic="${escapeHTML(topic.id)}">5 завдань</button></div>`).join('') : emptyStateMarkup('Поки немає наступного кроку', 'Кілька відповідей допоможуть скласти корисніший маршрут.', 'Почати практику', 'practice');
    ctx.maybeRecordRecommendationShown(recommendations.map(topic=>topic.id), $('#route-items'));
  }

  async function startZeroRoute(topicId, stage = 'lesson') {
    ctx.cancelPendingStarts();
    const topic = ctx.topicById(topicId);
    if (!topic) return;
    if (!await ctx.ensureSubjectContent(topic.subjectId)) return;
    if (topic.subjectId === 'math' && !await ctx.ensureGeneratedMathContent()) return;
    if (topic.subjectId === 'math' && ctx.content.ensureOfficialMathLoaded) {
      try { await ctx.content.ensureOfficialMathLoaded(2026); }
      catch (error) { console.error('Не вдалося підготувати офіційні завдання маршруту', error); }
    }
    ctx.state.zeroRoute = ctx.state.zeroRoute?.topicId === topicId ? ctx.state.zeroRoute : {topicId, startedAt: Date.now(), stage: 'lesson', lessonStep: 0, baseCorrect: 0, baseSeen: [], checkSeen: [], checkCorrect: 0};
    ctx.state.zeroRoute.startedAt ||= Date.now();
    ctx.state.zeroRoute.stage = stage;
    ctx.saveState();
    if (stage === 'lesson') { ctx.openLesson(topicId, ctx.state.zeroRoute.lessonStep || 0); return; }
    startZeroRouteQuestions(stage);
  }

  function startZeroRouteQuestions(stage) {
    ctx.cancelPendingStarts();
    const route = ctx.state.zeroRoute, topic = ctx.topicById(route?.topicId);
    if (!route || !topic) return;
    let pool = ctx.allQuestions().filter(q => q.topic === topic.id && q.source !== 'ucocyao-nmt-2026-math-demo' && hasPurpose(q, 'practice') && !hasPurpose(q, 'exam') && !hasPurpose(q, 'lesson_check') && (q.type || 'single_choice') === 'single_choice');
    if (!route.skillId) {
      const counts = new Map();
      for (const q of pool) for (const skill of q.skills || []) counts.set(skill, (counts.get(skill) || 0) + 1);
      route.skillId = [...counts].sort((a, b) => b[1] - a[1])[0]?.[0] || null;
    }
    const sameSkill = pool.filter(q => !route.skillId || (q.skills || []).includes(route.skillId));
    if (sameSkill.length >= 3) pool = sameSkill;
    const preferred = pool.filter(q => q.id.startsWith('gen.'));
    const already = new Set(stage === 'base' ? route.baseSeen : route.checkSeen);
    const candidates = [...preferred, ...pool.filter(q => !preferred.includes(q))].filter(q => !already.has(q.id));
    const needed = stage === 'base' ? 3 : 2;
    if (candidates.length < needed) { showToast('Для цього маршруту поки бракує різних тренувальних завдань.'); return; }
    ctx.questionPool = randomSample(candidates, needed).map(q => ({...q, subjectId: topic.subjectId}));
    ctx.poolIndex = 0; ctx.selectedSubject = topic.subjectId;
    route.stage = stage;
    if (stage === 'base') { route.baseSeen.push(...ctx.questionPool.map(q => q.id)); route.baseCorrect = 0; }
    else { route.checkSeen.push(...ctx.questionPool.map(q => q.id)); route.checkCorrect = 0; }
    ctx.saveState();
    ctx.session = {mode: 'zeroRoute', routeStage: stage, answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true, correctStreak: 0};
    $('#exam-note').hidden = false;
    $('#exam-note').textContent = stage === 'base' ? 'Крок 2 із 3 · три базові завдання. Після помилки маршрут підбере інші числа.' : 'Крок 3 із 3 · коротка перевірка з двох інших завдань.';
    ctx.setMode('learn'); ctx.showQuestion(); ctx.requestReveal(); ctx.navigate('practice');
  }

  async function resumeZeroRoute() {
    const route = ctx.state.zeroRoute;
    if (!route) return;
    await startZeroRoute(route.topicId, route.stage || 'lesson');
  }

  function finishZeroRoute() {
    const route = ctx.state.zeroRoute, topic = ctx.topicById(route?.topicId);
    const correct = ctx.session.correct, total = ctx.session.answered;
    const mastery = ctx.getMastery({id: route?.topicId});
    const officialAvailable = ctx.allQuestions().some(q => q.topic === route?.topicId && q.source === 'ucocyao-nmt-2026-math-demo');
    ctx.state.zeroRoute = null; ctx.saveState();
    ctx.session.finished = true; ctx.session.collectionFinished = true;
    $('#question-topic').textContent = 'МАРШРУТ ЗАВЕРШЕНО';
    $('#question-prompt').textContent = correct === total ? 'Базову перевірку пройдено' : 'Маршрут завершено — тему можна ще потренувати';
    $('#answer-list').innerHTML = '';
    const feedback = $('#answer-feedback'); feedback.hidden = false; feedback.className = 'answer-feedback';
    feedback.innerHTML = `${resultRing(correct, total, 'Коротка перевірка')}${masteryDeltaMarkup([route?.topicId], route?.startedAt || ctx.session.started)}<p>${correct === total ? 'Гарна робота. Базовий маршрут завершено.' : 'Це не діагноз. Переглянь пояснення й повтори тему у зручному темпі.'}</p>${correct === total && officialAvailable && mastery.n >= 3 && mastery.p >= 0.8 ? `<button class="primary-button" data-official-topic="${escapeHTML(topic.id)}">Спробувати завдання рівня НМТ →</button>` : ''}${topic?.lesson ? `<button class="lesson-link" data-open-lesson="${escapeHTML(topic.id)}">Повернутися до уроку</button>` : ''}<button class="lesson-link" data-weak-topic="${escapeHTML(topic?.id || '')}">Ще 5 завдань</button>`;
    $('#submit-answer').hidden = true; $('#next-question').hidden = false; $('#next-question').textContent = 'Повернутися на сьогодні';
    ctx.updateSessionPanel(); renderLearningRoute();
  }

  // One answer to «what next?» for every block of the home page: a fresh entry
  // diagnostic leads (until the learner practises after it), otherwise the model.
  function placementLead() {
    const result = ctx.state.lastPlacementResult;
    if (ctx.state.pilot?.enabled || !result?.suggested?.length) return null;
    const practisedSince = ctx.state.attempts.some(a => a.mode !== 'placement' && Number(a.timestamp) > Number(result.at));
    if (practisedSince) return null;
    const topic = ctx.topicById(result.suggested[0]);
    if (!topic) return null;
    const n = ctx.getMastery(topic).n;
    return {...topic, id: topic.id, title: topic.title, subjectTitle: topic.subjectTitle, reason: 'помилки у вхідній діагностиці', observations: n, confidence: confidenceLabel(n)};
  }

  function cachedRecommendations(limit = 3) {
    const attempts = ctx.learnerAttempts(); const topics = ctx.learnerTopics();
    const key = `${ctx.state.recommenderVariant ?? DEFAULT_RECOMMENDER}|${attempts.length}|${attempts.at(-1)?.timestamp ?? attempts.at(-1)?.time ?? ''}|${topics.length}|${limit}`;
    const now = Date.now();
    if (ctx.recommendationCache.key !== key || now - ctx.recommendationCache.at > 30000) ctx.recommendationCache = {key, at: now, value: dashboardRecommendations(ctx.state.recommenderVariant ?? DEFAULT_RECOMMENDER, topics, attempts, ctx.bkt, now, limit)};
    return ctx.recommendationCache.value;
  }

  function nextFocusTopics(limit = 1) {
    const model = cachedRecommendations(Math.max(limit, 3));
    const lead = placementLead();
    const list = lead ? [lead, ...model.filter(t => t.id !== lead.id)] : model;
    return list.slice(0, limit);
  }

  // An unfinished mock (saved draft) is offered on the home page, not only when its card is reopened.
  function renderExamResume() {
    const host = $('#page-home .hero-card');
    if (!host) return;
    let box = $('#exam-resume');
    const rows = [];
    try {
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        const match = key && key.startsWith(`${EXAM_DRAFT_KEY}:mock`) && !key.endsWith(':teacher') ? key.slice(EXAM_DRAFT_KEY.length + 1) : null;
        if (!match || !/^mock(Math|English|Ukrainian|History)\d+$/.test(match)) continue;
        const draft = JSON.parse(localStorage.getItem(key) || 'null');
        if (!draft || !Array.isArray(draft.questionIds) || draft.participantId !== ctx.state.participantId) continue;
        rows.push({type: match, done: Object.keys(draft.picks || {}).length, total: draft.questionIds.length, started: Number(draft.started) || 0});
      }
    } catch { /* storage unavailable */ }
    rows.sort((a, b) => b.started - a.started);
    const row = rows[0];
    if (!row) { box?.remove(); return; }
    const [, subject, number] = /^mock(Math|English|Ukrainian|History)(\d+)$/.exec(row.type);
    const title = {Math: 'математика', English: 'англійська мова', Ukrainian: 'українська мова', History: 'історія України'}[subject];
    if (!box) { box = document.createElement('section'); box.id = 'exam-resume'; box.className = 'panel exam-resume'; host.before(box); }
    box.innerHTML = `<div><div class="eyebrow">НЕЗАВЕРШЕНИЙ ПРОБНИЙ</div><b>Пробний НМТ · ${escapeHTML(title)} · варіант ${escapeHTML(number)}</b><small>Відповідей: ${row.done} із ${row.total}</small></div><button class="primary-button" data-mode="${escapeAttr(row.type)}">Продовжити <span aria-hidden="true">→</span></button>`;
  }

  function updateDashboard() {
    renderExamResume();
    const nextTitle = $('#home-next-title');
    const nextCopy = $('#home-next-copy');
    const nextAction = $('#home-next-action');
    delete nextAction.dataset.subject;
    const resumeTopic = ctx.state.zeroRoute && ctx.topicById(ctx.state.zeroRoute.topicId);
    const nextTopic = !resumeTopic && ctx.state.attempts.length
      ? nextFocusTopics(1)[0]
      : null;
    if (nextTitle && nextCopy && nextAction) {
      nextAction.removeAttribute('data-route-topic');
      nextAction.removeAttribute('data-zero-resume');
      nextAction.dataset.page = 'subjects';
      if (resumeTopic) {
        nextTitle.textContent = `Продовжити: ${resumeTopic.title}`;
        nextCopy.textContent = `Збережений маршрут: крок «${ctx.state.zeroRoute.stage === 'lesson' ? 'урок' : ctx.state.zeroRoute.stage === 'base' ? 'базові завдання' : 'коротка перевірка'}».`;
        nextAction.removeAttribute('data-page');
        nextAction.setAttribute('data-zero-resume', '');
        nextAction.innerHTML = 'Продовжити маршрут <span aria-hidden="true">↗</span>';
      } else if (nextTopic) {
        nextTitle.textContent = `Наступний крок: ${nextTopic.title}`;
        nextCopy.textContent = `${nextTopic.subjectTitle} · ${nextTopic.reason}. Це навчальна підказка за попередніми відповідями, не діагноз.`;
        nextAction.removeAttribute('data-page');
        nextAction.dataset.routeTopic = nextTopic.id;
        nextAction.innerHTML = 'Вивчити тему з нуля <span aria-hidden="true">↗</span>';
      } else {
        // No answers yet: the honest first step is the entry check, not a guessed topic.
        const chosen = Array.isArray(ctx.state.selectedSubjects) && ctx.state.selectedSubjects.length ? ctx.state.selectedSubjects : ['math'];
        if (chosen.includes('math')) {
          nextTitle.textContent = 'Почни з вхідної перевірки';
          nextCopy.textContent = '15 коротких завдань з математики (≈10 хв) покажуть, з якої теми почати. Це не оцінка — лише старт маршруту.';
          delete nextAction.dataset.subject;
          nextAction.dataset.page = 'placement';
          nextAction.innerHTML = 'Перевірити знання <span aria-hidden="true">↗</span>';
        } else {
          // The entry check is math-only: for other subjects start from the subject's own hub.
          const first = ctx.getSubject(chosen[0]);
          nextTitle.textContent = `Почни з предмета «${first?.title || 'обраний предмет'}»`;
          nextCopy.textContent = 'Обери урок з нуля, тематичну добірку або пробний варіант — прогрес почне накопичуватися з перших відповідей.';
          nextAction.removeAttribute('data-page');
          nextAction.dataset.subject = chosen[0];
          nextAction.innerHTML = 'Відкрити предмет <span aria-hidden="true">↗</span>';
        }
      }
    }
    if ($('#storage-recovery-alert')) $('#storage-recovery-alert').hidden = !ctx.stateStore.isCorrupt();
    const placementSummary = $('#placement-summary');
    const placementResult = ctx.state.lastPlacementResult;
    if (placementSummary) {
      placementSummary.hidden = !placementResult;
      if (placementResult) {
        const suggested = (placementResult.suggested || []).map(ctx.topicById).filter(Boolean);
        const date = new Date(Number(placementResult.at) || Date.now()).toLocaleDateString('uk-UA');
        placementSummary.innerHTML = `<div class="eyebrow">ОСТАННЯ ВХІДНА ДІАГНОСТИКА · ${date}</div><h3>${suggested.length ? 'Рекомендований наступний крок' : 'Результат збережено'}</h3>${suggested.length ? `<div class="recommendation-list">${suggested.slice(0,3).map((topic, index)=>`<div class="recommendation-row"><span class="recommendation-badge" aria-hidden="true">${index + 1}</span><span class="recommendation-copy"><b>${escapeHTML(topic.title)}</b><small>${escapeHTML(topic.subjectTitle)}</small></span><span class="recommendation-actions"><button class="recommendation-cta" data-weak-topic="${escapeAttr(topic.id)}">5 завдань →</button><button class="lesson-link" data-open-lesson="${escapeAttr(topic.id)}">Урок</button></span></div>`).join('')}</div>${suggested.length > 3 ? `<p class="muted">Також були помилки: ${suggested.slice(3).map(topic => escapeHTML(topic.title)).join(', ')}.</p>` : ''}` : '<p class="muted">У перевірених навичках не знайдено тем для термінового повторення. Частина програми може бути ще не перевірена.</p>'}<button class="text-button" data-page="placement">Пройти діагностику знову →</button>`;
      }
    }
    renderRecommendations();
    renderLearningRoute();
    ctx.renderSubjectCards();
    const topics = ctx.allTopics();
    const checked = topics.filter(t => ctx.getMastery(t).n >= 3).length;
    const learned = topics.filter(t => { const m = ctx.getMastery(t); return m.n >= 3 && m.p >= 0.7; }).length;
    const activity = activitySummary(ctx.state.attempts, new Date(), ctx.state.studyEvents);
    const weekMinutes = Math.floor(activity.weekSeconds.reduce((sum, seconds) => sum + seconds, 0) / 60);
    const todayMinutes = Math.floor(activity.todaySeconds / 60);
    const todayKey = ctx.localDayKey();
    const todayAnswers = ctx.state.attempts.filter(a => {
      const timestamp = Number(a.timestamp);
      return Number.isFinite(timestamp) && ctx.localDayKey(new Date(timestamp)) === todayKey;
    }).length;
    const todaySummary = $('#today-summary');
    if (todaySummary) todaySummary.textContent = todayAnswers
      ? `Сьогодні вже виконано ${todayAnswers} ${pluralUk(todayAnswers, ['завдання', 'завдання', 'завдань'])} · ${todayMinutes} ${pluralUk(todayMinutes, ['хвилина', 'хвилини', 'хвилин'])} у цілі.`
      : 'Почни з короткого кроку — прогрес і час за сьогодні оновляться автоматично.';
    $('#minutes-total').textContent = weekMinutes;
    const weekAnswers = ctx.state.attempts.filter(a => {
      const timestamp = Number(a.timestamp);
      const now = new Date();
      const start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
      start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
      return Number.isFinite(timestamp) && timestamp >= start.getTime() && timestamp <= now.getTime();
    }).length;
    $('#sessions-total').textContent = weekAnswers;
    $('#sessions-word').textContent = pluralUk(weekAnswers, ['відповідь', 'відповіді', 'відповідей']);
    $('#minutes-word').textContent = pluralUk(weekMinutes, ['хвилина', 'хвилини', 'хвилин']);
    $('#streak-count').textContent = activity.streak;
    $('#streak-word').textContent = pluralUk(activity.streak, ['день', 'дні', 'днів']);
    $('#streak-pill').hidden = activity.streak < 1;
    $('#streak-pill').setAttribute('aria-label', `Серія навчання: ${activity.streak} ${pluralUk(activity.streak, ['день', 'дні', 'днів'])} поспіль`);
    const max = Math.max(1, ...activity.weekSeconds);
    $('#mini-chart').innerHTML = activity.weekSeconds.map((seconds, index) => {
      const height = seconds ? Math.max(8, Math.round(seconds / max * 90)) : 3;
      return `<span class="chart-column" title="${escapeAttr(activity.labels[index])}: ${Math.floor(seconds / 60)} хв"><i style="height:${height}%"></i></span>`;
    }).join('');
    $('#chart-days').innerHTML = activity.labels.map(label => `<span>${escapeHTML(label)}</span>`).join('');
    $('#mini-chart').setAttribute('aria-label', `Навчальна активність за тиждень: ${activity.weekSeconds.map((seconds, index) => `${activity.labels[index]} — ${Math.floor(seconds / 60)} хв`).join(', ')}`);
    const goal = Math.max(1, Number(ctx.state.dailyGoal) || 20);
    const goalPercent = Math.min(100, Math.round(todayMinutes / goal * 100));
    $('#daily-goal-progress').innerHTML = `<div class="goal-copy"><span>Ціль на сьогодні</span><b>${todayMinutes} / ${goal} хв</b></div><div class="goal-track" role="progressbar" aria-label="Виконання денної цілі" aria-valuemin="0" aria-valuemax="${goal}" aria-valuenow="${Math.min(todayMinutes, goal)}"><i style="--progress:${goalPercent / 100}"></i></div>`;
    $('#insight-summary').innerHTML = `<div class="summary-card"><span>ПРОЙДЕНО СПРОБ</span><b>${ctx.state.attempts.length}</b><small>у всіх предметах</small></div><div class="summary-card"><span>ТЕМИ З ВИСОКОЮ ПОПЕРЕДНЬОЮ ОЦІНКОЮ</span><b>${learned} <small>/ ${checked} перевірених</small></b><small>усього тем: ${topics.length}; оцінка попередня</small></div><div class="summary-card"><span>ЧАС НАВЧАННЯ</span><b>${ctx.state.minutes} <small>хв</small></b><small>на цьому пристрої</small></div>`;
    ctx.renderMastery();
    ctx.renderHistory();
    ctx.progressView.renderExamHistory();
    ctx.renderActivityAndAchievements();
    const today = ctx.localDayKey();
    const cardSessionSize = selectCardSession(ctx.allFlashcards(), ctx.state.cardSchedule, ctx.state.newCardsSeen[today] || [], ctx.state.cardNewLimit).cards.length;
    const recommendedToday = nextFocusTopics(1)[0];
    const topicTodayStats = topicId => ctx.state.attempts.filter(attempt => {
      const timestamp = Number(attempt.timestamp);
      return Number.isFinite(timestamp) && ctx.localDayKey(new Date(timestamp)) === todayKey
        && attempt.mode !== 'diagnostic' && attempt.mode !== 'placement'
        && (attempt.topic === topicId || (Array.isArray(attempt.skills) && attempt.skills.includes(topicId)));
    });
    const topicStats = recommendedToday ? topicTodayStats(recommendedToday.id) : [];
    const topicLesson = recommendedToday && ctx.topicById(recommendedToday.id)?.lesson;
    const lessonProgress = recommendedToday ? ctx.state.courseProgress?.[recommendedToday.id] : null;
    const cardReviewsToday = (ctx.state.studyEvents || []).filter(event => event.kind === 'flashcard' && ctx.localDayKey(new Date(Number(event.timestamp))) === todayKey).length;
    // Steps count only real work (no diagnostic answers); the concrete topic comes first.
    const practiceToday = ctx.state.attempts.filter(a => !['placement', 'diagnostic'].includes(a.mode) && ctx.localDayKey(new Date(Number(a.timestamp))) === todayKey).length;
    const dailySteps = [
      ...(recommendedToday ? [topicLesson
        ? {label: `Пройти урок «${recommendedToday.title}»`, detail: lessonProgress?.quizCorrect != null ? 'Перевірку уроку пройдено' : 'Дійди до перевірки уроку', done: lessonProgress?.quizCorrect != null, action: {openLesson: recommendedToday.id, text: 'Відкрити урок'}}
        : {label: `Закріпити тему «${recommendedToday.title}»`, detail: `${topicStats.length} із 5 відповідей · ${topicStats.filter(attempt => attempt.correct).length} правильних`, done: topicStats.length >= 5 && topicStats.filter(attempt => attempt.correct).length >= 3, action: {weakTopic: recommendedToday.id, text: '5 завдань'}}] : []),
      {label: 'Повторити картки', detail: cardSessionSize ? `${Math.min(cardReviewsToday, Math.min(10, cardSessionSize))} із ${Math.min(10, cardSessionSize)} оцінено` : 'На сьогодні карток немає', done: cardSessionSize === 0 || cardReviewsToday >= Math.min(10, cardSessionSize), action: {page: 'cards', text: 'Відкрити картки'}},
      {label: 'Розв’язати 5 завдань', detail: `${practiceToday} із 5 сьогодні`, done: practiceToday >= 5, action: recommendedToday ? {weakTopic: recommendedToday.id, text: 'Відкрити тему'} : {page: 'subjects', text: 'Обрати предмет'}},
      {label: 'Досягти щоденної цілі', detail: `${todayMinutes} із ${goal} хвилин`, done: todayMinutes >= goal, action: {page: 'practice', text: 'Почати практику'}},
    ].slice(0, 4);
    const firstOpen = dailySteps.findIndex(step => !step.done);
    const plan = $('#today-plan');
    if (plan) plan.innerHTML = `<div class="today-plan-head"><b>План на сьогодні</b><span>Виконано ${dailySteps.filter(step => step.done).length} із ${dailySteps.length}</span></div>${dailySteps.map((step, index) => {
      const action = step.action.page ? `data-page="${step.action.page}"` : step.action.openLesson ? `data-open-lesson="${escapeAttr(step.action.openLesson)}"` : `data-weak-topic="${escapeAttr(step.action.weakTopic)}"`;
      const cta = step.done ? '<span class="today-step-done">Готово ✓</span>' : `<button class="lesson-link" ${action}>${index === firstOpen ? 'Почати →' : step.action.text}</button>`;
      return `<div class="today-step${step.done ? ' is-done' : ''}" data-today-step="${index}"><span class="today-step-mark" aria-hidden="true">${step.done ? '✓' : index + 1}</span><span class="today-step-copy"><b>${escapeHTML(step.label)}</b><small>${escapeHTML(step.detail)}</small></span>${cta}</div>`;
    }).join('')}`;
    $('#today-shortcuts').innerHTML = `<div class="today-shortcut"><svg aria-hidden="true"><use href="./icons.svg#cards"></use></svg><b>${cardSessionSize}</b><span>карток доступно для повторення</span></div><div class="today-shortcut"><svg aria-hidden="true"><use href="./icons.svg#chart"></use></svg><b>${checked}/${topics.length}</b><span>тем мають достатньо спроб для попередньої оцінки</span></div><div class="today-shortcut"><svg aria-hidden="true"><use href="./icons.svg#practice"></use></svg><b>${Math.max(0, goal - todayMinutes)}</b><span>хв залишилося до щоденної цілі</span></div>`;
    const courseReminder = $('#course-review-reminder');
    if (courseReminder) {
      const dueCourseReviews = ctx.courseView.dueCount();
      courseReminder.innerHTML = dueCourseReviews ? `<div class="course-today-reminder"><span>${dueCourseReviews} ${pluralUk(dueCourseReviews, ['урок чекає', 'уроки чекають', 'уроків чекають'])} на повторення</span><button class="text-button" data-page="course">Відкрити курс →</button></div>` : '';
    }
  }

  function refreshAfterAnswer() {
    if (ctx.refreshPending) return;
    ctx.refreshPending = true;
    const run = () => { ctx.refreshPending = false; updateDashboard(); ctx.renderTopics(); };
    if (globalThis.requestIdleCallback) requestIdleCallback(run, {timeout: 1500}); else setTimeout(run, 0);
  }

  return {masteryDeltaMarkup, placementDeltaMarkup, renderRecommendations, renderLearningRoute, startZeroRoute, startZeroRouteQuestions, resumeZeroRoute, finishZeroRoute, placementLead, cachedRecommendations, nextFocusTopics, renderExamResume, updateDashboard, refreshAfterAnswer};
}
