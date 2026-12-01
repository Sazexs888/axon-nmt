// Вектор — browser client of the research prototype.
// Content comes from ../data/seed_content.json (single source shared with the API).
// Learner-model maths lives in model.js; this file only handles state and UI.
import {createInit} from './app_init.js';
import {createScreenHelpers} from './app_screens.js';
import {createStorageAndPreferences} from './app_storage_prefs.js';
import {createDelegatedEvents} from './app_events_delegated.js';
import {createSettingsEvents} from './app_events_settings.js';
import {createStudyEvents} from './app_events_study.js';
import {createRevealFlow} from './app_reveal.js';
import {createPracticeFlow} from './app_practice_flow.js';
import {createPracticeStarts} from './app_practice_start.js';
import {createExamFlow} from './app_exam.js';
import {createNavigation} from './app_navigation.js';
import {createDashboard} from './views/dashboard.js';
import {createOnboarding} from './app_onboarding.js';
import {createContentAccess} from './app_content.js';
import {createPilotUi} from './app_pilot_ui.js';
import {pluralUk, hypothesisText, activitySummary, hasPurpose, attemptAnswerLabel, responseDisplay, bktUpdate, confidenceLabel, filterErrorLog, planDiagnostic, replayAttempts, misconceptionForResponse} from './model.js';
import {createStateStore} from './state_store.js';
import {createPilotCloud} from './pilot_cloud.js';
import {PILOT_CLOUD} from './pilot_config.js';
import {choosePlacementQuestion, placementShouldStop, placementPoolIsSufficient} from './placement.js';
import {createCardsController} from './cards.js';
import {createVocabView} from './vocab_view.js';
import {scheduleTelemetrySync} from './telemetry.js';
import {formatNumericOption} from './math_render.js';
import {$, $$, percent, escapeHTML, escapeAttr, resultRing, emptyStateMarkup, showToast} from './dom.js';
import {subjectColors, glyphs, MODE_LABELS, defaultState} from './app_state.js';
import {playFeedbackSound as playSound, createAmbientSoundController} from './sound.js';
import {allTopics as listTopics, getSubject as findSubject, topicById as findTopic} from './content_queries.js';
import {createFeedbackRenderer} from './feedback.js';
import {createQuizRenderer} from './quiz.js';
import {createQuestionResponseRenderer} from './question_response.js';
import {createPlacementController} from './placement_ui.js';
import {createDiagnosticView} from './views/diagnostics.js';
import {createErrorLogView} from './views/error_log.js';
import {createLessonView} from './views/lesson.js';
import {createProgressView} from './views/progress.js';
import {createSubjectsView} from './views/subjects.js';
import {createSubjectHubView} from './views/subject_hub.js';
import {createKnowledgeMap} from './views/knowledge_map.js';
import {createCourse} from './course.js';

// Shared state for the modules split out of this file (task 66, stage 3): live getters/setters,
// so the extracted functions read and write exactly the same variables as before.
const ctx = {
  get EXAM_LIBRARY_GROUPS() { return EXAM_LIBRARY_GROUPS; }, get EXAM_SUBJECT_LABELS() { return EXAM_SUBJECT_LABELS; }, get LEVEL_WORDS() { return LEVEL_WORDS; },
  get NARROW() { return NARROW; }, get ONBOARDING_STEPS() { return ONBOARDING_STEPS; }, get REPORT_TYPES() { return REPORT_TYPES; },
  get activeDiagnosticHypothesis() { return activeDiagnosticHypothesis; }, set activeDiagnosticHypothesis(value) { activeDiagnosticHypothesis = value; },
  get activeViewTransition() { return activeViewTransition; }, set activeViewTransition(value) { activeViewTransition = value; },
  get allContentReady() { return allContentReady; }, set allContentReady(value) { allContentReady = value; }, get allFlashcards() { return allFlashcards; },
  get allQuestions() { return allQuestions; }, get allTopics() { return allTopics; }, get ambientSound() { return ambientSound; }, get applyLocationRoute() { return applyLocationRoute; },
  get applyPreferences() { return applyPreferences; }, get askConfirm() { return askConfirm; }, get attachGeneratedVektor1Cards() { return attachGeneratedVektor1Cards; },
  get attemptStorageMode() { return attemptStorageMode; }, set attemptStorageMode(value) { attemptStorageMode = value; },
  get attemptStorageReady() { return attemptStorageReady; }, set attemptStorageReady(value) { attemptStorageReady = value; },
  get attemptStore() { return attemptStore; }, set attemptStore(value) { attemptStore = value; }, get backfillPilotCloud() { return backfillPilotCloud; },
  get bindEventsA() { return bindEventsA; }, get bindEventsB() { return bindEventsB; }, get bindEventsC() { return bindEventsC; }, get bindEventsD() { return bindEventsD; },
  get bindEventsE() { return bindEventsE; }, get bkt() { return bkt; }, set bkt(value) { bkt = value; }, get cancelPendingStarts() { return cancelPendingStarts; },
  get cards() { return cards; }, get clearErrorLog() { return clearErrorLog; }, get completeErrorLogContent() { return completeErrorLogContent; },
  get completeOnboarding() { return completeOnboarding; }, get content() { return content; }, set content(value) { content = value; }, get courseView() { return courseView; },
  get createPlacement() { return createPlacement; }, get currentQuestion() { return currentQuestion; }, set currentQuestion(value) { currentQuestion = value; },
  get detailedMarkup() { return detailedMarkup; }, get diagnosticNextStep() { return diagnosticNextStep; }, get difficultyLevel() { return difficultyLevel; }, get ensureAllOfficialContent() { return ensureAllOfficialContent; },
  get ensureEnglishVocabularyContent() { return ensureEnglishVocabularyContent; }, get ensureGeneratedMathContent() { return ensureGeneratedMathContent; },
  get ensureNextProbe() { return ensureNextProbe; }, get ensureSubjectContent() { return ensureSubjectContent; }, get ensureSubjectOfficialContent() { return ensureSubjectOfficialContent; },
  get errorReviewMarkup() { return errorReviewMarkup; }, get examNavOpen() { return examNavOpen; }, set examNavOpen(value) { examNavOpen = value; },
  get exportPilotFile() { return exportPilotFile; }, get finishExam() { return finishExam; }, get finishPracticeCollection() { return finishPracticeCollection; },
  get finishZeroRoute() { return finishZeroRoute; }, get flipScheduledCard() { return flipScheduledCard; }, get generatedExamPool() { return generatedExamPool; },
  get getMastery() { return getMastery; }, get getSubject() { return getSubject; }, get goLessonStep() { return goLessonStep; },
  get handlingLocation() { return handlingLocation; }, set handlingLocation(value) { handlingLocation = value; }, get hiddenExternalIds() { return hiddenExternalIds; },
  get inEmbeddedFrame() { return inEmbeddedFrame; }, get initializeAttemptStorage() { return initializeAttemptStorage; }, get isNarrow() { return isNarrow; },
  get jumpToExamQuestion() { return jumpToExamQuestion; }, get knowledgeMap() { return knowledgeMap; },
  get knowledgeMapSubject() { return knowledgeMapSubject; }, set knowledgeMapSubject(value) { knowledgeMapSubject = value; }, get learnerAttempts() { return learnerAttempts; },
  get learnerTopics() { return learnerTopics; }, get lessonView() { return lessonView; }, set lessonView(value) { lessonView = value; }, get loadState() { return loadState; },
  get localDayKey() { return localDayKey; }, get masteryDeltaMarkup() { return masteryDeltaMarkup; }, get maybeRecordRecommendationShown() { return maybeRecordRecommendationShown; },
  get motionIsReduced() { return motionIsReduced; }, get navEpoch() { return navEpoch; }, set navEpoch(value) { navEpoch = value; }, get navigate() { return navigate; },
  get nextQuestion() { return nextQuestion; }, get onboardingStep() { return onboardingStep; }, set onboardingStep(value) { onboardingStep = value; },
  get openDiagnostic() { return openDiagnostic; }, get openLesson() { return openLesson; }, get openSubjectHub() { return openSubjectHub; },
  get pendingAttemptWrites() { return pendingAttemptWrites; }, get pendingExamType() { return pendingExamType; }, set pendingExamType(value) { pendingExamType = value; },
  get pendingReveal() { return pendingReveal; }, set pendingReveal(value) { pendingReveal = value; }, get pilotCloud() { return pilotCloud; },
  get pilotFlushTimer() { return pilotFlushTimer; }, set pilotFlushTimer(value) { pilotFlushTimer = value; }, get pilotRequested() { return pilotRequested; },
  get placement() { return placement; }, set placement(value) { placement = value; }, get playFeedbackSound() { return playFeedbackSound; },
  get poolIndex() { return poolIndex; }, set poolIndex(value) { poolIndex = value; }, get practiceRequest() { return practiceRequest; }, set practiceRequest(value) { practiceRequest = value; },
  get practiceStarting() { return practiceStarting; }, set practiceStarting(value) { practiceStarting = value; },
  get progressSubjectFilter() { return progressSubjectFilter; }, set progressSubjectFilter(value) { progressSubjectFilter = value; }, get progressView() { return progressView; },
  get questionById() { return questionById; }, get questionClock() { return questionClock; }, set questionClock(value) { questionClock = value; },
  get questionIndex() { return questionIndex; }, set questionIndex(value) { questionIndex = value; },
  get questionPool() { return questionPool; }, set questionPool(value) { questionPool = value; }, get questionResponseRenderer() { return questionResponseRenderer; },
  get queuePilotAttempt() { return queuePilotAttempt; }, get quizResults() { return quizResults; }, set quizResults(value) { quizResults = value; },
  get rateScheduledCard() { return rateScheduledCard; }, get recommendationCache() { return recommendationCache; }, set recommendationCache(value) { recommendationCache = value; },
  get recommendationEvents() { return recommendationEvents; }, set recommendationEvents(value) { recommendationEvents = value; },
  get recommendationObservers() { return recommendationObservers; }, get recordAnswer() { return recordAnswer; }, get recordRecommendationEvent() { return recordRecommendationEvent; },
  get refreshAfterAnswer() { return refreshAfterAnswer; }, get refreshPending() { return refreshPending; }, set refreshPending(value) { refreshPending = value; },
  get renderActivityAndAchievements() { return renderActivityAndAchievements; }, get renderAttemptStorageStatus() { return renderAttemptStorageStatus; },
  get renderCards() { return renderCards; }, get renderDiagnosticCenter() { return renderDiagnosticCenter; }, get renderErrorLog() { return renderErrorLog; },
  get renderExamLibrary() { return renderExamLibrary; }, get renderHistory() { return renderHistory; }, get renderLastPlacement() { return renderLastPlacement; },
  get renderLearningRoute() { return renderLearningRoute; }, get renderLesson() { return renderLesson; }, get renderMastery() { return renderMastery; },
  get renderOnboardingStep() { return renderOnboardingStep; }, get renderPilotStatus() { return renderPilotStatus; }, get renderPlanner() { return renderPlanner; },
  get renderQuiz() { return renderQuiz; }, get renderSearch() { return renderSearch; }, get renderSubjectCards() { return renderSubjectCards; },
  get renderSummaries() { return renderSummaries; }, get renderTopics() { return renderTopics; }, get repairState() { return repairState; },
  get requestFinishExam() { return requestFinishExam; }, get requestReveal() { return requestReveal; }, get responseIsComplete() { return responseIsComplete; },
  get resumeZeroRoute() { return resumeZeroRoute; }, get revealAnswer() { return revealAnswer; }, get revealQuestion() { return revealQuestion; },
  get revealScheduledCard() { return revealScheduledCard; }, get saveCurrentExamSelection() { return saveCurrentExamSelection; }, get saveExamDraft() { return saveExamDraft; },
  get saveState() { return saveState; }, get saveTextFile() { return saveTextFile; }, get scheduleTimedThemeRefresh() { return scheduleTimedThemeRefresh; },
  get selectedAnswer() { return selectedAnswer; }, set selectedAnswer(value) { selectedAnswer = value; },
  get selectedSubject() { return selectedSubject; }, set selectedSubject(value) { selectedSubject = value; }, get session() { return session; }, set session(value) { session = value; },
  get sessionClock() { return sessionClock; }, set sessionClock(value) { sessionClock = value; }, get setMode() { return setMode; }, get setupStateChannel() { return setupStateChannel; },
  get setupSusDialog() { return setupSusDialog; }, get showHint() { return showHint; }, get showLoadError() { return showLoadError; }, get showQuestion() { return showQuestion; },
  get showResultChrome() { return showResultChrome; }, get speakScheduledEnglishCard() { return speakScheduledEnglishCard; }, get startClozeGame() { return startClozeGame; },
  get startDailyChallenge() { return startDailyChallenge; }, get startExam() { return startExam; }, get startExamErrorReview() { return startExamErrorReview; },
  get startGeneratedExam() { return startGeneratedExam; }, get startLightningGame() { return startLightningGame; }, get startOfficialTopicPractice() { return startOfficialTopicPractice; },
  get startOfficialYearPractice() { return startOfficialYearPractice; }, get startPairGame() { return startPairGame; }, get startPractice() { return startPractice; },
  get startTopicMini() { return startTopicMini; }, get startTopicTest() { return startTopicTest; }, get startTypedGame() { return startTypedGame; },
  get startWeakPractice() { return startWeakPractice; }, get startZeroRoute() { return startZeroRoute; }, get startZeroRouteQuestions() { return startZeroRouteQuestions; },
  get state() { return state; }, set state(value) { state = value; }, get stateChannel() { return stateChannel; }, set stateChannel(value) { stateChannel = value; },
  get emailAuth() { return emailAuth; }, set emailAuth(v) { emailAuth = v; },
  get stateStore() { return stateStore; }, get stopCardGame() { return stopCardGame; }, get storageGet() { return storageGet; }, get subjectHubView() { return subjectHubView; }, get vocabView() { return vocabView; },
  get syncSidebar() { return syncSidebar; }, get timedThemeRefresh() { return timedThemeRefresh; }, set timedThemeRefresh(value) { timedThemeRefresh = value; },
  get titleObserver() { return titleObserver; }, set titleObserver(value) { titleObserver = value; }, get toggleQuestionReport() { return toggleQuestionReport; },
  get topicById() { return topicById; }, get updateDashboard() { return updateDashboard; }, get updateExamPill() { return updateExamPill; },
  get updateExamQuestionNav() { return updateExamQuestionNav; }, get updateSessionPanel() { return updateSessionPanel; },
};
// @ctx-modules
const {bindEvents, init} = createInit(ctx);
const {openLesson, goLessonStep, openDiagnostic, completeErrorLogContent, renderLastPlacement, askConfirm, clearErrorLog} = createScreenHelpers(ctx);
const {setupStateChannel, initializeAttemptStorage, renderAttemptStorageStatus, applyPreferences, scheduleTimedThemeRefresh} = createStorageAndPreferences(ctx);
const {bindEventsE} = createDelegatedEvents(ctx);
const {bindEventsC, bindEventsD} = createSettingsEvents(ctx);
const {bindEventsA, bindEventsB} = createStudyEvents(ctx);
const {persistAttempt, recordAnswer, requestReveal, revealQuestion, revealAnswer, lessonOrPracticeButton, afterWrongAnswer} = createRevealFlow(ctx);
const {showQuestion, updateSessionPanel, renderQuestionResponse, openQuestionImage, nextQuestion, showResultChrome, finishPracticeCollection, showHint, toggleQuestionReport, syncReportButton} = createPracticeFlow(ctx);
const {startOfficialYearPractice, startOfficialTopicPractice, startWeakPractice, startTopicMini, startTopicTest, cancelPendingStarts, startPractice} = createPracticeStarts(ctx);
const {startGeneratedExam, examCard, renderExamLibrary, startExam, updateExamPill, examDraftKey, examDraftBaseKey, saveExamDraft, responseIsComplete, updateExamQuestionNav, requestFinishExam, saveCurrentExamSelection, jumpToExamQuestion, finishExam, startExamErrorReview} = createExamFlow(ctx);
const {openSubjectHub, syncSidebar, performNavigation, motionIsReduced, navigate, applyLocationRoute, setMode} = createNavigation(ctx);
const {masteryDeltaMarkup, placementDeltaMarkup, renderRecommendations, renderLearningRoute, startZeroRoute, startZeroRouteQuestions, resumeZeroRoute, finishZeroRoute, placementLead, cachedRecommendations, nextFocusTopics, renderExamResume, updateDashboard, refreshAfterAnswer} = createDashboard(ctx);
const {showLoadError, renderOnboardingStep, showOnboardingError, onboardingProblem, completeOnboarding} = createOnboarding(ctx);
const {ensureSubjectOfficialContent, hiddenExternalIds, difficultyLevel, fitsNmtMathFormat, toNmtMathFormat, generatedExamPool, questionIndexFor, allQuestions, questionById, ensureSubjectContent, ensureGeneratedMathContent, ensureAllOfficialContent, ensureEnglishVocabularyContent, attachGeneratedVektor1Cards} = createContentAccess(ctx);
const {schedulePilotFlush, queuePilotAttempt, backfillPilotCloud, recordRecommendationEvent, maybeRecordRecommendationShown, saveTextFile, exportPilotFile, renderPilotStatus, applyPilotCloudCopy, setupSusDialog} = createPilotUi(ctx);

let content = {subjects: []};
let bkt = null; // set only from content.models.bkt in init(); no fallback numbers
let state = defaultState();
const ambientSound = createAmbientSoundController({onState: active => {
  if (state.soundscape) state.soundscape.enabled = active !== 'off';
  const button = document.querySelector('#soundscape-toggle');
  if (button) { button.textContent = active === 'off' ? 'Увімкнути фоновий звук' : 'Зупинити фоновий звук'; button.setAttribute('aria-pressed', String(active !== 'off')); }
  saveState();
}});
let selectedSubject = 'math';
let progressSubjectFilter = 'all';
let onboardingStep = 0;
let currentQuestion = null;
let selectedAnswer = null;
let questionPool = [];
let poolIndex = 0;
let session = {mode: 'learn', answered: 0, correct: 0, started: Date.now()};
let placement = null;
let questionClock = Date.now();
let toastTimer;
let attemptStore = null;
let attemptStorageMode = 'starting';
let attemptStorageReady = false;
const pendingAttemptWrites = [];
let recommendationEvents = [];
const recommendationObservers = new WeakMap();
let stateChannel = null;
let sessionClock = null;
let pendingExamType = null;
// Accept both /app/?pilot=1#/home and the hash form #/home?pilot=1 teachers tend to paste.
const pilotRequested = new URLSearchParams(location.search).get('pilot') === '1' || new URLSearchParams(location.hash.split('?')[1] || '').get('pilot') === '1';
const pilotCloud = createPilotCloud({config: PILOT_CLOUD});
let pilotFlushTimer = null;
window.addEventListener('online', () => schedulePilotFlush(500));
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') schedulePilotFlush(0); });
setInterval(() => { if (pilotCloud.status().pending) schedulePilotFlush(0); }, 60000);
document.addEventListener('vektor:reference', () => { if (session.mode !== 'exam' || session.assisted) session.helpUsed = true; });

// Inside an embedded, sandboxed frame (the in-chat preview) the browser silently blocks downloads and
// printing. Say so and offer the clipboard instead of a button that appears to do nothing.
const inEmbeddedFrame = (() => { try { return window.self !== window.top; } catch { return true; } })();

// ---------- helpers ----------
function playFeedbackSound(correct) { playSound(correct, state.sound, state.soundStyle); }
function allTopics() { return listTopics(content); }
function learnerTopics() {
  const selected = new Set(Array.isArray(state.selectedSubjects) && state.selectedSubjects.length ? state.selectedSubjects : ['math', 'english', 'ukrainian', 'history']);
  return allTopics().filter(topic => selected.has(topic.subjectId));
}
function getSubject(id) { return findSubject(content, id); }
function topicById(id) { return findTopic(content, id); }
/** {p, n}: n = number of observations; n === 0 means "no data yet", p is only the model prior. */
let pilotMasteryCache = {signature: '', values: {}};
function learnerAttempts() {
  return state.pilot?.enabled ? state.attempts.filter(attempt => String(attempt.participantId || '').toUpperCase() === state.pilot.code) : state.attempts;
}
function getMastery(topic) {
  if (!state.pilot?.enabled) return state.mastery[topic.id] || {p: bkt.p_init, n: 0};
  const attempts = learnerAttempts();
  const signature = `${state.pilot.code}|${attempts.length}|${attempts[0]?.id || ''}`;
  if (pilotMasteryCache.signature !== signature) pilotMasteryCache = {signature, values: replayAttempts(attempts, bkt)};
  return pilotMasteryCache.values[topic.id] || {p: bkt.p_init, n: 0};
}

function createPlacement() {
  return createPlacementController({allQuestions, content, bkt, hasPurpose, placementPoolIsSufficient, placementShouldStop, choosePlacementQuestion,
    topicById, $, escapeHTML, percent, pluralUk, resultRing, placementDeltaMarkup, bktUpdate,
    recordAnswer, saveState, refreshAfterAnswer, renderQuiz, getState: () => state});
}

// ---------- persistence ----------
const stateStore = createStateStore({topicById, notify: message => stateChannel?.postMessage(message)});
function storageGet(key) { return stateStore.storageGet(key); }
function loadState() { return stateStore.loadState(); }
function repairState(loaded) { return stateStore.repairState(loaded); }
let emailAuth = null;
function saveState() { const ok = stateStore.saveState(state); scheduleTelemetrySync(state); emailAuth?.scheduleCloudSync(); return ok; }

let timedThemeRefresh = null;

// ---------- subjects & topics ----------
function renderSubjectCards() {
  subjectsView.renderSubjectCards();
  $$('[data-practice-subject]').forEach(b => b.addEventListener('click', async () => { if (!await ensureSubjectContent(b.dataset.practiceSubject)) return; setMode('learn'); startPractice(b.dataset.practiceSubject); }));
}
function renderTopics() { return subjectsView.renderTopics(); }

let knowledgeMapSubject = 'math';
const knowledgeMap = createKnowledgeMap({$, getContent: () => content, getMastery, getSubjectId: () => knowledgeMapSubject, escapeHTML, escapeAttr, percent});
function renderMastery() { const result = progressView.renderMastery(); knowledgeMap.render(); return result; }
function renderActivityAndAchievements() { return progressView.renderActivityAndAchievements(); }
function renderHistory() { return progressView.renderHistory(); }
/**
 * Recommendations were recomputed 3× per home render (≈0.5 s on a weak phone). They change only with a new
 * attempt, another variant/topic set or the passage of time, so reuse the result for 30 s within one state.
 */
let recommendationCache = {key: '', at: 0, value: []};
// After each answer the home and topic screens (usually hidden at that moment) were redrawn synchronously,
// delaying feedback by ~0.5 s on weak phones. Coalesce into one redraw when the browser is idle.
let refreshPending = false;
const {detailedMarkup, errorReviewMarkup} = createFeedbackRenderer({
  getContent: () => content,
  getState: () => state,
  topicById,
  questionById: id => allQuestions().find(q => q.id === id),
  lessonOrPracticeButton,
  escapeHTML,
  responseDisplay,
  misconceptionForResponse,
});
const quizRenderer = createQuizRenderer({
  escapeHTML, topicById, formatNumericOption, showToast,
  getState: () => state, playFeedbackSound, detailedMarkup, errorReviewMarkup,
});
const questionResponseRenderer = createQuestionResponseRenderer({
  $, getContent: () => content, getSelectedAnswer: () => selectedAnswer,
  setSelectedAnswer: value => { selectedAnswer = value; }, escapeHTML,
  formatNumericOption, openQuestionImage,
});
const diagnosticView = createDiagnosticView({
  $, getState: () => state, topicById, questionById,
  attemptAnswerLabel, escapeHTML, hypothesisText, emptyStateMarkup,
  lessonOrPracticeButton,
});
const errorLogView = createErrorLogView({
  $, getContent: () => content, getState: () => state, allTopics,
  topicById, questionById, fillSelect, filterErrorLog, escapeHTML, escapeAttr,
  emptyStateMarkup, attemptAnswerLabel, hypothesisText, responseDisplay,
  modeLabels: MODE_LABELS, lessonOrPracticeButton, pluralUk,
});
const lessonScreen = createLessonView({
  $, getLessonView: () => lessonView, getContent: () => content,
  getState: () => state, topicById, questionById, hasPurpose,
  escapeHTML, escapeAttr, renderQuiz,
  recordAnswer, afterWrongAnswer, saveState, refreshAfterAnswer,
});
const progressView = createProgressView({
  $, getState: () => state, getContent: () => content, emptyStateMarkup,
  allTopics, getProgressSubject: () => progressSubjectFilter, getMastery, confidenceLabel, percent, escapeHTML, escapeAttr,
  pluralUk, activitySummary, topicById, getSubject,
});
const subjectsView = createSubjectsView({
  $, getContent: () => content, getSelectedSubject: () => selectedSubject,
  getSession: () => session, subjectColors, glyphs, getMastery, allTopics,
  getSubject, confidenceLabel, pluralUk, percent, escapeHTML, escapeAttr,
  hasPurpose, getChosenSubjects: () => (Array.isArray(state.selectedSubjects) && state.selectedSubjects.length ? state.selectedSubjects : null),
  isSubjectLoaded: id => !content.isSubjectLoaded || content.isSubjectLoaded(id),
});
const subjectHubView = createSubjectHubView({$, escapeHTML, escapeAttr, subjectColors, glyphs, pluralUk});
const courseView = createCourse({root: $('#course-content'), getState: () => state, saveState, onProgress: () => updateDashboard(), onSubjectChange: id => { selectedSubject = id; }});

function localDayKey(now = new Date()) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}
let quizResults = [];
const cards = createCardsController({
  getContent: () => content,
  getState: () => state,
  isPilotRequested: () => pilotRequested,
  allQuestions,
  topicById,
  localDayKey,
  $, $$, escapeHTML, showToast, saveState, pluralUk,
});
const vocabView = createVocabView({$, $$, escapeHTML, escapeAttr, getState: () => state, saveState, cards});
const {allFlashcards, renderCards, renderDailyChallenge, stopCardGame, startPairGame, startLightningGame, startTypedGame, startClozeGame, startDailyChallenge,
  revealScheduledCard, flipScheduledCard, rateScheduledCard, speakScheduledEnglishCard} = cards;
import {createLearningTools} from './learning_tools.js';
const learningTools = createLearningTools({
  getContent: () => content, getState: () => state, saveState, allTopics, topicById, allFlashcards, questionById, getSubject, lessonOrPracticeButton,
  $, $$, escapeHTML, pluralUk, getMastery, startPractice: (...args) => startPractice(...args), navigate, showToast,
});
const {renderSummaries, renderPlanner, renderSearch} = learningTools;
// ---------- navigation ----------
// On the narrow layout the closed menu is moved off-screen.
const NARROW = window.matchMedia('(max-width: 850px)');
const isNarrow = () => NARROW.matches;
let handlingLocation = false;
let activeDiagnosticHypothesis = '';

let titleObserver = null;
let activeViewTransition = null;

/** Bumped on every navigation: a slow load started on an old screen must not drag the learner back. */
let navEpoch = 0;

const EXAM_SUBJECT_LABELS = {math: 'Математика', ukrainian: 'Українська мова', history: 'Історія України', english: 'Англійська мова'};
const EXAM_LIBRARY_GROUPS = [
  {id: 'official', title: 'Офіційні демоваріанти', copy: 'Матеріали УЦОЯО для знайомства з форматом.', modes: [['officialExamMath','Математика 2026','22 завдання · 60 хв'],['officialExamUkrainian','Українська мова 2026','30 завдань · 60 хв'],['officialExamHistory','Історія України 2026','23 завдання · 60 хв'],['officialExamEnglish','Англійська мова 2026','20 завдань · 60 хв'],['officialMath2023','Банк математики 2023','22 завдання'],['officialMath2024','Банк математики 2024','22 завдання'],['officialMath2026','Банк математики 2026','22 завдання']]},
  {id: 'mock', title: 'Пробні блоки', copy: 'Варіанти у форматі НМТ: перед стартом бачиш кількість завдань і час. Результат — у тестових балах та за орієнтовною шкалою НМТ 100–200.', modes: [['mockMath1','Математика · варіант 1','22 завдання · 60 хв'],['mockMath2','Математика · варіант 2','22 завдання · 60 хв'],['mockMath3','Математика · варіант 3','22 завдання · 60 хв'],['mockMath4','Математика · варіант 4','22 завдання · 60 хв'],['mockMath5','Математика · варіант 5','22 завдання · 60 хв'],['mockMath6','Математика · варіант 6','22 завдання · 60 хв'],['mockEnglish1','Англійська · варіант 1','20 завдань · 60 хв'],['mockEnglish2','Англійська · варіант 2','20 завдань · 60 хв'],['mockEnglish3','Англійська · варіант 3','20 завдань · 60 хв'],['mockEnglish4','Англійська · варіант 4','20 завдань · 60 хв'],['mockEnglish5','Англійська · варіант 5','20 завдань · 60 хв'],['mockUkrainian1','Українська · варіант 1','29 завдань · 60 хв'],['mockUkrainian2','Українська · варіант 2','28 завдань · 60 хв'],['mockUkrainian3','Українська · варіант 3','27 завдань · 60 хв'],['mockHistory1','Історія · варіант 1','29 завдань · 60 хв'],['mockHistory2','Історія · варіант 2','28 завдань · 60 хв'],['mockHistory3','Історія · варіант 3','29 завдань · 60 хв'],['mockHistory4','Історія · варіант 4','29 завдань · 60 хв'],['mockHistory5','Історія · варіант 5','26 завдань · 60 хв']]},
  {id: 'sets', title: 'Тематичні добірки', copy: '52 навчальні добірки на предмет із різною складністю. Це тренувальні набори, а не офіційні варіанти.', generated: true}
];
let pendingReveal = false;
// One difficulty scale (1–3) for every bank: some store a number, official items an object.
const LEVEL_WORDS = {'базовий': 1, 'середній': 2, 'високий': 3, 'поглиблений': 3};

// The latest start request wins: a slow content load for an earlier (default)
// request must not replace the topic the learner has just asked for.
let practiceRequest = 0;
let practiceStarting = false;
let examNavOpen = null;

const REPORT_TYPES = [['key', 'Неправильна відповідь'], ['prompt', 'Помилка в умові'], ['explanation', 'Незрозумілий розбір'], ['other', 'Інше']];

// ---------- hypotheses about prerequisites ----------
// Cached flat view of all loaded questions; rebuilt when a lazy bank adds questions.
let questionIndex = {signature: '', list: [], byId: new Map()};
let allContentReady = false;

// ---------- one-question quiz (lesson check and diagnostic) ----------
function renderQuiz(container, question, onAnswer) { return quizRenderer.renderQuiz(container, question, onAnswer); }

// ---------- lesson screen ----------
let lessonView = null; // {topicId, step}
function renderLesson() { return lessonScreen.renderLesson(); }

// ---------- diagnostic screen ----------
/** These wrappers keep the route/event layer independent from the view markup. */
function diagnosticNextStep(hypothesis) { return diagnosticView.diagnosticNextStep(hypothesis); }
function renderDiagnosticCenter() { return diagnosticView.renderDiagnosticCenter(); }
/** Make sure an open check points at a valid, unused diagnostic question of ITS prerequisite. */
function ensureNextProbe(hypothesis) {
  const q = questionById(hypothesis.question);
  const used = new Set((hypothesis.evidence || []).map(e => e.question));
  if (q && hasPurpose(q, 'diagnostic') && q.topic === hypothesis.prerequisite && !used.has(q.id)) return hypothesis;
  const plan = planDiagnostic(hypothesis.topic, allTopics(), allQuestions(), state.attempts, hypothesis);
  return plan.kind === 'diagnostic' ? {...hypothesis, question: plan.question.id} : {...hypothesis, status: 'insufficient', resolved: Date.now()};
}

// ---------- error log ----------
function fillSelect(select, options, value) {
  select.innerHTML = options.map(([v, label]) => `<option value="${escapeHTML(v)}">${escapeHTML(label)}</option>`).join('');
  select.value = options.some(([v]) => v === value) ? value : '';
}
function renderErrorLog() { return errorLogView.renderErrorLog(); }

const ONBOARDING_STEPS = [
  {title: 'Навчайся у своєму темпі', copy: 'Уроки, картки й тренування допоможуть підготуватися до НМТ з чотирьох предметів. Можна почати з основ або одразу перейти до знайомої теми.'},
  {title: 'Обери зручний старт', copy: 'Коротка діагностика підкаже, які математичні теми варто повторити. Якщо хочеш самостійно обрати напрям, відкрий список предметів.'},
  {title: 'Твій прогрес залишається в тебе', copy: 'Відповіді та налаштування зберігаються лише в цьому браузері. Частина матеріалів — навчальні чернетки, які ще не перевірив учитель.'},
];

init().catch(error => {
  console.error('Не вдалося запустити застосунок', error);
  document.body.dataset.appError = String(error?.message || error || 'unknown');
  showLoadError(`Застосунок не запустився: ${error?.message || 'невідома помилка'}. Перезавантаж сторінку; якщо не допоможе — імпортуй резервну копію в налаштуваннях.`);
});
