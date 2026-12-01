import {masteryPercent} from '../dom.js';
// «Карта знань»: the topic prerequisite graph of one subject, coloured by the learner's BKT estimate.
// Pure layout/classification helpers are exported for tests; rendering is plain HTML buttons laid out
// in layers plus an SVG layer for the arrows, so every node stays a real, focusable control.

export const MASTERED_P = 0.8;   // same rule as recommenders.js: ≥ 3 answers and p ≥ 0.8
export const WEAK_P = 0.5;
export const MIN_EVIDENCE = 3;

/** Layer topics by the longest prerequisite chain inside the subject (roots = layer 0). */
export function layoutTopicGraph(topics) {
  const ids = new Set(topics.map(topic => topic.id));
  const requires = new Map(topics.map(topic => [topic.id, (topic.requires || []).filter(id => ids.has(id) && id !== topic.id)]));
  const depth = new Map();
  const visiting = new Set();
  const depthOf = id => {
    if (depth.has(id)) return depth.get(id);
    if (visiting.has(id)) return 0; // a cycle in draft data must not hang the page
    visiting.add(id);
    const value = requires.get(id).length ? 1 + Math.max(...requires.get(id).map(depthOf)) : 0;
    visiting.delete(id);
    depth.set(id, value);
    return value;
  };
  topics.forEach(topic => depthOf(topic.id));
  const layers = [];
  for (const topic of topics) {
    const layer = depth.get(topic.id);
    (layers[layer] ||= []).push(topic.id);
  }
  const edges = topics.flatMap(topic => requires.get(topic.id).map(from => [from, topic.id]));
  return {layers: layers.filter(Boolean), edges};
}

/** State of one topic from its BKT estimate {p, n}. */
export function topicStatus(mastery) {
  const n = Number(mastery?.n || 0);
  const p = Number(mastery?.p || 0);
  if (!n) return 'unseen';
  if (n >= MIN_EVIDENCE && p >= MASTERED_P) return 'mastered';
  if (n >= MIN_EVIDENCE && p < WEAK_P) return 'weak';
  return 'learning';
}

/**
 * Topics the learner is ready for: not yet mastered, while every prerequisite is mastered
 * (the «outer fringe» of the known part of the graph). A root qualifies once it has been started.
 */
export function readyTopics(topics, masteryById) {
  const status = id => topicStatus(masteryById(id));
  const ids = new Set(topics.map(topic => topic.id));
  return new Set(topics
    .filter(topic => status(topic.id) !== 'mastered')
    .filter(topic => {
      const prerequisites = (topic.requires || []).filter(id => ids.has(id));
      // A starting topic is only worth flagging once the learner has begun it; otherwise every root
      // of the graph would be «ready» and the marker would carry no information.
      if (!prerequisites.length) return status(topic.id) !== 'unseen';
      return prerequisites.every(id => status(id) === 'mastered');
    })
    .map(topic => topic.id));
}

const STATUS_LABEL = {
  mastered: 'засвоєно',
  learning: 'у процесі',
  weak: 'потребує уваги',
  unseen: 'ще не перевірено',
};

export function createKnowledgeMap({$, getContent, getMastery, getSubjectId, escapeHTML, escapeAttr, percent}) {
  let resizeObserver = null;

  function subjectForMap() {
    const content = getContent();
    const wanted = getSubjectId();
    return content.subjects.find(subject => subject.id === wanted) || content.subjects.find(subject => subject.id === 'math') || content.subjects[0];
  }

  function render() {
    const host = $('#knowledge-map');
    if (!host) return;
    const subject = subjectForMap();
    if (!subject) { host.innerHTML = ''; return; }
    const topics = subject.topics || [];
    const masteryById = id => getMastery({id});
    const {layers, edges} = layoutTopicGraph(topics);
    const ready = readyTopics(topics, masteryById);
    const byId = new Map(topics.map(topic => [topic.id, topic]));
    const counts = {mastered: 0, learning: 0, weak: 0, unseen: 0};
    topics.forEach(topic => counts[topicStatus(masteryById(topic.id))]++);

    const node = id => {
      const topic = byId.get(id);
      const mastery = masteryById(id);
      const status = topicStatus(mastery);
      const estimate = mastery.n >= MIN_EVIDENCE ? `${masteryPercent(mastery.p)}%` : mastery.n ? `${mastery.n} відп.` : '—';
      const isReady = ready.has(id);
      const label = `${topic.title}: ${STATUS_LABEL[status]}${mastery.n >= MIN_EVIDENCE ? `, оцінка ${masteryPercent(mastery.p)}%` : ''}${isReady ? ', готова до вивчення' : ''}. Відкрити тренування`;
      return `<button type="button" class="km-node km-${status}${isReady ? ' km-ready' : ''}" data-km-topic="${escapeAttr(id)}" data-practice-topic="${escapeAttr(id)}" aria-label="${escapeAttr(label)}"><span class="km-title">${escapeHTML(topic.title)}</span><span class="km-meta">${escapeHTML(isReady ? (mastery.n ? `${estimate} · можна починати` : 'можна починати') : estimate)}</span></button>`;
    };

    const summary = `Засвоєно ${counts.mastered} із ${topics.length} тем · можна починати: ${ready.size}`;
    host.innerHTML = `
      <p class="km-summary">${escapeHTML(summary)}</p>
      <div class="km-scroll" tabindex="0" aria-label="Граф тем: прокрути, щоб побачити всі рівні">
        <div class="km-canvas">
          <svg class="km-edges" aria-hidden="true"><defs><marker id="km-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8 z"/></marker></defs></svg>
          ${layers.map((layer, index) => `<div class="km-layer" aria-label="Рівень ${index + 1}">${layer.map(node).join('')}</div>`).join('')}
        </div>
      </div>
      <ul class="km-legend" aria-label="Позначення">
        <li><i class="km-swatch km-mastered"></i>засвоєно (≥ ${percent(MASTERED_P)}%, від ${MIN_EVIDENCE} відповідей)</li>
        <li><i class="km-swatch km-learning"></i>у процесі</li>
        <li><i class="km-swatch km-weak"></i>потребує уваги (&lt; ${percent(WEAK_P)}%)</li>
        <li><i class="km-swatch km-unseen"></i>ще не перевірено</li>
        <li><i class="km-swatch km-ready-swatch"></i>«можна починати»: усі базові теми вже засвоєно</li>
      </ul>`;
    host.dataset.edges = JSON.stringify(edges);
    drawEdges();
    if (!resizeObserver && 'ResizeObserver' in window) {
      resizeObserver = new ResizeObserver(() => drawEdges());
      resizeObserver.observe(host);
    }
  }

  function drawEdges() {
    const host = $('#knowledge-map');
    const canvas = host?.querySelector('.km-canvas');
    const svg = host?.querySelector('.km-edges');
    if (!canvas || !svg) return;
    let edges = [];
    try { edges = JSON.parse(host.dataset.edges || '[]'); } catch { edges = []; }
    const box = canvas.getBoundingClientRect();
    svg.setAttribute('width', String(canvas.scrollWidth));
    svg.setAttribute('height', String(canvas.scrollHeight));
    const center = id => {
      const element = canvas.querySelector(`[data-km-topic="${CSS.escape(id)}"]`);
      if (!element) return null;
      const rect = element.getBoundingClientRect();
      return {left: rect.left - box.left, right: rect.right - box.left, y: rect.top - box.top + rect.height / 2};
    };
    const paths = edges.map(([from, to]) => {
      const a = center(from), b = center(to);
      if (!a || !b) return '';
      const x1 = a.right, x2 = b.left - 2, mid = (x1 + x2) / 2;
      return `<path d="M${x1.toFixed(1)} ${a.y.toFixed(1)} C${mid.toFixed(1)} ${a.y.toFixed(1)} ${mid.toFixed(1)} ${b.y.toFixed(1)} ${x2.toFixed(1)} ${b.y.toFixed(1)}" marker-end="url(#km-arrow)"/>`;
    }).join('');
    const defs = svg.querySelector('defs')?.outerHTML || '';
    svg.innerHTML = defs + paths;
  }

  return {render, drawEdges};
}
