// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {showToast, $, escapeHTML, resultRing} from './dom.js';
import {taskCountLabel} from './practice_labels.js';
import {countUk, questionsFor, FORMS, scoreAnswer, responseDisplay} from './model.js';
import {buildNmt2026Practice} from './exam_builder.js';
import {estimateNmt200} from './nmt_score.js';
import {getSubject as findSubject} from './content_queries.js';
import {parseExamDraft, EXAM_DRAFT_KEY, serializeExamDraft} from './session_draft.js';

export function createExamFlow(ctx) {
  function startGeneratedExam(subject, variant) {
    ctx.cancelPendingStarts();
    const pool = ctx.generatedExamPool(subject, variant);
    if (pool.length < 10) { showToast('Для цієї добірки ще не завантажено достатньо завдань.'); return; }
    ctx.selectedSubject = subject; ctx.questionPool = pool; ctx.poolIndex = 0;
    ctx.session = {mode:'exam', examType:`generated-${subject}-${variant}`, examInfo:null, assisted:false, answered:0, correct:0, picks:{}, started:Date.now(), finished:false, timerSeconds:3600};
    $('#exam-note').hidden = false;
    $('#exam-note').textContent = `Навчальна добірка ${variant}/52 · ${ctx.EXAM_SUBJECT_LABELS[subject]} · ${taskCountLabel(pool.length)}. Рівень і ключі ще проходять ручну перевірку; це не бал НМТ.`;
    ctx.showQuestion(); ctx.requestReveal(); ctx.navigate('practice');
  }

  function examCard(mode, label, meta, generated = false, subject = '') {
    if (generated) return `<button class="exam-library-card exam-library-generated" type="button" data-generated-exam="${subject}" data-generated-variant="${mode}"><span class="exam-card-title">${label}</span><span class="exam-card-meta">${meta}</span><span class="exam-card-badge">навчальна</span></button>`;
    return `<button class="exam-library-card" type="button" data-mode="${mode}"><span class="exam-card-title">${label}</span><span class="exam-card-meta">${meta}</span></button>`;
  }

  function renderExamLibrary(filter = $('#exam-library-subject')?.value || 'all') {
    const root = $('#exam-library-sections'); if (!root) return;
    root.innerHTML = ctx.EXAM_LIBRARY_GROUPS.map(group => {
      if (group.generated) {
        // 4×52 cards would make the page ~26 000 px tall on a phone: one collapsible block per subject.
        const subjects = ['math','ukrainian','history','english'].filter(subject => filter === 'all' || filter === subject);
        return `<section class="exam-library-group"><div class="exam-library-group-heading"><h3>${group.title}</h3><span>${countUk(52 * subjects.length, ['добірка', 'добірки', 'добірок'])}</span></div><p class="muted">${group.copy}</p>${subjects.map(subject => `<details class="exam-library-sets"${filter !== 'all' ? ' open' : ''}><summary><span>${ctx.EXAM_SUBJECT_LABELS[subject]}</span><small>52 добірки · ${subject === 'math' ? '22 завдання' : '20 завдань'} · 60 хв</small></summary><div class="exam-library-grid">${Array.from({length:52}, (_, i) => examCard(String(i+1), `Добірка ${String(i+1).padStart(2,'0')}`, subject === 'math' ? '22 завдання · 60 хв' : '20 завдань · 60 хв', true, subject)).join('')}</div></details>`).join('')}</section>`;
      }
      const modes = group.modes.filter(([mode]) => { const m = mode.match(/(?:Math|English|Ukrainian|History)/)?.[0]?.toLowerCase(); return filter === 'all' || !m || m === filter; });
      return `<section class="exam-library-group"><div class="exam-library-group-heading"><h3>${group.title}</h3><span>${modes.length} варіантів</span></div><p class="muted">${group.copy}</p><div class="exam-library-grid">${modes.map(row => examCard(...row)).join('')}</div></section>`;
    }).join('');
    root.querySelectorAll('[data-generated-exam]').forEach(button => button.addEventListener('click', async () => { const subject = button.dataset.generatedExam; if (!await ctx.ensureSubjectContent(subject)) return; startGeneratedExam(subject, Number(button.dataset.generatedVariant)); }));
  }

  function startExam(examType = 'demo', studyMode = 'exam') {
    ctx.cancelPendingStarts();
    // The frozen eight-question demo stays isolated from the sourced official math set.
    const officialYear = examType.startsWith('officialMath') ? Number(examType.slice('officialMath'.length)) : null;
    const officialMath = Boolean(officialYear);
    const officialSubject = examType.startsWith('officialExam') ? examType.slice('officialExam'.length).toLowerCase() : null;
    const mockMatch = /^(mock(Math|English|Ukrainian|History))(\d+)$/.exec(examType);
    const mockSubject = mockMatch ? ({Math:'math',English:'english',Ukrainian:'ukrainian',History:'history'}[mockMatch[2]]) : null;
    const mockExam = mockMatch ? [...(ctx.content.geminiPack2?.mockExams || []), ...(ctx.content.geminiVektor1?.mockExams || [])].find(row => row.subject === mockSubject && Number(row.variant) === Number(mockMatch[3])) : null;
    if (mockMatch && !mockExam) { showToast(navigator.onLine === false ? 'Немає з’єднання: цей варіант ще не збережено на пристрої. Відкрий його один раз з інтернетом — далі він працюватиме офлайн.' : 'Не вдалося завантажити цей пробний варіант. Спробуй ще раз.'); return; }
    const subjectExam = officialSubject ? buildNmt2026Practice(officialSubject, findSubject(ctx.content, officialSubject)?.questions || []) : null;
    const officialSourceId = officialMath ? `ucocyao-nmt-${officialYear}-math-demo` : null;
    ctx.questionPool = subjectExam
      ? subjectExam.questions
      : mockExam
      ? mockExam.items.filter(q => !q.hidden && !ctx.hiddenExternalIds().has(q.id)).map(q => ({...q, subjectId: mockExam.subject}))
      : officialMath
      ? ctx.getSubject('math').questions.filter(q => q.source === officialSourceId).sort((a, b) => a.original_number - b.original_number).map(q => ({...q, subjectId: 'math'}))
      : ctx.content.subjects.flatMap(s => questionsFor('exam', s.questions).map(q => ({...q, subjectId: s.id})));
    const officialPractice = officialMath || Boolean(subjectExam) || Boolean(mockExam);
    $('#exam-note').hidden = false;
    const assisted = studyMode === 'teacher';
    // «З учителем» has no countdown: the note must not promise a timer that never starts.
    const timerText = minutes => assisted ? 'Без таймера: у режимі «З учителем» працюєш у своєму темпі.' : `Таймер — ${minutes} хвилин.`;
    const subjectLabels = {math: 'математика', ukrainian: 'українська мова', history: 'історія України', english: 'англійська мова'};
    $('#exam-note').textContent = mockExam
      ? `Пробний НМТ · ${subjectLabels[mockExam.subject] || mockExam.subject} · варіант ${mockExam.variant}: ${taskCountLabel(ctx.questionPool.length)}. ${timerText(mockExam.time_minutes)} Після завершення відкриється результат без переведення у шкалу 100–200.${mockExam.format_differs_from_nmt?.length ? ` Завдання ${mockExam.format_differs_from_nmt.join(', ')} подано в тренувальному форматі — він відрізняється від НМТ-2026.` : ''}`
      : subjectExam
      ? `Навчальний блок НМТ-2026 · ${subjectExam.title}. У завантаженому банку є ${subjectExam.questions.length} із ${subjectExam.target} позицій. ${timerText(60)} ${subjectExam.complete ? 'Це навчальна симуляція, не офіційний тест і не прогноз бала.' : 'Це неповна навчальна добірка, не повний формат і не прогноз бала.'}`
      : officialMath
      ? `Математичний блок демоваріанта УЦОЯО-${officialYear}: ${taskCountLabel(ctx.questionPool.length)}. ${timerText(60)} Це тренування на офіційних завданнях, а не прогноз вступного бала.`
      : 'Демонстраційний варіант: ' + taskCountLabel(ctx.questionPool.length) + ' із чотирьох предметів. Це не офіційний НМТ і не прогноз бала.';
    $('#exam-note').textContent += ' Можна переходити до будь-якого номера; вибрана відповідь зберігається під час переходу.';
    if (!ctx.questionPool.length) return;
    ctx.poolIndex = 0;
    ctx.session = {mode: 'exam', examType, examInfo: subjectExam, assisted, answered: 0, correct: 0, picks: {}, started: Date.now(), finished: false, timerSeconds: officialPractice && !assisted ? (mockExam?.time_minutes ? mockExam.time_minutes * 60 : 60 * 60) : 0};
    const draftKey = examDraftKey(examType, assisted);
    let savedDraft = null;
    try { savedDraft = parseExamDraft(JSON.parse(localStorage.getItem(draftKey) || 'null'), ctx.questionPool.map(q => q.id), ctx.state.participantId, ctx.content.content_version || 'unknown'); } catch { try { localStorage.removeItem(draftKey); } catch { /* storage disabled */ } }
    const begin = resume => {
      let restoredComplete = false;
      if (resume) {
        ctx.poolIndex = savedDraft.poolIndex; ctx.session.picks = savedDraft.picks; ctx.session.started = Number(savedDraft.started) || Date.now();
        ctx.session.answered = Object.keys(ctx.session.picks).length;
        if (ctx.session.answered >= ctx.questionPool.length) restoredComplete = true;
        else if (ctx.session.picks[ctx.questionPool[ctx.poolIndex]?.id] && ctx.poolIndex < ctx.questionPool.length - 1) ctx.poolIndex++;
      } else {
        try { localStorage.removeItem(draftKey); } catch { /* storage disabled */ }
        saveExamDraft();
      }
      if (officialPractice && !resume && !assisted) { const seconds = ctx.session.timerSeconds; $('#session-time').textContent = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`; }
      $('#hint-button').disabled = !assisted;
      if (assisted) $('#exam-note').textContent += ' Режим «З учителем»: підказка й розбір доступні після твоєї спроби.';
      ctx.renderSubjectCards(); ctx.showQuestion(); ctx.requestReveal();
      if (restoredComplete) finishExam();
    };
    const answeredBefore = Object.keys(savedDraft?.picks || {}).length;
    if (!savedDraft || !answeredBefore) { begin(false); return; }
    void ctx.askConfirm(`Знайдено незавершений варіант (відповідей: ${answeredBefore} з ${ctx.questionPool.length}). Продовжити з місця, де зупинився?`, {ok: 'Продовжити', cancel: 'Почати заново'}).then(begin);
  }

  let strictBarBound = false;
  function bindStrictExamBar() {
    if (strictBarBound) return;
    strictBarBound = true;
    $('#exam-strict-ref')?.addEventListener('click', () => window.vektorOpenReference?.());
    $('#exam-strict-submit')?.addEventListener('click', requestFinishExam);
    $('#exam-strict-exit')?.addEventListener('click', () => {
      if (ctx.session.mode !== 'exam' || ctx.session.finished) return;
      saveCurrentExamSelection();
      void ctx.askConfirm('Вийти із симулятора НМТ? Твої збережені відповіді й чернетка залишаться на цьому пристрої, тож зможеш продовжити пізніше.', {ok: 'Вийти з НМТ', cancel: 'Повернутися'}).then(yes => {
        if (!yes) return;
        document.body.classList.remove('exam-running', 'exam-strict');
        const bar = $('#exam-strict-bar');
        if (bar) bar.hidden = true;
        ctx.session = {mode: 'learn', answered: 0, correct: 0, picks: {}, started: Date.now()};
        ctx.questionPool = [];
        ctx.currentQuestion = null;
        ctx.navigate('practice');
      });
    });
  }

  // Phone: the exam clock sits below the question; a small sticky pill keeps it visible.
  function updateExamPill() {
    bindStrictExamBar();
    let pill = document.getElementById('exam-pill');
    const active = ctx.session.mode === 'exam' && !ctx.session.finished && ctx.questionPool.length > 1 && $('#page-practice')?.classList.contains('active');
    const strict = Boolean(active && !ctx.session.assisted);
    // A running exam hides the subject switcher: one click there used to abandon the variant.
    document.body.classList.toggle('exam-running', Boolean(active));
    document.body.classList.toggle('exam-strict', strict);
    const bar = $('#exam-strict-bar');
    if (bar) {
      bar.hidden = !strict;
      if (strict) {
        const counter = $('#exam-strict-counter');
        const timer = $('#exam-strict-time');
        const refBtn = $('#exam-strict-ref');
        if (counter) counter.textContent = `№ ${ctx.poolIndex + 1} / ${ctx.questionPool.length}`;
        if (timer) timer.textContent = $('#session-time')?.textContent || '00:00';
        if (refBtn) refBtn.hidden = (ctx.currentQuestion?.subjectId || ctx.selectedSubject) !== 'math';
      }
    }
    if (!active) { if (pill) pill.hidden = true; return; }
    if (!pill) {
      pill = document.createElement('div');
      pill.id = 'exam-pill'; pill.className = 'exam-pill'; pill.setAttribute('aria-hidden', 'true');
    }
    // In the panel flow (sticky), so it never covers the question text.
    const panel = $('#page-practice .question-panel');
    if (panel && pill.parentElement !== panel) panel.prepend(pill);
    pill.hidden = strict;
    pill.textContent = `№ ${ctx.poolIndex + 1}/${ctx.questionPool.length} · ${$('#session-time')?.textContent || ''}`;
  }

  function examDraftKey(examType, assisted = ctx.session?.assisted) {
    // Teacher mode shows answers: its draft must never be resumed as a strict exam.
    return examDraftBaseKey(examType) + (assisted ? ':teacher' : '');
  }

  function examDraftBaseKey(examType) {
    if (/^mock(Math|English|Ukrainian|History)/.test(examType)) return `${EXAM_DRAFT_KEY}:${examType}`;
    if (examType.startsWith('officialMath')) return `${EXAM_DRAFT_KEY}:official-math-${examType.slice('officialMath'.length)}`;
    if (examType.startsWith('officialExam')) return `${EXAM_DRAFT_KEY}:official-exam-${examType.slice('officialExam'.length).toLowerCase()}`;
    return EXAM_DRAFT_KEY;
  }

  function saveExamDraft() {
    if (ctx.session.mode !== 'exam' || ctx.session.finished || !ctx.questionPool.length) return;
    const draftKey = examDraftKey(ctx.session.examType);
    try { localStorage.setItem(draftKey, serializeExamDraft({participantId:ctx.state.participantId,contentVersion:ctx.content.content_version||'unknown',questionIds:ctx.questionPool.map(q=>q.id),poolIndex: ctx.poolIndex,picks:ctx.session.picks||{},started:ctx.session.started})); } catch { /* the in-memory exam still works */ }
  }

  function responseIsComplete(item, response) {
    const type = item?.type || 'single_choice';
    if (response == null) return false;
    if (type === 'short_answer') return /^\s*[-−–]?\s*\d+(?:[.,]\d+)?\s*$/.test(String(response));
    if (type === 'matching') {
      const values = Object.values(response || {}).filter(value => value !== '' && value != null);
      // On the exam each correct pair scores, so a partial matching is a valid (savable) answer.
      if (ctx.session.mode === 'exam') return values.length > 0 && new Set(values).size === values.length;
      return values.length === (item.left || []).length && new Set(values).size === values.length;
    }
    if (type === 'multiple_choice') return Array.isArray(response) && response.length === (Number(item.select) || (item.answer || []).length);
    if (type === 'ordering') return Array.isArray(response) && response.length >= 2 && !response.untouched;
    return Number.isInteger(Number(response));
  }

  function updateExamQuestionNav() {
    const nav = $('#exam-question-nav');
    if (!nav) return;
    const visible = ctx.session.mode === 'exam' && ctx.questionPool.length > 1 && !ctx.session.finished;
    nav.hidden = !visible;
    if (!visible) { nav.innerHTML = ''; return; }
    const answeredCount = ctx.questionPool.filter(item => responseIsComplete(item, ctx.session.picks?.[item.id]?.response)).length;
    // Phone: the 22–30 number grid pushed the task below the first screen; it starts folded there.
    if (ctx.examNavOpen === null) ctx.examNavOpen = !window.matchMedia?.('(max-width: 700px)').matches;
    nav.innerHTML = `<div class="exam-question-nav-head"><button type="button" class="exam-question-nav-toggle" data-exam-nav-toggle aria-expanded="${ctx.examNavOpen}" aria-controls="exam-question-grid"><span>Усі завдання</span> <small>відповідей ${answeredCount} з ${ctx.questionPool.length}</small> <span class="exam-nav-chevron" aria-hidden="true">▾</span></button><button type="button" class="secondary-button exam-finish-button" data-exam-finish>Завершити варіант</button></div>`
      + `<div id="exam-question-grid" class="exam-question-nav-body"${ctx.examNavOpen ? '' : ' hidden'}><p class="exam-question-nav-hint">Позначений номер має збережену відповідь. Натисни номер, щоб перейти до завдання.</p><div class="exam-question-grid">` + ctx.questionPool.map((item, index) => {
      const answered = responseIsComplete(item, ctx.session.picks?.[item.id]?.response);
      const current = index === ctx.poolIndex;
      return `<button type="button" class="exam-question-number${current ? ' current' : ''}${answered ? ' answered' : ''}" data-exam-jump="${index}" ${current ? 'aria-current="step"' : ''} aria-label="Завдання ${index + 1}${current ? ', поточне' : ''}${answered ? ', відповідь збережена' : ', без відповіді'}">${index + 1}</button>`;
    }).join('') + '</div></div>';
  }

  /** NMT lets you hand in the test at any moment: save the current choice, warn about blanks, finish. */
  function requestFinishExam() {
    if (ctx.session.mode !== 'exam' || ctx.session.finished) return;
    saveCurrentExamSelection();
    const unanswered = ctx.questionPool.filter(item => !ctx.session.picks?.[item.id]).length;
    if (!unanswered) { finishExam(); return; }
    void ctx.askConfirm(`Без відповіді ${countUk(unanswered, FORMS.task)}. Завершити варіант?`, {ok: 'Завершити', cancel: 'Повернутися'}).then(yes => { if (yes) finishExam(); });
  }

  function saveCurrentExamSelection() {
    if (ctx.session.mode !== 'exam' || ctx.session.answerSubmitted || !ctx.currentQuestion || !responseIsComplete(ctx.currentQuestion, ctx.selectedAnswer)) return;
    const isNewResponse = !ctx.session.picks?.[ctx.currentQuestion.id];
    ctx.session.picks ||= {};
    ctx.session.picks[ctx.currentQuestion.id] = {answer: ctx.selectedAnswer, response: ctx.selectedAnswer, seconds: Math.max(1, Math.round((Date.now() - ctx.questionClock) / 1000))};
    if (isNewResponse) ctx.session.answered++;
    ctx.session.answerSubmitted = true;
    saveExamDraft();
  }

  function jumpToExamQuestion(index) {
    if (ctx.session.mode !== 'exam' || !Number.isInteger(index) || index < 0 || index >= ctx.questionPool.length || index === ctx.poolIndex) return;
    saveCurrentExamSelection();
    ctx.poolIndex = index;
    saveExamDraft();
    ctx.showQuestion();
  }

  function finishExam() {
    // The timer can end the variant while «Завершити?» is open; a second call recorded every answer twice.
    if (ctx.session.finished) return;
    document.querySelectorAll('dialog.confirm-dialog[open]').forEach(d => { try { d.close('no'); } catch { /* already closed */ } });
    $('#exam-note').hidden = true; // the rules of a running exam are noise on the result screen
    let score = 0, selfScore = 0, maxScore = 0, fullyCorrect = 0;
    const review = [];
    const skipped = [];
    const topicScores = new Map();
    ctx.questionPool.forEach(item => {
      const pick = ctx.session.picks[item.id];
      const result = scoreAnswer(item, pick ? (pick.response ?? pick.answer) : null);
      maxScore += result.max;
      const topicRow = topicScores.get(item.topic) || {score: 0, max: 0};
      topicRow.max += result.max;
      if (!pick) { topicScores.set(item.topic, topicRow); skipped.push(item); return; }
      score += result.score;
      if (!pick.assisted) selfScore += result.score;
      if (result.correct) fullyCorrect++;
      topicRow.score += result.score; topicScores.set(item.topic, topicRow);
      if (!ctx.session.assisted) ctx.recordAnswer(item, item.subjectId, result.correct, pick.seconds, {chosen: pick.response ?? pick.answer, response: pick.response ?? pick.answer, score: result.score, max: result.max, chosenText: responseDisplay(item, pick.response ?? pick.answer), mode: 'exam'});
      if (!result.correct) review.push({item, pick, response: pick.response ?? pick.answer, result});
    });
    ctx.session.correct = fullyCorrect; ctx.session.finished = true;
    updateExamPill();
    const mockSubject = ctx.session.examType.match(/^mock(Math|English|Ukrainian|History)/)?.[1];
    const subjectTitle = mockSubject ? ({Math: 'математика', English: 'англійська мова', Ukrainian: 'українська мова', History: 'історія України'}[mockSubject]) : (ctx.session.examInfo?.title || 'НМТ');
    ctx.state.examHistory = Array.isArray(ctx.state.examHistory) ? ctx.state.examHistory : [];
    ctx.state.examHistory.push({id: `${ctx.session.examType}-${ctx.session.started}`, examType: ctx.session.examType, subjectId: ctx.questionPool[0]?.subjectId || ctx.selectedSubject, title: mockSubject ? `Пробний НМТ · варіант ${ctx.session.examType.match(/\d+$/)?.[0] || ''}` : /^generated-/.test(ctx.session.examType) ? `Навчальна добірка ${ctx.session.examType.match(/\d+$/)?.[0] || ''}` : (ctx.session.examInfo?.title || ctx.session.examType), subjectTitle, finishedAt: Date.now(), startedAt: ctx.session.started, seconds: Math.max(0, Math.floor((Date.now() - ctx.session.started) / 1000)), score, maxScore, errorQuestionIds: review.map(row => row.item.id), skippedQuestionIds: skipped.map(item => item.id)});
    ctx.state.examHistory = ctx.state.examHistory.slice(-50);
    const draftKey = examDraftKey(ctx.session.examType);
    try { localStorage.removeItem(draftKey); } catch { /* storage disabled */ }
    ctx.state.sessions++;
    ctx.saveState();
    ctx.showResultChrome();
    window.scrollTo?.({top: 0, behavior: 'auto'});
    $('#question-topic').textContent = 'РЕЗУЛЬТАТ';
    $('#question-prompt').textContent = ctx.session.examInfo
      ? `${ctx.session.examInfo.title}: ${score} із ${maxScore} тестових балів`
      : ctx.session.examType.startsWith('officialMath')
        ? 'Математичний блок завершено: ' + score + ' із ' + maxScore + ' тестових балів'
        : `Варіант завершено: ${score} із ${maxScore} тестових балів · повністю правильно ${fullyCorrect} із ${ctx.questionPool.length}`;
    $('#answer-list').innerHTML = '';
    const feedback = $('#answer-feedback');
    feedback.hidden = false; feedback.className = 'answer-feedback';
    const previous = ctx.state.attempts.filter(attempt => Number(attempt.timestamp) < ctx.session.started);
    const byTopic = [...topicScores].map(([id, row]) => '<li>' + escapeHTML(ctx.topicById(id)?.title || id) + ' — ' + row.score + '/' + row.max + ' балів</li>').join('');
    const examCompleteness = ctx.session.examInfo && !ctx.session.examInfo.complete
      ? `<p>У банку зараз ${ctx.session.examInfo.questions.length} із ${ctx.session.examInfo.target} позицій. Це неповна навчальна добірка; у ній немає оцінки за відсутні завдання.</p>` : '';
    // Practice variants shortened by hidden items cannot reach the full NMT-2026 maximum: say so plainly.
    const fullMax = {math: 32, english: 32, ukrainian: 45, history: 54}[/^mock(Math|English|Ukrainian|History)/.exec(ctx.session.examType || '')?.[1]?.toLowerCase()];
    const shortenedNote = fullMax && maxScore < fullMax ? `<p class="muted">Цей пробний варіант скорочено: частину завдань приховано до перевірки, тому максимум — ${maxScore} замість ${fullMax} балів НМТ-2026. Порівнюй відсоток, а не суму балів.</p>` : '';
    const skippedCount = ctx.questionPool.length - Object.keys(ctx.session.picks || {}).length;
    const assistedCount = Object.values(ctx.session.picks || {}).filter(p => p.assisted).length;
    const examSubjectId = ctx.questionPool[0]?.subjectId || ctx.selectedSubject;
    const nmtEstimate = estimateNmt200(examSubjectId, score, maxScore);
    const totalSec = Math.max(1, Math.floor((Date.now() - ctx.session.started) / 1000));
    const avgSec = Math.round(totalSec / Math.max(1, ctx.questionPool.length));
    const nmtBadgeMarkup = nmtEstimate
      ? `<div class="nmt-score-card panel"><div><span class="eyebrow">ШКАЛА НМТ 100–200 (ОРІЄНТОВНО)</span><strong>${nmtEstimate.passed ? `${nmtEstimate.score200} / 200` : 'Поріг не пройдено'}</strong></div><p class="muted">${nmtEstimate.passed ? `За таблицею УЦОЯО (${nmtEstimate.scaledRaw} із ${nmtEstimate.maxRaw} тест. балів${nmtEstimate.scaledFromShort ? ', перераховано пропорційно' : ''}).` : `Потрібно щонайменше ${nmtEstimate.minRaw} із ${nmtEstimate.maxRaw} балів для подолання порогу.`} Середній темп: <b>${avgSec} с</b> на завдання.</p></div>`
      : '';
    feedback.innerHTML = resultRing(score, maxScore, 'Пробний варіант') + nmtBadgeMarkup + shortenedNote + ctx.masteryDeltaMarkup([...topicScores.keys()], ctx.session.started) + '<p>Загальний результат: ' + score + '/' + maxScore + '. Самостійно: ' + selfScore + '/' + maxScore + (assistedCount ? `; із допомогою — ${assistedCount} завд.` : '') + `${skippedCount ? `. Без відповіді: ${countUk(skippedCount, FORMS.task)}` : ''}. Це орієнтовна оцінка за таблицею УЦОЯО.</p>` + examCompleteness + '<h3>Результат за темами</h3><ul>' + byTopic + '</ul>' +
      `<div class="exam-result-actions"><button class="secondary-button" data-page="home">На головну</button><button class="primary-button" id="exam-practice-weak">Відпрацювати слабкі теми →</button>${review.length ? '<span class="muted">Нижче — розбір відповідей, які варто повторити.</span>' : (skipped.length ? `<span class="muted">Помилок серед відповідей немає, але без відповіді залишилось ${countUk(skipped.length, FORMS.task)}.</span>` : '<span class="muted">Чудова робота: у цьому варіанті помилок немає.</span>')}</div>` +
      (review.length ? '<h3>Помилки та пояснення</h3>' + review.map(row => ctx.errorReviewMarkup(row.item, row.response, row.result.score, row.result.max, previous)).join('') : (skipped.length ? '' : '<p>Усі відповіді правильні.</p>')) + (skipped.length ? `<h3>Без відповіді (${skipped.length})</h3><ol class="exam-skipped">${skipped.map(item => `<li>${escapeHTML(String(item.prompt || '').slice(0, 160))}</li>`).join('')}</ol>` : '');
    $('#submit-answer').hidden = true; $('#next-question').hidden = false;
    $('#exam-practice-weak')?.addEventListener('click', () => {
      const weakestTopic = [...topicScores.entries()].sort((a, b) => (a[1].score / Math.max(1, a[1].max)) - (b[1].score / Math.max(1, b[1].max)))[0]?.[0] || '';
      ctx.startWeakPractice?.(weakestTopic, examSubjectId);
    });
    $('#next-question').textContent = 'Пройти ще раз ↻';
    $('#question-progress').style.setProperty('--progress', '1');
    ctx.updateSessionPanel();
    updateExamQuestionNav();
    ctx.refreshAfterAnswer();
  }

  async function startExamErrorReview(historyId) {
    ctx.cancelPendingStarts();
    const record = (ctx.state.examHistory || []).find(row => row.id === historyId);
    const reviewIds = [...(record?.errorQuestionIds || []), ...(record?.skippedQuestionIds || [])];
    if (!reviewIds.length) { showToast('У цьому варіанті немає помилок чи пропущених завдань.'); return; }
    // Mock-exam items live outside the subject banks: load the subject's mocks and search them too.
    const subject = record.subjectId || record.subject;
    if (subject) {
      await ctx.ensureSubjectContent(subject);
      if (subject === 'math') {
        await ctx.ensureGeneratedMathContent?.();
        await ctx.ensureSubjectOfficialContent?.('math');
      }
      await ctx.content.ensureVektor1Mocks?.(subject);
      await ctx.content.ensureGeminiPack2Mocks?.(subject);
    }
    const mockItems = [...(ctx.content.geminiPack2?.mockExams || []), ...(ctx.content.geminiVektor1?.mockExams || [])].flatMap(exam => (exam.items || []).map(q => ({...q, subjectId: exam.subject})));
    const byId = new Map([...mockItems, ...ctx.allQuestions()].map(q => [q.id, q]));
    ctx.questionPool = reviewIds.map(id => byId.get(id)).filter(Boolean).map(q => ({...q, subjectId: q.subjectId || ctx.topicById(q.topic)?.subjectId}));
    if (!ctx.questionPool.length) { showToast('Помилки цього варіанта більше не завантажені.'); return; }
    ctx.selectedSubject = ctx.questionPool[0].subjectId || ctx.selectedSubject;
    ctx.poolIndex = 0; ctx.session = {mode: 'learn', answered: 0, correct: 0, picks: {}, started: Date.now(), finite: true};
    ctx.setMode('learn');
    const skippedCount = (record.skippedQuestionIds || []).filter(id => byId.has(id)).length;
    $('#exam-note').hidden = false;
    $('#exam-note').textContent = `Розбір: ${record.title || 'пробний варіант'} — ${countUk(ctx.questionPool.length, FORMS.task)}${skippedCount ? `, з них без відповіді: ${skippedCount}` : ''}. Після кожної відповіді одразу видно розбір.`;
    ctx.showQuestion(); ctx.requestReveal(); ctx.navigate('practice');
  }

  return {startGeneratedExam, examCard, renderExamLibrary, startExam, updateExamPill, examDraftKey, examDraftBaseKey, saveExamDraft, responseIsComplete, updateExamQuestionNav, requestFinishExam, saveCurrentExamSelection, jumpToExamQuestion, finishExam, startExamErrorReview};
}
