#!/usr/bin/env node
// Static audit of HTML sinks in the client (task 66, stage 3; AGENTS.md §6).
//
//   node scripts/audit_html_sinks.mjs            # table of every innerHTML / outerHTML / insertAdjacentHTML
//   node scripts/audit_html_sinks.mjs --check    # exit 1 if an interpolation is neither escaped nor reviewed
//
// For each sink the right-hand side is walked; every `${expr}` (and every string concatenation operand)
// is classified:
//   escaped   — wrapped in escapeHTML/escapeAttr/esc/escAttr (or a known escaping helper);
//   number    — numeric by construction (Math.*, .length, toFixed, percent helpers, arithmetic, Number());
//   literal   — string/number literal or a conditional/logical of literals;
//   markup    — a call/identifier that returns markup built by our own escaping functions (listed in
//               REVIEWED_MARKUP after a manual read of the function);
//   UNREVIEWED — anything else. These need a human look; the table in docs/HTML_SINKS.md records the verdict.
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';

const LH = process.env.ACORN_DIR || 'C:/Users/Admin/AppData/Local/Programs/dev-tools/lh/node_modules/';
const require = createRequire(LH);
const acorn = require('acorn');
const estraverse = require('estraverse');

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const APP = path.join(ROOT, 'app');
const ESCAPERS = new Set(['escapeHTML', 'escapeAttr', 'esc', 'escAttr', 'escapeHtml', 'safeText']);
const NUMERIC_CALLS = new Set(['percent', 'masteryPercent', 'Number', 'parseInt', 'parseFloat', 'round', 'floor', 'ceil', 'min', 'max', 'abs', 'toFixed', 'countedSeconds']);
const REVIEWED = JSON.parse(fs.readFileSync(path.join(ROOT, 'scripts', 'html_sinks_reviewed.json'), 'utf8'));

function files(dir) {
  return fs.readdirSync(dir, {withFileTypes: true}).flatMap(e => {
    const full = path.join(dir, e.name);
    if (e.isDirectory()) return e.name === 'vendor' ? [] : files(full);
    return e.name.endsWith('.js') && e.name !== 'sw.js' ? [full] : [];
  });
}
function calleeName(node) {
  const c = node.callee;
  if (c.type === 'Identifier') return c.name;
  if (c.type === 'MemberExpression' && !c.computed) return c.property.name;
  return '';
}
let unresolved = [];
let currentSrc = '';
function mark(expr, kind) { if (kind === 'UNREVIEWED' || kind === 'markup-unreviewed') unresolved.push(currentSrc.slice(expr.start, expr.end).replace(/\s+/g, ' ').slice(0, 70)); return kind; }
function classify(expr) {
  if (!expr) return 'literal';
  switch (expr.type) {
    case 'Literal': return 'literal';
    case 'TemplateLiteral': return expr.expressions.map(classify).reduce(worst, 'literal');
    case 'ConditionalExpression': return [expr.consequent, expr.alternate].map(classify).reduce(worst, 'literal');
    case 'LogicalExpression': return [expr.left, expr.right].map(classify).reduce(worst, 'literal');
    case 'BinaryExpression':
      if (expr.operator === '+') return [expr.left, expr.right].map(classify).reduce(worst, 'literal');
      return 'number';
    case 'UnaryExpression': return 'number';
    case 'CallExpression': {
      const name = calleeName(expr);
      if (ESCAPERS.has(name)) return 'escaped';
      if (NUMERIC_CALLS.has(name)) return 'number';
      if (name === 'join' && expr.callee.object) return classify(expr.callee.object);
      if (name === 'map' && expr.arguments[0] && /Function/.test(expr.arguments[0].type)) {
        const fn = expr.arguments[0];
        return fn.body.type === 'BlockStatement' ? mark(expr, 'markup-unreviewed') : classify(fn.body);
      }
      return REVIEWED.markup.includes(name) ? 'markup' : mark(expr, 'UNREVIEWED');
    }
    case 'MemberExpression':
      if (!expr.computed && expr.property.name === 'length') return 'number';
      return mark(expr, 'UNREVIEWED');
    case 'Identifier': return REVIEWED.markup.includes(expr.name) ? 'markup' : mark(expr, 'UNREVIEWED');
    case 'ArrayExpression': return expr.elements.map(classify).reduce(worst, 'literal');
    default: return mark(expr, 'UNREVIEWED');
  }
}
const RANK = {literal: 0, number: 1, escaped: 2, markup: 3, 'markup-unreviewed': 4, UNREVIEWED: 5};
function worst(a, b) { return RANK[a] >= RANK[b] ? a : b; }

const rows = [];
for (const file of files(APP)) {
  const src = fs.readFileSync(file, 'utf8');
  const rel = path.relative(ROOT, file).replace(/\\/g, '/');
  const ast = acorn.parse(src, {ecmaVersion: 'latest', sourceType: 'module', locations: true});
  estraverse.traverse(ast, {
    enter(node) {
      let rhs = null, sink = '';
      if (node.type === 'AssignmentExpression' && node.left.type === 'MemberExpression' && !node.left.computed
        && ['innerHTML', 'outerHTML'].includes(node.left.property.name)) { rhs = node.right; sink = node.left.property.name; }
      if (node.type === 'CallExpression' && calleeName(node) === 'insertAdjacentHTML') { rhs = node.arguments[1]; sink = 'insertAdjacentHTML'; }
      if (!rhs) return;
      unresolved = []; currentSrc = src;
      const kind = classify(rhs);
      const key = `${rel}:${node.loc.start.line}`;
      const reviewedAt = REVIEWED.sinks[`${rel}#${src.slice(rhs.start, rhs.end).replace(/\s+/g, ' ').slice(0, 80)}`];
      rows.push({key, sink, kind: reviewedAt ? 'reviewed' : kind, note: reviewedAt || '', text: src.slice(rhs.start, rhs.end).replace(/\s+/g, ' ').slice(0, 80), rel, unresolved: [...unresolved]});
    },
    fallback: 'iteration',
  });
}
const pending = rows.filter(r => r.kind === 'UNREVIEWED' || r.kind === 'markup-unreviewed');
if (process.argv.includes('--json')) { console.log(JSON.stringify(rows, null, 1)); process.exit(0); }
for (const r of rows) console.log(`${r.kind.padEnd(18)} ${r.key.padEnd(34)} ${r.text}` + (r.unresolved.length ? `
${''.padEnd(19)}↳ ${r.unresolved.join(' | ')}` : ''));
console.log(`\n${rows.length} sinks; ${pending.length} need review`);
if (process.argv.includes('--check') && pending.length) process.exit(1);
