// Local state persistence and compatibility migrations, isolated from screen code.
import {makeParticipantId, normalizeHypotheses, normalizeRecommenderVariant, DEFAULT_RECOMMENDER} from './model.js';
import {pilotVariant, validPilotCode} from './pilot.js';
import {defaultState, STORE_KEY, LEGACY_STORE_KEY} from './app_state.js';
import {normalizeTheme} from './appearance.js';
import {normalizeVocabMastery} from './vocab_mastery.js';

export function createStateStore({topicById = () => null, notify = () => {}, storage = null} = {}) {
  let localDataCorrupt = false;
  let recoveredFromDamage = false;
  const DAMAGED_KEY = `${STORE_KEY}-damaged`;

  function getStorage() {
    if (storage) return storage;
    try { return globalThis.localStorage; } catch { return null; }
  }
  function storageGet(key) {
    try { return getStorage()?.getItem(key) ?? null; } catch { return null; }
  }

  function repairState(loaded) {
    delete loaded.uploads;
    loaded.onboardingDone = Boolean(loaded.onboardingDone);
    loaded.theme = normalizeTheme(loaded.theme);
    loaded.themeMode = ['manual','system','time'].includes(loaded.themeMode) ? loaded.themeMode : 'manual';
    const accents = ['violet','mint','blue','amber','rose','cyan','coral','green'];
    loaded.accent = accents.includes(loaded.accent) ? loaded.accent : 'violet';
    const defaults = defaultState();
    if (!loaded.profile || typeof loaded.profile !== 'object' || Array.isArray(loaded.profile)) loaded.profile = defaults.profile;
    loaded.profile = {...defaults.profile, ...loaded.profile};
    loaded.profile.name = typeof loaded.profile.name === 'string' ? loaded.profile.name.trim().slice(0,40) : '';
    loaded.profile.classCode = typeof loaded.profile.classCode === 'string' ? loaded.profile.classCode.trim().slice(0,32) : '';
    loaded.profile.uiStyle = ['classic', 'editorial', 'cushion', 'swiss', 'glass'].includes(loaded.profile.uiStyle) ? loaded.profile.uiStyle : 'classic';
    loaded.profile.avatarColor = accents.includes(loaded.profile.avatarColor) ? loaded.profile.avatarColor : 'violet';
    loaded.profile.visualMotion = loaded.profile.visualMotion === 'aurora' ? 'aurora' : 'calm';
    const type = loaded.profile.typography && typeof loaded.profile.typography === 'object' ? loaded.profile.typography : {};
    const uiFamilies = ['system','Inter','Manrope','Rubik','Literata','Verdana','Trebuchet MS'];
    const readingFamilies = ['system','Literata','Source Serif 4','Noto Serif','Inter','Manrope','Verdana'];
    loaded.profile.typography = {
      uiFamily: uiFamilies.includes(type.uiFamily) ? type.uiFamily : 'system',
      uiScale: Math.max(90,Math.min(140,Math.round(Number(type.uiScale)||100))),
      uiWeight: [400,500,600,700].includes(Number(type.uiWeight)) ? Number(type.uiWeight) : 500,
      readingFamily: readingFamilies.includes(type.readingFamily) ? type.readingFamily : 'system',
      readingScale: Math.max(90,Math.min(140,Math.round(Number(type.readingScale)||110))),
      lineHeight: Math.max(1.45,Math.min(2.2,Number(type.lineHeight)||1.8)),
      letterSpacing: Math.max(-0.02,Math.min(0.08,Number(type.letterSpacing)||0)),
      columnWidth: Math.max(560,Math.min(920,Number(type.columnWidth)||760)),
    };
    if (loaded.profile.typography.letterSpacing === 0 && type.letterSpacing === undefined) loaded.profile.typography.letterSpacing = 0;
    if (!loaded.planner || typeof loaded.planner !== 'object' || Array.isArray(loaded.planner)) loaded.planner = defaults.planner;
    const scores = loaded.planner.targetScores && typeof loaded.planner.targetScores === 'object' && !Array.isArray(loaded.planner.targetScores) ? loaded.planner.targetScores : {};
    loaded.planner.targetScores = Object.fromEntries(['math','ukrainian','history','english'].map(id => {
      const score=Number(scores[id]); return [id,Number.isInteger(score)&&score>=100&&score<=200?score:null];
    }));
    loaded.soundStyle = loaded.soundStyle === 'classic' ? 'classic' : 'soft';
    const ambience=loaded.soundscape&&typeof loaded.soundscape==='object'?loaded.soundscape:{};
    const rawVolume=Number(ambience.volume);
    loaded.soundscape={kind:['off','rain','brown','cafe','ambient'].includes(ambience.kind)?ambience.kind:'off',volume:Number.isFinite(rawVolume)?Math.max(0,Math.min(.6,rawVolume)):.25,sleepMinutes:[0,15,30,60,90].includes(Number(ambience.sleepMinutes))?Number(ambience.sleepMinutes):0,enabled:false};
    for (const key of ['attempts', 'hypotheses', 'examHistory']) if (!Array.isArray(loaded[key])) loaded[key] = [];
    loaded.examHistory = loaded.examHistory.filter(row => row && typeof row === 'object' && typeof row.id === 'string').slice(-50);
    if (!Array.isArray(loaded.studyEvents)) loaded.studyEvents = [];
    loaded.studyEvents = loaded.studyEvents.filter(event => event && Number.isFinite(Number(event.timestamp)) && Number(event.timestamp) > 0 && Number.isFinite(Number(event.seconds)) && Number(event.seconds) >= 0).slice(-5000);
    if (typeof loaded.participantId !== 'string' || !loaded.participantId.trim()) loaded.participantId = makeParticipantId();
    if (!loaded.pilot || typeof loaded.pilot !== 'object') loaded.pilot = defaultState().pilot;
    loaded.pilot = {...defaultState().pilot, ...loaded.pilot};
    loaded.recommenderVariant = normalizeRecommenderVariant(loaded.recommenderVariant);
    if (loaded.pilot.enabled && validPilotCode(loaded.pilot.code)) {
      loaded.participantId = loaded.pilot.code.toUpperCase();
      loaded.recommenderVariant = pilotVariant(loaded.pilot.code);
    } else {
      if (loaded.pilot.enabled) { loaded.pilot.enabled = false; loaded.pilot.declined = true; }
      // Outside the pilot the learner gets the current default recommender (older saves had bkt_graph).
      loaded.recommenderVariant = DEFAULT_RECOMMENDER;
    }
    if (!Array.isArray(loaded.bookmarks)) loaded.bookmarks = [];
    if (!Array.isArray(loaded.visualPins)) loaded.visualPins = [];
    if (!loaded.courseProgress || typeof loaded.courseProgress !== 'object' || Array.isArray(loaded.courseProgress)) loaded.courseProgress = {};
    loaded.courseProgress = Object.fromEntries(Object.entries(loaded.courseProgress).filter(([id, row]) => typeof id === 'string' && row && typeof row === 'object' && !Array.isArray(row)).slice(-500).map(([id, row]) => [id, {
      scrollTop: Math.max(0, Math.min(1000000, Number(row.scrollTop) || 0)),
      bookmarked: Boolean(row.bookmarked),
      completedAt: Math.max(0, Number(row.completedAt) || 0),
      reviewDueAt: Math.max(0, Number(row.reviewDueAt) || 0),
      reviewStage: Math.max(0, Math.min(3, Number.isInteger(row.reviewStage) ? row.reviewStage : 0)),
      // Lesson quizzes have up to 8 questions, the entry check up to 10.
      quizCorrect: Number.isInteger(row.quizCorrect) ? Math.max(0, Math.min(10, row.quizCorrect)) : null,
      ...(Number.isInteger(row.quizTotal) && row.quizTotal > 0 && row.quizTotal <= 10 ? {quizTotal: row.quizTotal} : {}),
      note: typeof row.note === 'string' ? row.note.slice(0, 4000) : '',
      highlight: typeof row.highlight === 'string' ? row.highlight.slice(0, 500) : '',
      courseCards: Array.isArray(row.courseCards) ? row.courseCards.slice(0, 30).map(card => ({stage: Math.max(0, Math.min(3, Number.isInteger(card?.stage) ? card.stage : 0)), dueAt: Math.max(0, Number(card?.dueAt) || 0), lastRating: card?.lastRating === 'known' ? 'known' : card?.lastRating === 'unknown' ? 'unknown' : ''})) : []
    }]));
    if (!loaded.questionNotes || typeof loaded.questionNotes !== 'object' || Array.isArray(loaded.questionNotes)) loaded.questionNotes = {};
    loaded.questionNotes = Object.fromEntries(Object.entries(loaded.questionNotes)
      .filter(([id, note]) => typeof id === 'string' && typeof note === 'string')
      .slice(-100).map(([id, note]) => [id, note.slice(0, 4000)]));
    if (!loaded.cardSchedule || typeof loaded.cardSchedule !== 'object' || Array.isArray(loaded.cardSchedule)) loaded.cardSchedule = {};
    for (const [id, row] of Object.entries(loaded.cardSchedule)) {
      if (!row || typeof row !== 'object' || Array.isArray(row)) { delete loaded.cardSchedule[id]; continue; }
      loaded.cardSchedule[id] = {box: Math.max(1, Math.min(5, Number(row.box) || 1)), dueAt: Math.max(0, Number(row.dueAt) || 0), reviews: Math.max(0, Number(row.reviews) || 0), lastRating: ['unknown','hard','known'].includes(row.lastRating) ? row.lastRating : undefined};
    }
    loaded.vocabMastery = normalizeVocabMastery(loaded.vocabMastery);
    if (!loaded.cardGameBest || typeof loaded.cardGameBest !== 'object' || !Number.isFinite(Number(loaded.cardGameBest.pairs))) loaded.cardGameBest = {};
    if (!loaded.dailyChallenge || typeof loaded.dailyChallenge !== 'object' || !/^\d{4}-\d{2}-\d{2}$/.test(loaded.dailyChallenge.date || '') || !Number.isInteger(loaded.dailyChallenge.index) || loaded.dailyChallenge.index < 0 || loaded.dailyChallenge.index > 5 || !Number.isInteger(loaded.dailyChallenge.score) || loaded.dailyChallenge.score < 0 || loaded.dailyChallenge.score > 5) loaded.dailyChallenge = {};
    if (!Number.isFinite(Number(loaded.cardNewLimit))) loaded.cardNewLimit = 10;
    loaded.cardNewLimit = Math.max(0, Math.min(100, Math.round(Number(loaded.cardNewLimit))));
    if (!loaded.newCardsSeen || typeof loaded.newCardsSeen !== 'object' || Array.isArray(loaded.newCardsSeen)) loaded.newCardsSeen = {};
    for (const [day, ids] of Object.entries(loaded.newCardsSeen)) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !Array.isArray(ids)) delete loaded.newCardsSeen[day];
      else loaded.newCardsSeen[day] = [...new Set(ids.filter(id => typeof id === 'string'))].slice(0, 100);
    }
    for (const day of Object.keys(loaded.newCardsSeen).sort().slice(0, -30)) delete loaded.newCardsSeen[day];
    if (!loaded.planner || typeof loaded.planner !== 'object') loaded.planner = {examDate: '', minutesPerDay: 20};
    loaded.planner = {...defaultState().planner, ...loaded.planner};
    const targetScore = Number(loaded.planner.targetScore);
    loaded.planner.targetScore = Number.isInteger(targetScore) && targetScore >= 100 && targetScore <= 200 ? targetScore : null;
    const plannerMinutes = Number(loaded.planner.minutesPerDay);
    loaded.planner.minutesPerDay = Number.isFinite(plannerMinutes) ? Math.max(5, Math.min(180, Math.round(plannerMinutes))) : 20;
    if (loaded.planner.examDate) {
      const date = new Date(`${loaded.planner.examDate}T00:00:00`);
      const localDate = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(loaded.planner.examDate) || !Number.isFinite(date.getTime()) || localDate !== loaded.planner.examDate) loaded.planner.examDate = '';
    }
    if (!Array.isArray(loaded.planner.focusTopics)) loaded.planner.focusTopics = [];
    loaded.planner.focusTopics = [...new Set(loaded.planner.focusTopics.filter(id => typeof id === 'string' && topicById(id)))].slice(-10);
    const allowedSubjects = ['math', 'english', 'ukrainian', 'history'];
    loaded.selectedSubjects = [...new Set((Array.isArray(loaded.selectedSubjects) ? loaded.selectedSubjects : allowedSubjects).filter(id => allowedSubjects.includes(id)))];
    loaded.bookmarks = [...new Set(loaded.bookmarks.filter(id => typeof id === 'string'))].slice(0, 500);
    loaded.visualPins = [...new Set(loaded.visualPins.filter(id => typeof id === 'string'))].slice(0, 200);
    if (!loaded.mastery || typeof loaded.mastery !== 'object') loaded.mastery = {};
    const legacyMinutes = Number(loaded.minutes);
    const legacySeconds = Number.isFinite(legacyMinutes) ? Math.max(legacyMinutes, 0) * 60 : 0;
    const storedSeconds = Number(loaded.totalSeconds);
    loaded.totalSeconds = Math.min(Number.MAX_SAFE_INTEGER,
      Number.isFinite(storedSeconds) ? Math.max(legacySeconds, storedSeconds, 0) : legacySeconds);
    loaded.minutes = Math.floor(loaded.totalSeconds / 60);
    loaded.attempts = (loaded.attempts || []).filter(a => a && typeof a === 'object').map((a, i) => a.id ? a : {...a, id: `legacy-${a.timestamp || 0}-${i}`});
    loaded.hypotheses = normalizeHypotheses(loaded.hypotheses, loaded.attempts);
    return loaded;
  }

  // Damaged local data is copied aside, then the app continues with a clean state.
  // Only if the copy cannot be written do we refuse to save (to never lose the raw text).
  function quarantine(raw) {
    try {
      const target = getStorage();
      if (!target) return false;
      if (!target.getItem(DAMAGED_KEY)) target.setItem(DAMAGED_KEY, raw);
      return target.getItem(DAMAGED_KEY) != null;
    } catch { return false; }
  }

  function loadState() {
    const raw = storageGet(STORE_KEY);
    try {
      const saved = JSON.parse(raw || 'null');
      if (saved && (typeof saved !== 'object' || Array.isArray(saved))) throw new TypeError('state is not an object');
      if (saved) return repairState({...defaultState(), ...saved});
      const legacy = JSON.parse(storageGet(LEGACY_STORE_KEY) || 'null');
      if (legacy) {
        const {mastery, ...rest} = legacy;
        delete rest.uploads;
        return repairState({...defaultState(), ...rest, attempts: legacy.attempts || [], mastery: {}, migratedFromV1: true});
      }
    } catch {
      recoveredFromDamage = true;
      if (!quarantine(String(raw))) localDataCorrupt = true;
    }
    return defaultState();
  }

  function saveState(state) {
    if (localDataCorrupt) return false;
    try {
      const target = getStorage();
      if (!target) return false;
      target.setItem(STORE_KEY, JSON.stringify({...state, attempts: state.attempts.slice(0, 200)}));
      notify({type: 'state'});
      return true;
    } catch { return false; }
  }

  return {loadState, repairState, saveState, storageGet, isCorrupt: () => localDataCorrupt || recoveredFromDamage, isBlocked: () => localDataCorrupt, damagedKey: DAMAGED_KEY, markHealthy: () => { localDataCorrupt = false; recoveredFromDamage = false; }};
}
