// Boot watchdog in app/prefetch.js: a failed module script shows a reload notice (task 65).
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(new URL('../app/prefetch.js', import.meta.url), 'utf8');

function fakeDom() {
  const listeners = {};
  const make = tag => ({tagName: tag.toUpperCase(), children: [], attrs: {}, className: '', textContent: '', type: '',
    appendChild(c) { this.children.push(c); return c; }, setAttribute(k, v) { this.attrs[k] = v; },
    addEventListener(t, f) { this['on' + t] = f; }, focus() { this.focused = true; }});
  const body = make('body'); body.dataset = {};
  const window = {addEventListener: (t, f) => { (listeners[t] ||= []).push(f); }};
  const document = {body, createElement: make, addEventListener() {}};
  const fetch = () => Promise.resolve({ok: true, json: async () => ({})});
  const ctx = {window, document, fetch, location: {reload() { ctx.reloaded = true; }}};
  vm.createContext(ctx); vm.runInContext(source, ctx);
  return {ctx, body, fire: target => listeners.error.forEach(f => f({target}))};
}

test('a failed module script shows one reload notice with a working button', () => {
  const {ctx, body, fire} = fakeDom();
  fire({tagName: 'SCRIPT'}); fire({tagName: 'SCRIPT'});
  assert.equal(body.children.length, 1, 'shown once');
  const box = body.children[0];
  assert.equal(box.attrs.role, 'alert');
  assert.match(box.children[0].textContent, /не завантажилась/);
  box.children[1].onclick();
  assert.equal(ctx.reloaded, true);
});

test('image errors and an already started app do not trigger the notice', () => {
  const a = fakeDom(); a.fire({tagName: 'IMG'}); assert.equal(a.body.children.length, 0);
  const b = fakeDom(); b.body.dataset.appReady = 'true'; b.fire({tagName: 'SCRIPT'}); assert.equal(b.body.children.length, 0);
});

test('watchdog never writes HTML strings', () => {
  assert.ok(!/innerHTML|insertAdjacentHTML|outerHTML/.test(source));
});
