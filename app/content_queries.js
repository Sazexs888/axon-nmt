// Read-only lookups over the loaded content. Lists are rebuilt only when a subject
// gains topics (lazy packs), so hot paths (error log, cards, sorting) are O(1) per lookup.
const topicCache = new WeakMap();

function topicIndex(content) {
  const signature = content.subjects.map(subject => `${subject.id}:${subject.topics.length}`).join('|');
  let cached = topicCache.get(content);
  if (!cached || cached.signature !== signature) {
    const list = content.subjects.flatMap(subject => subject.topics.map(topic => ({...topic, subjectId: subject.id, subjectTitle: subject.title, subjectIcon: subject.icon, color: subject.color})));
    cached = {signature, list, byId: new Map(list.map(topic => [topic.id, topic]))};
    topicCache.set(content, cached);
  }
  return cached;
}

export function allTopics(content) { return topicIndex(content).list.slice(); }
export function getSubject(content, id) { return content.subjects.find(subject => subject.id === id); }
export function topicById(content, id) { return topicIndex(content).byId.get(id); }
