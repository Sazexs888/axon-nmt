/** DOM layer of the local teacher panel. All text goes through textContent and DOM nodes only. */
import {parsePilotFile, mergeBundles, classOverview, participantDetails, overviewCsv, heatLevel, catalogFromContent} from './teacher_core.js';
import {applyAppearance} from '../appearance.js';
import {STORE_KEY} from '../app_state.js';

const $ = selector => document.querySelector(selector);
const percent = value => value === null || value === undefined ? '—' : `${Math.round(value * 100)} %`;
const pluralAttempts = n => `${n} ${n % 10 === 1 && n % 100 !== 11 ? 'спроба' : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? 'спроби' : 'спроб'}`;

let catalog = {topics: {}, skills: {}, errorTypes: {}};
let participants = [];
let bundles = [];

function el(tag, options = {}, children = []) {
  const node = document.createElement(tag);
  if (options.className) node.className = options.className;
  if (options.text !== undefined) node.textContent = options.text;
  for (const [name, value] of Object.entries(options.attrs || {})) node.setAttribute(name, value);
  for (const child of children) if (child) node.append(child);
  return node;
}

function applyTheme() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE_KEY) || '{}');
    applyAppearance({theme: 'graphite', themeMode: 'manual', accent: 'violet', profile: {}, ...saved});
  } catch { applyAppearance({theme: 'graphite', themeMode: 'manual', accent: 'violet', profile: {}}); }
}

async function loadCatalog() {
  try {
    const grab = async url => { try { const r = await fetch(url); return r.ok ? await r.json() : null; } catch { return null; } };
    const [seed, skillGraph, mathItems] = await Promise.all([grab('../data/seed_content.json'), grab('../data/generated/gemini_skill_graph.json'), grab('../data/generated/math_items.json')]);
    if (seed) catalog = catalogFromContent(seed, {skillGraph, mathItems});
  } catch { /* offline without cache: ids are shown instead of titles */ }
}

async function readFiles(fileList) {
  const errors = [];
  for (const file of fileList) {
    if (!/\.json$/i.test(file.name)) { errors.push(`${file.name}: потрібен файл .json з експорту пілоту.`); continue; }
    const result = parsePilotFile(await file.text(), file.name);
    if (result.ok) bundles.push(result.bundle); else errors.push(result.error);
  }
  participants = mergeBundles(bundles);
  const status = $('#teacher-status');
  status.textContent = participants.length
    ? `Завантажено учасників: ${participants.length}.${errors.length ? ` Не прочитано файлів: ${errors.length}.` : ''}`
    : 'Жодного файлу пілоту ще не завантажено.';
  const errorList = $('#teacher-errors'); errorList.replaceChildren(...errors.map(message => el('li', {text: message}))); errorList.hidden = !errors.length;
  render();
}

function summaryCard(label, value, note) {
  return el('div', {className: 'summary-card'}, [el('span', {text: label}), el('b', {text: value}), note ? el('small', {text: note}) : null]);
}

function rankedList(items, empty, format) {
  if (!items.length) return el('p', {className: 'muted', text: empty});
  return el('ol', {className: 'teacher-ranked'}, items.map(item => el('li', {}, [el('span', {text: item.title}), el('b', {text: format(item)})])));
}

function render() {
  const results = $('#teacher-results'); const empty = $('#teacher-empty');
  results.hidden = !participants.length; empty.hidden = Boolean(participants.length);
  $('#teacher-export').disabled = !participants.length;
  $('#teacher-clear').disabled = !participants.length;
  if (!participants.length) return;
  const overview = classOverview(participants, catalog);
  const lastDay = overview.days.at(-1);
  $('#teacher-summary').replaceChildren(
    summaryCard('Учасників', String(overview.participantCount), 'лише коди, без імен'),
    summaryCard('Спроб', String(overview.attemptCount), overview.days.length ? `${overview.days[0].date} – ${lastDay.date}` : ''),
    summaryCard('Активних днів', String(overview.days.length), lastDay ? `останній: ${lastDay.date}` : ''),
  );
  const maxDay = Math.max(1, ...overview.days.map(day => day.count));
  $('#teacher-days').replaceChildren(...(overview.days.length ? overview.days.slice(-21).map(day => el('div', {className: 'teacher-day', attrs: {role: 'listitem', 'aria-label': `${day.date}: ${pluralAttempts(day.count)}`}}, [
    el('i', {attrs: {style: `transform:scaleY(${(day.count / maxDay).toFixed(3)})`}}), el('small', {text: day.date.slice(5)}),
  ])) : [el('p', {className: 'muted', text: 'У файлах немає дат спроб.'})]));
  $('#teacher-topics').replaceChildren(...(overview.topics.length ? overview.topics.map(topic => el('div', {className: 'teacher-topic'}, [
    el('span', {text: topic.title}), el('small', {text: pluralAttempts(topic.n)}), el('b', {text: percent(topic.rate)}),
  ])) : [el('p', {className: 'muted', text: 'Немає спроб із темами.'})]));
  renderHeat(overview);
  $('#teacher-errors-top').replaceChildren(rankedList(overview.topErrorTypes, 'Помилок із типом ще немає.', item => `${item.count}×`));
  $('#teacher-misconceptions').replaceChildren(rankedList(overview.topMisconceptions, 'Хибних уявлень у файлах не записано.', item => `${item.count}×`));
  $('#teacher-recommended').replaceChildren(rankedList(overview.topRecommended, 'Рекомендацій у файлах не записано.', item => `${item.count}×`));
  const picker = $('#teacher-participant');
  const current = picker.value;
  picker.replaceChildren(...participants.map(person => el('option', {text: person.participantId, attrs: {value: person.participantId}})));
  if (participants.some(person => person.participantId === current)) picker.value = current;
  renderParticipant();
}

function renderHeat(overview) {
  const table = $('#teacher-heat');
  if (!overview.skills.length) { table.replaceChildren(el('caption', {text: 'Немає спроб із навичками.'})); return; }
  const head = el('tr', {}, [el('th', {text: 'Учасник', attrs: {scope: 'col'}}), ...overview.skills.map(skill => el('th', {text: skill.title, attrs: {scope: 'col'}}))]);
  const rows = participants.map(person => el('tr', {}, [
    el('th', {text: person.participantId, attrs: {scope: 'row'}}),
    ...overview.skills.map(skill => {
      const cell = overview.heat[person.participantId]?.[skill.id];
      const level = heatLevel(cell);
      const text = level === null ? (cell?.n ? `${cell.n}` : '·') : percent(cell.rate);
      const label = level === null ? `${person.participantId}, ${skill.title}: замало даних` : `${person.participantId}, ${skill.title}: ${percent(cell.rate)} правильних із ${pluralAttempts(cell.n)}`;
      return el('td', {className: level === null ? 'teacher-heat-none' : `teacher-heat-${level}`, text, attrs: {title: label, 'aria-label': label}});
    }),
  ]));
  table.replaceChildren(el('caption', {className: 'sr-only', text: 'Частка правильних відповідей за навичками; сірі клітинки — менше 2 спроб'}), el('thead', {}, [head]), el('tbody', {}, rows));
}

function renderParticipant() {
  const person = participants.find(row => row.participantId === $('#teacher-participant').value) || participants[0];
  const box = $('#teacher-card');
  if (!person) { box.replaceChildren(); return; }
  const details = participantDetails(person, catalog);
  box.replaceChildren(
    el('div', {className: 'insight-summary'}, [
      summaryCard('Спроб', String(details.attemptCount)),
      summaryCard('Правильних', percent(details.rate)),
      summaryCard('Період', details.firstAt ? `${details.firstAt.slice(0, 10)} – ${details.lastAt.slice(0, 10)}` : '—'),
    ]),
    el('h4', {text: 'Навички: від найслабших'}),
    details.skills.length ? el('div', {className: 'teacher-topics'}, details.skills.map(skill => el('div', {className: 'teacher-topic'}, [el('span', {text: skill.title}), el('small', {text: pluralAttempts(skill.n)}), el('b', {text: percent(skill.rate)})]))) : el('p', {className: 'muted', text: 'Немає спроб із навичками.'}),
    el('h4', {text: 'Часті помилки'}),
    rankedList(details.frequentErrors, 'Помилок із типом не записано.', item => `${item.count}×`),
    el('h4', {text: 'Останні рекомендації'}),
    details.recentRecommendations.length ? el('ul', {className: 'teacher-ranked'}, details.recentRecommendations.map(row => el('li', {}, [
      el('span', {text: row.topics.join(', ') || '—'}), el('b', {text: row.timestamp ? new Date(row.timestamp).toISOString().slice(0, 10) : ''}),
    ]))) : el('p', {className: 'muted', text: 'Рекомендацій не записано.'}),
  );
}

function exportCsv() {
  const blob = new Blob([overviewCsv(participants, catalog)], {type: 'text/csv;charset=utf-8'});
  const url = URL.createObjectURL(blob); const link = document.createElement('a');
  link.href = url; link.download = `vektor-class-summary-${new Date().toISOString().slice(0, 10)}.csv`; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function init() {
  applyTheme();
  loadCatalog().then(render);
  const input = $('#teacher-files'); const drop = $('#teacher-drop');
  input.addEventListener('change', () => { readFiles([...input.files]); input.value = ''; });
  drop.addEventListener('dragover', event => { event.preventDefault(); drop.classList.add('dragging'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('dragging'));
  drop.addEventListener('drop', event => { event.preventDefault(); drop.classList.remove('dragging'); readFiles([...(event.dataTransfer?.files || [])]); });
  $('#teacher-participant').addEventListener('change', renderParticipant);
  $('#teacher-export').addEventListener('click', exportCsv);
  $('#teacher-clear').addEventListener('click', () => { bundles = []; participants = []; $('#teacher-status').textContent = 'Дані очищено зі сторінки. Файли на диску не змінювались.'; $('#teacher-errors').hidden = true; render(); });
  render();
}

init();
