// Extracted from app.js (task 66, stage 3). Shared app state and helpers come through `ctx`
// (live getters/setters defined in app.js), so behaviour is unchanged.
import {$, showToast} from './dom.js';
import {hasPurpose} from './model.js';

export function createContentAccess(ctx) {
  async function ensureSubjectOfficialContent(subjectId) {
    if (subjectId === 'math') {
      if (!ctx.content.ensureOfficialMathLoaded) return true;
      try { await ctx.content.ensureOfficialMathLoaded(); return true; }
      catch (error) { console.error('Не вдалося завантажити офіційні завдання з математики', error); showToast('Не вдалося завантажити офіційний банк. Перевір з’єднання й спробуй ще раз.'); return false; }
    }
    return ensureSubjectContent(subjectId);
  }

  function hiddenExternalIds() {
    return new Set([...(ctx.content.geminiPack2?.hiddenIds || []), ...(ctx.content.geminiVektor1?.hiddenIds || []), ...(ctx.content.geminiVektor1?.manifest?.hidden_ids || [])]);
  }

  function difficultyLevel(q) {
    const raw = q?.difficulty;
    if (Number.isFinite(Number(raw)) && raw !== null && raw !== '') return Math.max(1, Math.min(3, Number(raw)));
    return ctx.LEVEL_WORDS[String(raw?.level || '').toLowerCase()] || 2;
  }

  // The NMT-2026 math sheet: single choice with five options (А–Д), matching 3 × 5.
  function fitsNmtMathFormat(q) {
    const type = q.type || 'single_choice';
    if (type === 'single_choice') return (q.choices || []).length === 5;
    if (type === 'matching') return (q.left || []).length === 3 && (q.right || []).length === 5;
    return type === 'short_answer';
  }

  // Old ZNO matching (4 × 5) becomes the NMT-2026 shape (3 × 5) by keeping the first three rows.
  function toNmtMathFormat(q) {
    if ((q.type || '') !== 'matching' || (q.left || []).length !== 4 || (q.right || []).length !== 5 || !Array.isArray(q.answer)) return q;
    const pairs = q.explanation?.pairs;
    return {...q, left: q.left.slice(0, 3), answer: q.answer.slice(0, 3),
      explanation: q.explanation && typeof q.explanation === 'object' && Array.isArray(pairs) ? {...q.explanation, pairs: pairs.slice(0, 3)} : q.explanation};
  }

  function generatedExamPool(subject, variant) {
    const source = allQuestions().filter(q => q.subject === subject && (hasPurpose(q, 'practice') || hasPurpose(q, 'exam')) && q.status !== 'hidden')
      .map(q => (subject === 'math' ? toNmtMathFormat(q) : q)).filter(q => subject !== 'math' || fitsNmtMathFormat(q));
    if (!source.length) return [];
    let seed = [...`${subject}:${variant}`].reduce((n, c) => (n * 31 + c.charCodeAt(0)) >>> 0, 7);
    const randomKey = () => (seed = (seed * 1664525 + 1013904223) >>> 0);
    const shuffled = source.map(q => ({q, key: randomKey()})).sort((a,b) => a.key - b.key).map(row => row.q);
    const target = subject === 'math' ? 22 : 20;
    const unique = []; const seen = new Set();
    const add = q => { if (!q || seen.has(q.id) || unique.length >= target) return false; seen.add(q.id); unique.push({...q, subjectId: subject}); return true; };
    if (subject !== 'math') {
      // Other subject banks are still draft; retain deterministic variety without
      // pretending their source files already match the official type blueprint.
      const order = [3, 2, 1, 2, 3, 2, 1, 2];
      for (let i = 0; unique.length < target; i += 1) {
        const level = order[i % order.length];
        add(shuffled.find(q => !seen.has(q.id) && difficultyLevel(q) === level) || shuffled.find(q => !seen.has(q.id)));
      }
      return unique;
    }
    // NMT mathematics blueprint: 15 single-choice, 3 matching and 4 short-answer.
    // A generated set must also expose the high-load topics that were missing from
    // the old level-sorted pool (stereometry, functions, combinatorics, inequalities,
    // vectors and exponential/logarithmic transformations).
    const blueprint = [['single_choice', 15], ['matching', 3], ['short_answer', 4]];
    const advancedTopics = ['math.solids', 'math.functions', 'math.combinatorics', 'math.inequalities', 'math.vectors', 'math.exponential_logarithmic'];
    for (const topic of advancedTopics) {
      const candidate = shuffled.find(q => q.topic === topic && difficultyLevel(q) === 3 && !seen.has(q.id));
      if (candidate) add(candidate);
    }
    const difficultyCycle = [1, 2, 3, 2, 1, 3, 2, 2, 3, 1, 2, 3];
    for (const [type, count] of blueprint) {
      const selectedType = unique.filter(q => q.type === type).length;
      for (let i = selectedType; i < count; i += 1) {
        const desired = difficultyCycle[(unique.length + i) % difficultyCycle.length];
        add(shuffled.find(q => q.type === type && difficultyLevel(q) === desired && !seen.has(q.id)) || shuffled.find(q => q.type === type && !seen.has(q.id)));
      }
    }
    // If an imported bank lacks one format, fill from the remaining questions while
    // preserving deterministic order and the difficulty mix above.
    for (const q of shuffled) if (unique.length < target) add(q);
    return unique.slice(0, target);
  }

  function questionIndexFor() {
    const signature = ctx.content.subjects.map(sub => `${sub.id}:${sub.questions.length}`).join('|');
    if (ctx.questionIndex.signature !== signature) {
      const list = ctx.content.subjects.flatMap(sub => sub.questions.map(q => ({...q, subjectId: sub.id})));
      ctx.questionIndex = {signature, list, byId: new Map(list.map(q => [q.id, q]))};
    }
    return ctx.questionIndex;
  }

  function allQuestions() { return questionIndexFor().list.map(q => ({...q})); }

  function questionById(id) { const q = questionIndexFor().byId.get(id); return q ? {...q} : undefined; }

  async function ensureSubjectContent(subjectId, topicId = null) {
    if (!ctx.content.ensureSubjectLoaded) return true;
    ensureSubjectContent.inFlight ||= new Map();
    const existing = ensureSubjectContent.inFlight.get(subjectId);
    if (existing) return existing;
    const pending = (async () => {
    try {
      const changed = await ctx.content.ensureSubjectLoaded(subjectId);
      const geminiChanged = await ctx.content.ensureGeminiPack2Subject?.(subjectId, topicId);
      const vektorChanged = await ctx.content.ensureVektor1Subject?.(subjectId);
      if (changed || geminiChanged || vektorChanged) { ctx.renderTopics(); ctx.renderSearch($('#global-search')?.value || ''); }
      return true;
    } catch (error) {
      console.error(`Не вдалося завантажити банк предмета ${subjectId}`, error);
      showToast('Не вдалося завантажити банк предмета. Перевір з’єднання й спробуй ще раз.');
      return false;
    }
    })();
    ensureSubjectContent.inFlight.set(subjectId, pending);
    try { return await pending; } finally { ensureSubjectContent.inFlight.delete(subjectId); }
  }

  async function ensureGeneratedMathContent() {
    if (!ctx.content.ensureGeneratedMathLoaded || ctx.content.isGeneratedMathLoaded?.()) return true;
    try {
      await ctx.content.ensureGeneratedMathLoaded();
      return true;
    } catch (error) {
      console.error('Не вдалося завантажити згенеровані математичні завдання', error);
      showToast('Не вдалося завантажити математичні завдання. Перевір з’єднання й спробуй ще раз.');
      return false;
    }
  }

  async function ensureAllOfficialContent() {
    if (!ctx.content.ensureAllOfficialContentLoaded) return true;
    try {
      await ctx.content.ensureAllOfficialContentLoaded();
      ctx.allContentReady = true;
      ctx.renderSearch($('#global-search')?.value || '');
      return true;
    } catch (error) {
      console.error('Не вдалося завантажити мовні банки', error);
      showToast('Не вдалося завантажити всі мовні банки. Перевір з’єднання й спробуй ще раз.');
      return false;
    }
  }

  async function ensureEnglishVocabularyContent() {
    if (ctx.content.ensureVektor1CardsLoaded) {
      try { await ctx.content.ensureVektor1CardsLoaded(); } catch (error) { console.warn('Додаткові картки VEKTOR не завантажено', error); }
    }
    if (!ctx.content.ensureEnglishVocabularyLoaded || ctx.content.englishVocabulary?.loaded) return true;
    try {
      const changed = await ctx.content.ensureEnglishVocabularyLoaded();
      if (changed) {
        ctx.renderCards();
        ctx.renderSearch($('#global-search')?.value || '');
        ctx.updateDashboard();
      }
      return true;
    } catch (error) {
      console.error('Не вдалося завантажити англійські картки', error);
      showToast('Не вдалося завантажити словник. Перевір з’єднання й спробуй ще раз.');
      return false;
    }
  }

  function attachGeneratedVektor1Cards() {
    if (ctx.content.ensureVektor1CardsLoaded) return;
    let loading;
    ctx.content.ensureVektor1CardsLoaded = async () => {
      if (loading) return loading;
      loading = (async () => {
        const hidden = new Set(ctx.content.geminiVektor1?.manifest?.hidden_ids || []);
        const [ukr, hist, vocab] = await Promise.all([
          fetch('../data/generated/vektor1/cards_ukrainian.json').then(r => r.ok ? r.json() : {cards: []}),
          fetch('../data/generated/vektor1/cards_history.json').then(r => r.ok ? r.json() : {cards: []}),
          fetch('../data/generated/vektor1/english_vocab.json').then(r => r.ok ? r.json() : {words: []}),
        ]);
        const imported = [];
        for (const card of [...(ukr.cards || []), ...(hist.cards || [])]) {
          if (card.hidden || hidden.has(card.id) || card.deck === 'Наголоси') continue;
          const subject = card.id.startsWith('XH.') ? 'history' : 'ukrainian';
          imported.push({id: card.id, subject, deckId: `gemini.${subject}:${card.deck || 'знання'}`, front: card.front, back: card.back, note: card.note, status: 'draft', source: 'gemini-vektor1'});
        }
        for (const [index, word] of (vocab.words || []).entries()) {
          if (!word.word || !word.uk) continue;
          imported.push({id: `eng-vocab-gemini-${index + 1}`, subject: 'english', deckId: `eng.vocabulary:${String(word.topic || 'general').toLowerCase().replace(/[^a-z0-9]+/g, '-')}`, front: word.word, back: `${word.uk}${word.example ? `\nПриклад: ${word.example}` : ''}`, vocabWord: true, status: 'draft', source: 'gemini-vektor1'});
        }
        const existing = new Set((ctx.content.cards || []).map(card => card.id));
        ctx.content.cards = [...(ctx.content.cards || []), ...imported.filter(card => !existing.has(card.id))];
        return imported.length;
      })();
      return loading;
    };
  }

  return {ensureSubjectOfficialContent, hiddenExternalIds, difficultyLevel, fitsNmtMathFormat, toNmtMathFormat, generatedExamPool, questionIndexFor, allQuestions, questionById, ensureSubjectContent, ensureGeneratedMathContent, ensureAllOfficialContent, ensureEnglishVocabularyContent, attachGeneratedVektor1Cards};
}
