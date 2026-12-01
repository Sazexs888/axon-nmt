// Prerequisite graph utilities.

/** Return [cycle path] if `requires` edges contain a cycle, else null. */
export function findCycle(topics) {
  const edges = Object.fromEntries(topics.map(t => [t.id, t.requires || []]));
  const color = {};
  const path = [];
  const visit = node => {
    color[node] = 1; path.push(node);
    for (const next of edges[node] || []) {
      if (!(next in edges)) continue;
      if (color[next] === 1) return [...path.slice(path.indexOf(next)), next];
      if (!color[next]) { const found = visit(next); if (found) return found; }
    }
    color[node] = 2; path.pop();
    return null;
  };
  for (const id of Object.keys(edges)) if (!color[id]) { const found = visit(id); if (found) return found; }
  return null;
}
