import { readdir, readFile, writeFile, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { renderCourseFigure } from '../app/figures.js';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const mathDir = path.join(root, 'data/course/math');
let count = 0;
for (const name of (await readdir(mathDir)).filter(n => n.endsWith('.json') && n !== 'syllabus.json').sort()) {
  const file = path.join(mathDir, name);
  const lesson = JSON.parse(await readFile(file, 'utf8'));
  const spec = lesson.visualization;
  if (!spec) continue;
  const relative = `data/course/math/visuals/${lesson.id}.svg`;
  const output = path.join(root, relative);
  await mkdir(path.dirname(output), { recursive: true });
  await writeFile(output, `${renderCourseFigure(spec, lesson.title)}\n`, 'utf8');
  spec.asset = `/${relative}`;
  spec.alt = spec.aria_label || spec.caption || lesson.title;
  await writeFile(file, `${JSON.stringify(lesson, null, 2)}\n`, 'utf8');
  count++;
}
console.log(`Rendered ${count} course SVGs`);
