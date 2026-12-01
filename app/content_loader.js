// Content gateway: the single place where seed, generated, official and external
// (Gemini) banks are loaded.
//
// Design:
//  • every lazy resource is loaded through `once(key, task)`: concurrent callers
//    share one promise, a finished resource is never fetched twice, a failed one
//    can be retried;
//  • every question enters the app through `QuestionRegistry.add`, which owns id
//    uniqueness, type normalisation and registration of math skills for the model.
//
// Each `ensure…` function resolves to `true` when this call (or the concurrent call
// it joined) loaded something and to `false` when there was nothing to do.
import {restrictContentToMathPilot} from './pilot.js';
import {canonicalAnswer, questionType} from './core/scoring.js';
import {fetchJson, warmOfflineCache, expectFormat, RETRY_LATER, createOnce, QuestionRegistry,
  assertExternalDraft, mergeMockExams} from './content_registry.js';

const URLS = Object.freeze({
  content: '../data/seed_content.json',
  generatedMath: '../data/generated/math_items.json',
  geminiBank: '../data/generated/gemini_bank.json',
  geminiBank2: '../data/generated/gemini_bank2.json',
  geminiPack2: '../data/generated/gemini/manifest.json',
  vektor1: '../data/generated/vektor1/manifest.json',
  officialMath: '../data/official/math/index.json',
  englishVocabulary: '../data/english/vocab_1000.json',
  englishVocabulary5k: '../data/english/vocab_5000.json',
});
const LANGUAGE_INDEX = Object.freeze({
  ukrainian: '../data/official/ukrainian/index.json',
  history: '../data/official/history/index.json',
  english: '../data/official/english/index.json',
});
const EXTERNAL_TYPES = new Set(['single_choice', 'cloze_choice', 'multiple_choice', 'matching', 'ordering', 'short_answer']);

const resolveUrl = (relative, base) => new URL(relative, new URL(base, document.baseURI));

export async function loadApplicationContent({pilot = false} = {}) {
  const [content, mathIndex] = await Promise.all([
    fetchJson(URLS.content, 'Контент'),
    fetchJson(URLS.officialMath, 'Каталог математичних завдань'),
  ]);
  expectFormat(mathIndex, 'vektor-official-math-index', 'Каталог математики', {list: 'banks'});
  const mathSubject = content.subjects.find(subject => subject.id === 'math');
  if (!mathSubject) throw new Error('У навчальних матеріалах немає предмета математики.');

  content.math_question_skills = {...(content.math_question_skill_overrides || {})};
  content.math_misconceptions = [];
  content.englishVocabulary = {count: 0, targetCount: 1000, loaded: false};
  const registry = new QuestionRegistry(content);
  for (const subject of content.subjects) for (const question of subject.questions) {
    registry.ids.add(question.id);
    QuestionRegistry.normalize(question);
  }
  for (const question of mathSubject.questions) if (question.skills?.length) content.math_question_skills[question.id] = question.skills;
  const once = createOnce();

  // ---------- curated banks ----------

  const ensureGeneratedMathLoaded = () => once('generated-math', async () => {
    const generated = expectFormat(await fetchJson(URLS.generatedMath, 'Банк математичних завдань'),
      'vektor-generated-math', 'Файл згенерованих математичних завдань');
    const batch = new Set();
    for (const question of generated.questions) {
      if (!question?.id || registry.ids.has(question.id) || batch.has(question.id)) {
        throw new Error(`Повторний або порожній ID у згенерованих математичних завданнях: ${question?.id || '(без ID)'}.`);
      }
      batch.add(question.id);
    }
    for (const question of generated.questions) registry.add('math', question, 'згенерованих математичних завданнях');
    content.math_misconceptions = Array.isArray(generated.misconceptions) ? generated.misconceptions : [];
  });

  const loadOfficialMathBank = bank => once(`official-math:${bank.file}`, async () => {
    const data = expectFormat(await fetchJson(resolveUrl(bank.file, URLS.officialMath), `Банк математики ${bank.year}`),
      'vektor-official-math', `Банк математики ${bank.year}`, {version: 1});
    for (const question of data.questions) registry.add('math', question, 'банку математики');
    registry.addSource(data.source);
  });

  async function ensureOfficialMathLoaded(year = null) {
    const selected = mathIndex.banks.filter(bank => year === null || Number(bank.year) === Number(year));
    if (!selected.length) throw new Error(`У каталозі немає офіційного математичного банку ${year ?? ''}.`);
    return (await Promise.all(selected.map(loadOfficialMathBank))).some(Boolean);
  }

  const ensureSubjectLoaded = subjectId => {
    if (!Object.hasOwn(LANGUAGE_INDEX, subjectId)) return Promise.resolve(false);
    return once(`official:${subjectId}`, async () => {
      const indexUrl = LANGUAGE_INDEX[subjectId];
      const indexFormat = subjectId === 'ukrainian' ? 'vektor-official-language-index' : `vektor-official-${subjectId}-index`;
      const index = expectFormat(await fetchJson(indexUrl, `Каталог ${subjectId}`), indexFormat, `Каталог ${subjectId}`, {list: 'banks'});
      const banks = await Promise.all(index.banks.map(bank => fetchJson(resolveUrl(bank.file, indexUrl), `Банк ${subjectId}`)));
      for (const bank of banks) expectFormat(bank, `vektor-official-${subjectId}`, `Банк ${subjectId}`, {version: 1});
      registry.subject(subjectId);
      for (const bank of banks) {
        for (const question of bank.questions) registry.add(subjectId, question, 'офіційному мовному банку');
        registry.addSource(bank.source);
      }
    });
  };
  const ensureAllLanguageSubjectsLoaded = async () =>
    (await Promise.all(Object.keys(LANGUAGE_INDEX).map(ensureSubjectLoaded))).some(Boolean);

  const ensureEnglishVocabularyLoaded = () => (pilot ? Promise.resolve(false) : once('english-vocabulary', async () => {
    let vocabulary = null;
    try {
      vocabulary = await fetchJson(URLS.englishVocabulary5k, 'Словник 5000 слів');
    } catch {
      vocabulary = null;
    }
    if (!vocabulary || !Array.isArray(vocabulary.words) || !vocabulary.words.length) {
      vocabulary = expectFormat(await fetchJson(URLS.englishVocabulary, 'Англійські картки'),
        'vektor-english-vocabulary', 'Список англійських карток', {version: 1, list: 'words'});
      const ids = new Set();
      const words = new Set();
      for (const item of vocabulary.words) {
        const word = String(item.word || '').toLocaleLowerCase();
        const valid = item.id && !ids.has(item.id) && word && !words.has(word) && item.pos && Array.isArray(item.ua) && item.ua.length &&
          item.example_en && item.example_ua && item.topic && ['A2', 'B1', 'B2'].includes(item.level) && item.source && item.status === 'draft';
        if (!valid) throw new Error(`Некоректна англійська картка: ${item.id || '(без ID)'}.`);
        if (!content.sources.some(source => source.id === item.source)) throw new Error(`Невідоме джерело картки ${item.id}.`);
        ids.add(item.id);
        words.add(word);
      }
    }
    const ids = new Set();
    const cards = [];
    for (const item of vocabulary.words) {
      if (!item?.id || !item?.word || !Array.isArray(item.ua) || !item.ua.length || ids.has(item.id)) continue;
      ids.add(item.id);
      cards.push({
        id: item.id, subject: 'english', topic: 'eng.vocabulary', vocabTopic: item.topic || 'society',
        vocabLevel: item.level || 'B1', freqRank: item.freq_rank || null,
        deckId: `eng.vocabulary:${item.topic || 'society'}`, front: item.word, back: item.ua.join('; '),
        example_sentence: item.example_en || '', example_ua: item.example_ua || '', vocabWord: true,
        source: item.source || 'ngsl-1.2', status: 'draft', reviewed_at: null,
      });
    }
    content.cards = [...(content.cards || []).filter(card => !ids.has(card.id)), ...cards];
    content.englishVocabulary = {count: cards.length, targetCount: vocabulary.target_count || cards.length, loaded: true};
  }));

  // ---------- external drafts (Gemini) ----------

  const ensureGeminiBankLoaded = () => (pilot ? Promise.resolve(false) : once('gemini-bank', async () => {
    const bank = expectFormat(await fetchJson(URLS.geminiBank, 'Банк Gemini'), 'vektor-gemini-bank', 'Банк Gemini', {version: 1});
    if (!bank.source?.id) throw new Error('Банк Gemini має невідомий формат.');
    const batch = new Set();
    for (const question of bank.questions) {
      const validKey = Array.isArray(question?.choices) && Number.isInteger(question.answer) && question.answer >= 0 && question.answer < question.choices.length;
      if (!question?.id || batch.has(question.id) || registry.ids.has(question.id) || !registry.subjects.has(question.subject) ||
          question.status !== 'draft' || question.reviewed_at !== null || !validKey) {
        throw new Error(`Некоректне або повторне завдання Gemini: ${question?.id || '(без ID)'}.`);
      }
      batch.add(question.id);
    }
    for (const question of bank.questions) registry.add(question.subject, question, 'банку Gemini');
    registry.addSource(bank.source);
  }));

  const ensureGeminiBank2Loaded = () => (pilot ? Promise.resolve(false) : once('gemini-bank2', async () => {
    const bank = expectFormat(await fetchJson(URLS.geminiBank2, 'Банк Gemini №4'), 'vektor-gemini-bank2', 'Банк Gemini №4', {version: 1});
    if (!bank.source?.id) throw new Error('Банк Gemini №4 має невідомий формат.');
    for (const question of bank.questions) {
      if (!question?.id || registry.ids.has(question.id) || !registry.subjects.has(question.subject) || question.status !== 'draft' || question.reviewed_at !== null) {
        throw new Error(`Некоректне або повторне завдання Gemini №4: ${question?.id || '(без ID)'}.`);
      }
      if (!['matching', 'ordering', 'short_answer', 'multiple_choice', 'multi3'].includes(question.type)) throw new Error(`Невідомий тип Gemini №4: ${question.id}.`);
      if (['multi3', 'multiple_choice'].includes(question.type) && (!Array.isArray(question.choices) || Number(question.select) !== 3)) throw new Error(`Некоректний multi3 Gemini №4: ${question.id}.`);
      registry.add(question.subject, question, 'банку Gemini №4');
    }
    registry.addSource(bank.source);
  }));

  /** Shared loader for the per-subject draft banks of external packs. Packs may overlap
   * (fixes are re-delivered with the same ids): the first copy wins, nothing is duplicated. */
  function addExternalQuestions(subjectId, questions, label, onDuplicate) {
    let added = 0;
    for (const question of questions) {
      if (question.hidden) continue;
      assertExternalDraft(question, subjectId, label);
      if (!EXTERNAL_TYPES.has(questionType(question))) throw new Error(`Невідомий тип у ${label}: ${question.id}.`);
      if (registry.add(subjectId, question, label, {onDuplicate})) added++;
    }
    return added;
  }

  // Pack 2: manifest → per-subject bank, or (history, ukrainian) a topic index → topic chunks.
  let pack2 = null;
  const ensureGeminiPack2Loaded = () => (pilot ? Promise.resolve(false) : once('pack2-manifest', async () => {
    let manifest;
    try { manifest = await fetchJson(URLS.geminiPack2, 'Каталог пакета Gemini 2'); }
    catch (error) { console.warn('Каталог пакета Gemini 2 не завантажено:', error); return RETRY_LATER; }
    expectFormat(manifest, 'vektor-gemini-pack2-manifest', 'Каталог пакета Gemini 2', {version: 1, list: null});
    pack2 = manifest;
    content.geminiPack2 = {mockExams: [], lessons: [], references: [], hiddenIds: manifest.hidden_ids || [], manifest};
  }));
  const pack2Asset = relative => resolveUrl(relative, URLS.geminiPack2);

  const loadPack2Index = subjectId => once(`pack2-index:${subjectId}`, async () => {
    const entry = pack2.subjects[subjectId];
    const index = await fetchJson(pack2Asset(entry.index), `Каталог Gemini 2 ${subjectId}`);
    if (index.format !== 'vektor-gemini-subject-index' || !index.chunks) throw new Error(`Каталог Gemini 2 ${subjectId} має невідомий формат.`);
    pack2.subjectIndexes = {...(pack2.subjectIndexes || {}), [subjectId]: index};
  });

  async function ensureGeminiPack2Subject(subjectId, topicId = null) {
    await ensureGeminiPack2Loaded();
    const entry = pack2?.subjects?.[subjectId];
    if (!entry) return false;
    if (typeof entry === 'object' && entry.index) {
      const indexChanged = await loadPack2Index(subjectId);
      if (!topicId) return indexChanged;
      const chunk = pack2.subjectIndexes[subjectId].chunks[topicId];
      if (!chunk) return indexChanged;
      return once(`pack2-chunk:${chunk.file}`, async () => {
        const url = pack2Asset(chunk.file);
        const bank = expectFormat(await fetchJson(url, `Частина Gemini 2 ${subjectId}/${topicId}`),
          'vektor-gemini-subject-chunk', `Частина Gemini 2 ${subjectId}`);
        warmOfflineCache(url);
        addExternalQuestions(subjectId, bank.questions, 'пакеті Gemini 2', 'skip');
      });
    }
    return once(`pack2-subject:${subjectId}`, async () => {
      const url = pack2Asset(entry);
      const bank = expectFormat(await fetchJson(url, `Банк Gemini 2 ${subjectId}`), 'vektor-gemini-subject', `Банк Gemini 2 ${subjectId}`);
      warmOfflineCache(url);
      addExternalQuestions(subjectId, bank.questions, 'пакеті Gemini 2', 'skip');
    });
  }
  const ensureGeminiPack2Topic = (subjectId, topicId) => ensureGeminiPack2Subject(subjectId, topicId);

  async function ensureGeminiPack2Mocks(subjectId) {
    await ensureGeminiPack2Loaded();
    const relative = pack2?.mocks?.[subjectId];
    if (!relative) return false;
    return once(`pack2-mocks:${subjectId}`, async () => {
      const url = pack2Asset(relative);
      const data = expectFormat(await fetchJson(url, `Пробні варіанти Gemini ${subjectId}`), 'vektor-gemini-mocks', 'Пробні варіанти Gemini', {list: 'variants'});
      warmOfflineCache(url);
      content.geminiPack2.mockExams = mergeMockExams(content.geminiPack2.mockExams, data.variants);
    });
  }

  const pack2References = new Map();
  async function ensureGeminiPack2Reference(name) {
    await ensureGeminiPack2Loaded();
    const relative = (pack2?.references || []).find(path => path.endsWith(`/${name}.json`) || path.endsWith(`${name}.json`));
    if (!relative) return null;
    await once(`pack2-reference:${relative}`, async () => {
      const url = pack2Asset(relative);
      const data = await fetchJson(url, `Довідник Gemini ${name}`);
      warmOfflineCache(url);
      pack2References.set(relative, data);
      const references = content.geminiPack2.references;
      const existing = references.findIndex(row => row.id === data.id);
      if (existing >= 0) references[existing] = data; else references.push(data);
    });
    return pack2References.get(relative) || null;
  }

  // VEKTOR (large task): manifest → per-subject bank and mock exams.
  let vektor1 = null;
  const ensureVektor1Manifest = () => (pilot ? Promise.resolve(false) : once('vektor1-manifest', async () => {
    let manifest;
    try { manifest = await fetchJson(URLS.vektor1, 'Каталог VEKTOR 2026-11-14'); }
    catch (error) { console.warn('Каталог VEKTOR 2026-11-14 не завантажено:', error); return RETRY_LATER; }
    expectFormat(manifest, 'vektor-gemini-vektor1-manifest', 'Каталог VEKTOR', {version: 1, list: null});
    vektor1 = manifest;
    content.geminiVektor1 = {manifest, mockExams: [], lessons: [], cards: []};
  }));
  const vektor1Asset = relative => resolveUrl(relative, URLS.vektor1);

  async function ensureVektor1Subject(subjectId) {
    await ensureVektor1Manifest();
    const relative = vektor1?.subjects?.[subjectId];
    if (!relative || !registry.subjects.has(subjectId)) return false;
    return once(`vektor1-subject:${subjectId}`, async () => {
      const bank = await fetchJson(vektor1Asset(relative), `Банк VEKTOR ${subjectId}`);
      addExternalQuestions(subjectId, bank.questions || [], 'банку VEKTOR', 'skip');
    });
  }

  async function ensureVektor1Mocks(subjectId) {
    await ensureVektor1Manifest();
    const relative = vektor1?.mocks?.[subjectId];
    if (!relative) return false;
    return once(`vektor1-mocks:${subjectId}`, async () => {
      const data = await fetchJson(vektor1Asset(relative), `Пробні варіанти VEKTOR ${subjectId}`);
      content.geminiVektor1.mockExams = mergeMockExams(content.geminiVektor1.mockExams, data.variants);
    });
  }

  // ---------- pilot and aggregate loaders ----------

  if (pilot) {
    await ensureGeneratedMathLoaded();
    const banks = await Promise.all(mathIndex.banks.map(bank =>
      fetchJson(resolveUrl(bank.file, URLS.officialMath), 'Банк математики')));
    for (const bank of banks) expectFormat(bank, 'vektor-official-math', 'Банк математики', {version: 1});
    for (const bank of banks) {
      for (const question of bank.questions) registry.add('math', question, 'банку математики');
      registry.addSource(bank.source);
    }
    return restrictContentToMathPilot(content, banks);
  }

  // Every bank of a subject, including topic chunks: bookmarks and mistakes may point anywhere.
  async function ensureWholePack2Subject(subjectId) {
    const first = await ensureGeminiPack2Subject(subjectId);
    const chunks = Object.keys(pack2?.subjectIndexes?.[subjectId]?.chunks || {});
    const rest = await Promise.all(chunks.map(topicId => ensureGeminiPack2Subject(subjectId, topicId)));
    return Boolean(first) || rest.some(Boolean);
  }
  async function ensureAllOfficialContentLoaded() {
    const results = await Promise.all([ensureGeneratedMathLoaded(), ensureOfficialMathLoaded(), ensureAllLanguageSubjectsLoaded(),
      ensureGeminiBankLoaded(), ensureGeminiBank2Loaded(), ensureGeminiPack2Loaded(), ensureVektor1Manifest()]);
    const subjects = [...registry.subjects.keys()];
    const extra = await Promise.all(subjects.flatMap(id => [ensureVektor1Subject(id).catch(() => false), ensureWholePack2Subject(id).catch(() => false)]));
    return results.some(Boolean) || extra.some(Boolean);
  }

  Object.defineProperties(content, {
    isSubjectLoaded: {value: subjectId => subjectId === 'math' || !Object.hasOwn(LANGUAGE_INDEX, subjectId) || once.isLoaded(`official:${subjectId}`)},
    ensureSubjectLoaded: {value: ensureSubjectLoaded},
    ensureAllLanguageSubjectsLoaded: {value: ensureAllLanguageSubjectsLoaded},
    ensureOfficialMathLoaded: {value: ensureOfficialMathLoaded},
    ensureGeneratedMathLoaded: {value: ensureGeneratedMathLoaded},
    ensureGeminiBankLoaded: {value: ensureGeminiBankLoaded},
    ensureGeminiBank2Loaded: {value: ensureGeminiBank2Loaded},
    ensureGeminiPack2Loaded: {value: ensureGeminiPack2Loaded},
    ensureGeminiPack2Subject: {value: ensureGeminiPack2Subject},
    ensureGeminiPack2Topic: {value: ensureGeminiPack2Topic},
    ensureGeminiPack2Mocks: {value: ensureGeminiPack2Mocks},
    ensureGeminiPack2Reference: {value: ensureGeminiPack2Reference},
    ensureVektor1Subject: {value: ensureVektor1Subject},
    ensureVektor1Mocks: {value: ensureVektor1Mocks},
    isGeneratedMathLoaded: {value: () => once.isLoaded('generated-math')},
    ensureAllOfficialContentLoaded: {value: ensureAllOfficialContentLoaded},
    ensureEnglishVocabularyLoaded: {value: ensureEnglishVocabularyLoaded},
  });
  // Author and generated items are ready immediately; official banks load only when a
  // learner enters their subject, opens a sourced exam, or searches all content.
  return content;
}
