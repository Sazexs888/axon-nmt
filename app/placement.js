// Adaptive entry diagnostic, mirrored by the research specification.
// Pure functions; the UI lives in placement_ui.js.
const entropy = p => {
  if (p <= 0 || p >= 1) return 0;
  return -p * Math.log2(p) - (1 - p) * Math.log2(1 - p);
};

function posterior(prior, correct, params) {
  const likelihood = correct
    ? prior * (1 - params.slip) + (1 - prior) * params.guess
    : prior * params.slip + (1 - prior) * (1 - params.guess);
  return likelihood ? (correct ? prior * (1 - params.slip) : prior * params.slip) / likelihood : prior;
}

function descendantWeights(skills) {
  const byId = new Map(skills.map(skill => [skill.id, skill]));
  return new Map(skills.map(skill => {
    const descendants = new Set(), queue = skills.filter(row => (row.requires || []).includes(skill.id)).map(row => row.id);
    while (queue.length) {
      const id = queue.shift();
      if (descendants.has(id)) continue;
      descendants.add(id);
      for (const child of skills) if ((child.requires || []).includes(id)) queue.push(child.id);
    }
    return [skill.id, 1 + descendants.size];
  }));
}

export function expectedInformationGain(question, skills, states, params, weights = descendantWeights(skills)) {
  let gain = 0;
  for (const id of question.skills || []) {
    const p = states.get(id) ?? params.p_init;
    const probCorrect = p * (1 - params.slip) + (1 - p) * params.guess;
    const expectedPosteriorEntropy = probCorrect * entropy(posterior(p, true, params))
      + (1 - probCorrect) * entropy(posterior(p, false, params));
    gain += (weights.get(id) || 1) * (entropy(p) - expectedPosteriorEntropy);
  }
  return gain;
}

/**
 * Pick the next diagnostic item by expected information gain (prerequisites weigh
 * more because a gap there explains more downstream errors).
 * `options.probedTopics`: while some topic has not been probed yet, only items from
 * unprobed topics compete — 15 questions should cover as many topics as possible
 * instead of drilling the first few (two near-identical items in a row).
 */
export function choosePlacementQuestion(candidates, skills, states, params, usedIds = [], options = {}) {
  const used = new Set(usedIds);
  const weights = descendantWeights(skills);
  const available = candidates.filter(q => !used.has(q.id) && Array.isArray(q.skills) && q.skills.length);
  const probed = options.probedTopics instanceof Set ? options.probedTopics : null;
  const fresh = probed ? available.filter(q => q.topic && !probed.has(q.topic)) : [];
  const pool = fresh.length ? fresh : available;
  return pool.map(question => ({question, gain: expectedInformationGain(question, skills, states, params, weights)}))
    .sort((a, b) => b.gain - a.gain || a.question.id.localeCompare(b.question.id))[0]?.question || null;
}

export function placementShouldStop(states, skillIds, answered, elapsedMs) {
  if (answered >= 15 || elapsedMs >= 15 * 60 * 1000) return true;
  if (answered < 8 || !skillIds.length) return false;
  return skillIds.every(id => {
    const p = states.get(id);
    return p !== undefined && (p < 0.2 || p > 0.8);
  });
}

export function placementPoolIsSufficient(candidates, skills) {
  return Array.isArray(candidates) && candidates.length >= 8 && Array.isArray(skills) && skills.length > 0;
}

export {descendantWeights};
