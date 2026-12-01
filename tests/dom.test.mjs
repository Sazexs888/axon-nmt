import test from 'node:test';
import assert from 'node:assert/strict';
import {emptyStateMarkup, escapeAttr, resultRing} from '../app/dom.js';
// app.js was split into modules in task 66; appSource() reads all of them (see tests/app_source.mjs).
import {appSource} from './app_source.mjs';

test('attribute escaping protects quoted values from breaking out of markup', () => {
  assert.equal(escapeAttr('x" onmouseover="alert(1)&<'), 'x&quot; onmouseover=&quot;alert(1)&amp;&lt;');
});

test('subject and recommendation IDs are escaped at HTML attribute boundaries', async () => {
  const {readFileSync} = await import('node:fs');
  const source = appSource();
  const subjectView = readFileSync(new URL('../app/views/subjects.js', import.meta.url), 'utf8');
  assert.match(subjectView, /data-subject="\$\{escapeAttr\(subject\.id\)\}"/);
  assert.match(subjectView, /data-practice-subject="\$\{escapeAttr\(subject\.id\)\}"/);
  assert.match(source, /data-recommend-topic="\$\{escapeAttr\(t\.id\)\}"/);
  assert.match(source, /data-open-lesson="\$\{escapeAttr\(topic\.id\)\}"/);
  assert.match(source, /data-diagnostic="\$\{escapeAttr\(hypothesis\.id\)\}"/);
  assert.match(source, /data-practice-topic="\$\{escapeAttr\(topic\.id\)\}"/);
  assert.doesNotMatch(source, /data-(?:diagnostic|open-lesson|practice-topic)="\$\{(?:hypothesis|topic)\.id\}"/);
  assert.doesNotMatch(source, /data-recommend-topic="\$\{t\.id\}"/);
});

test('card game algorithms are lazy-loaded when a game is opened', async () => {
  const {readFileSync} = await import('node:fs');
  const source = readFileSync(new URL('../app/cards.js', import.meta.url), 'utf8');
  assert.doesNotMatch(source, /^import .*card_games\.js/m);
  assert.match(source, /import\('\.\/card_games\.js'\)/);
});

test('empty state escapes copy and exposes one keyboard reachable page action', () => {
  const html = emptyStateMarkup('<script>x</script>', 'Try <b>again</b>', 'Go & learn', 'subjects');
  assert.match(html, /&lt;script&gt;x&lt;\/script&gt;/);
  assert.match(html, /Try &lt;b&gt;again&lt;\/b&gt;/);
  assert.match(html, /Go &amp; learn/);
  assert.match(html, /<svg[^>]+aria-hidden="true"/);
  assert.equal((html.match(/<button\b/g) || []).length, 1);
  assert.match(html, /data-page="subjects"/);
  assert.doesNotMatch(html, /<script>/);
});

test('empty state escapes navigation target', () => {
  const html = emptyStateMarkup('Title', 'Description', 'Continue', '" onclick="alert(1)');
  assert.match(html, /data-page="&quot; onclick=&quot;alert\(1\)"/);
  const button = html.match(/<button[^>]*>/)?.[0] || '';
  assert.equal((button.match(/\bdata-page=/g) || []).length, 1);
  assert.match(button, /data-page=\"&quot; onclick=&quot;alert\(1\)\"/);
  assert.doesNotMatch(button, /data-page=\"&quot;\\s+onclick=/);
});

test('result ring remains bounded for empty exams', () => {
  assert.match(resultRing(0, 0, 'Test'), /aria-label="Test: 0%"/);
  assert.match(resultRing(5, 4, 'Test'), /aria-label="Test: 100%"/);
});

test('polish motion respects reduced-motion preference and today panel has a live summary target', async () => {
  const {readFileSync} = await import('node:fs');
  const css = readFileSync(new URL('../app/styles.css', import.meta.url), 'utf8');
  const html = readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  assert.match(css, /@media\s*\(prefers-reduced-motion:\s*reduce\)[^{]*\{[^}]*\.empty-state[^}]*animation:\s*none/s);
  assert.match(css, /@keyframes\s+result-enter/);
  assert.match(html, /id="today-summary"/);
});
