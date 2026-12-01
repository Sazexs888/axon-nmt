// Flashcard spaced repetition (Leitner boxes). Kept apart from BKT on purpose:
// a card rating is retrieval practice, not an observed test answer.

export function reviewLeitner(cardState = {}, cardId, rating, now = Date.now()) {
  const ratings = new Set(['unknown', 'hard', 'known']);
  if (!ratings.has(rating)) throw new Error('Невідома оцінка картки');
  const old = cardState[cardId] || {box: 1, dueAt: 0, reviews: 0};
  const box = rating === 'unknown' ? 1 : rating === 'hard' ? Math.max(1, old.box) : Math.min(5, old.box + 1);
  const intervals = [0, 1, 3, 7, 14, 30]; // days for boxes 1…5
  // Unknown cards are reinserted into the current queue by advanceCardQueue;
  // if the learner leaves, they become available again after ten minutes.
  const dueAt = rating === 'unknown' ? now + 10 * 60 * 1000 : now + intervals[box] * 86400000;
  return {...cardState, [cardId]: {box, dueAt, reviews: (old.reviews || 0) + 1, lastRating: rating}};
}

export function dueCards(cards, cardState = {}, now = Date.now()) {
  return cards.filter(card => !cardState[card.id] || Number(cardState[card.id].dueAt || 0) <= now);
}

/** Select scheduled reviews plus at most `newLimit` unseen cards per local day.
 * `seenToday` also keeps a shown-but-unrated new card resumable in the session.
 */
export function selectCardSession(cards, cardState = {}, seenToday = [], newLimit = 15, now = Date.now()) {
  const seen = new Set(seenToday);
  const reviews = cards.filter(card => cardState[card.id] && Number(cardState[card.id].dueAt || 0) <= now);
  const pending = cards.filter(card => seen.has(card.id) && !cardState[card.id]);
  const fresh = cards.filter(card => !seen.has(card.id) && !cardState[card.id]);
  const numericLimit = Number(newLimit);
  const limit = Number.isFinite(numericLimit) ? Math.max(0, Math.min(100, Math.round(numericLimit))) : 15;
  const allowance = Math.max(0, limit - seen.size);
  const newCards = [...pending, ...fresh.slice(0, allowance)];
  // Keep direct/reverse vocabulary cards at least four different card families apart.
  const rawQueue = [...reviews, ...newCards];
  const byFamily = new Map();
  for (const card of rawQueue) {
    const family = card.familyId || card.id;
    const group = byFamily.get(family) || [];
    group.push(card); byFamily.set(family, group);
  }
  const families = [...byFamily.values()].sort((a, b) => Number(b.length > 1) - Number(a.length > 1));
  const spaced = families.map(group => group[0]);
  // Put each second direction after the complete first round. With fewer than
  // five families there is no honest way to place four other families between
  // twins, so leave the second direction for a later session.
  if (families.length >= 5) for (const group of families) if (group[1]) spaced.push(group[1]);
  const selectedIds = new Set(spaced.map(card => card.id));
  return {cards: spaced, reviewIds: reviews.filter(card => selectedIds.has(card.id)).map(card => card.id),
    newIds: newCards.filter(card => selectedIds.has(card.id)).map(card => card.id)};
}

/** Advance a session after rating. Unknown cards return after four other families. */
export function advanceCardQueue(queue, card, rating) {
  const rest = queue.slice(1);
  if (rating !== 'unknown') return rest;
  const differentCards = rest.filter(item => item.familyId !== card.familyId);
  // If the remaining session is short, repeat after exhausting its other cards.
  // Translation twins are deferred to a later session rather than shown together.
  differentCards.splice(Math.min(4, differentCards.length), 0, card);
  return differentCards;
}
