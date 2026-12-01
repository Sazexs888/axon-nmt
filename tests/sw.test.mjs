// Service-worker logic checks without a browser: node --test tests/sw.test.mjs
// Runs app/sw.js in a sandbox with in-memory CacheStorage and a switchable network.
// This checks the worker's own logic (precache list, offline fallback, cache cleanup);
// real browser registration and scope behaviour still need a manual browser check.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import vm from 'node:vm';

const SW_URL = 'http://localhost:8080/app/sw.js';
const source = readFileSync(new URL('../app/sw.js', import.meta.url), 'utf8');

function makeEnv() {
  const stores = new Map(); // cacheName -> Map(url -> body)
  const net = {online: true, version: 'v1', requests: [], missing: new Set()};
  const key = req => new URL(typeof req === 'string' ? req : req.url, SW_URL).href.split('?')[0];
  const openCache = name => {
    if (!stores.has(name)) stores.set(name, new Map());
    const store = stores.get(name);
    return {
      put: async (req, res) => { store.set(key(req), await res.text()); },
      keys: async () => [...store.keys()].map(url => ({url})),
    };
  };
  const caches = {
    open: async name => openCache(name),
    keys: async () => [...stores.keys()],
    delete: async name => stores.delete(name),
    match: async (req, {cacheName} = {}) => {
      const names = cacheName ? [cacheName] : [...stores.keys()];
      for (const name of names) { const body = stores.get(name)?.get(key(req)); if (body !== undefined) return new Response(body); }
      return undefined;
    },
  };
  const listeners = {};
  let skipWaitingCalls = 0;
  const env = {
    stores, net, caches, listeners,
    get skipWaitingCalls() { return skipWaitingCalls; },
    fetch: async req => {
      const url = key(req);
      net.requests.push({url, cache: req.cache});
      if (!net.online) throw new TypeError('Failed to fetch');
      if (net.missing.has(url)) return new Response('missing', {status: 404});
      return new Response(`${new URL(url).pathname}@${net.version}`, {status: 200});
    },
  };
  const self = {
    location: new URL(SW_URL),
    addEventListener: (type, fn) => { listeners[type] = fn; },
    skipWaiting: async () => { skipWaitingCalls++; },
    clients: {claim: async () => {}},
  };
  const RequestShim = class extends Request { constructor(url, init) { super(new URL(url, SW_URL), init); } };
  vm.runInNewContext(source, {self, caches, fetch: env.fetch, Request: RequestShim, Response, URL, Promise, console});
  return env;
}

async function dispatch(env, type, extra = {}) {
  const waits = [];
  let responded;
  const event = {...extra, waitUntil: p => waits.push(p), respondWith: p => { responded = p; }};
  env.listeners[type](event);
  const response = responded ? await responded : undefined;
  await Promise.all(waits);
  return response;
}
const get = (path, mode = 'cors') => ({request: {method: 'GET', url: new URL(path, SW_URL).href, mode}});

test('install precaches the page shell and the content file outside /app/', async () => {
  const env = makeEnv();
  await dispatch(env, 'install');
  const [name] = env.stores.keys();
  assert.match(name, /^vektor-/);
  const cached = [...env.stores.get(name).keys()].map(u => new URL(u).pathname);
  for (const path of ['/app/', '/app/index.html', '/app/app.js', '/app/model.js', '/app/math_render.js', '/app/vendor/katex/katex.min.js', '/app/icons.svg', '/app/attempt_store.js', '/app/recommenders.js', '/app/pilot.js', '/data/seed_content.json', '/data/generated/math_items.json', '/data/official/math/index.json', '/data/official/math/nmt-2023-demo.json', '/data/official/math/nmt-2024-demo.json', '/data/official/math/nmt-2025-lrc-math-1.json', '/data/official/math/nmt-2025-lrc-math-2.json', '/data/official/math/nmt-2026-demo.json', '/data/official/math/zno-2019-math-main.json', '/data/official/math/zno-2020-math-main.json', '/data/official/math/zno-2021-math-main.json']) assert.ok(cached.includes(path), path);
  assert.match(name, /h[a-f0-9]{12}$/, 'cache version is generated from the service worker and precached files');
  assert.ok(env.net.requests.every(r => r.cache === 'reload'), 'precache must bypass the HTTP cache');
  assert.equal(env.skipWaitingCalls, 0, 'new version waits for the learner to accept the update');
});

test('a waiting version activates only after the explicit update message', async () => {
  const env = makeEnv();
  await dispatch(env, 'message', {data: 'SKIP_WAITING'});
  assert.equal(env.skipWaitingCalls, 1);
});

test('install tolerates a missing optional asset while caching the rest of the shell', async () => {
  const env = makeEnv();
  env.net.missing.add(new URL('./vendor/katex/katex.min.css', SW_URL).href);
  await dispatch(env, 'install');
  const [name] = env.stores.keys();
  const cached = [...env.stores.get(name).keys()];
  assert.ok(cached.includes(new URL('./index.html', SW_URL).href));
  assert.ok(cached.includes(new URL('./app.js', SW_URL).href));
  assert.ok(!cached.includes(new URL('./vendor/katex/katex.min.css', SW_URL).href));
});

test('install fails if a required shell file cannot be cached', async () => {
  const env = makeEnv();
  env.net.missing.add(new URL('./index.html', SW_URL).href);
  await assert.rejects(dispatch(env, 'install'), /Required app shell files failed to precache/);
});

test('every app JavaScript module is in the service-worker precache', () => {
  const filesText = source.match(/const FILES = \[(.*?)\];/s)?.[1] || '';
  const listed = new Set([...filesText.matchAll(/'\.\/([^']+\.js)'/g)].map(m => m[1]));
  for (const file of readdirSync(new URL('../app/', import.meta.url)).filter(name => name.endsWith('.js'))) {
    assert.ok(listed.has(file), `${file} must be cached for offline mode`);
  }
  assert.ok(filesText.includes('../data/english/vocab_1000.json'), 'English vocabulary must be cached for offline mode');
});

test('activate deletes only old caches with the app prefix', async () => {
  const env = makeEnv();
  await env.caches.open('vektor-prototype-v2');   // old cache of this app
  await env.caches.open('other-app-cache');       // someone else on the same origin
  await dispatch(env, 'install');
  await dispatch(env, 'activate');
  const names = [...env.stores.keys()];
  assert.ok(!names.includes('vektor-prototype-v2'));
  assert.ok(names.includes('other-app-cache'));
  assert.equal(names.filter(n => n.startsWith('vektor-')).length, 1);
});

test('precached files are pinned to the installed version; lazy banks are network-first', async () => {
  const env = makeEnv();
  await dispatch(env, 'install');
  env.net.version = 'v2';
  const pinned = await dispatch(env, 'fetch', get('../data/seed_content.json'));
  assert.equal(await pinned.text(), '/data/seed_content.json@v1', 'content of this version stays consistent with its code');
  const lazy = await dispatch(env, 'fetch', get('../data/generated/gemini/math.json'));
  assert.equal(await lazy.text(), '/data/generated/gemini/math.json@v2');
  env.net.online = false;
  const offline = await dispatch(env, 'fetch', get('../data/generated/gemini/math.json?x=1'));
  assert.equal(await offline.text(), '/data/generated/gemini/math.json@v2', 'offline copy is the latest one seen online');
});
test('scripts never mix versions within one worker version', async () => {
  const env = makeEnv();
  await dispatch(env, 'install');
  env.net.version = 'v2';
  const res = await dispatch(env, 'fetch', get('./app.js'));
  assert.equal(await res.text(), '/app/app.js@v1');
  const again = await dispatch(env, 'fetch', get('./app.js?reload=1'));
  assert.equal(await again.text(), '/app/app.js@v1', 'a new deploy arrives as a new worker, not as a mixed cache');
});
test('offline: page navigation and content load come from the cache', async () => {
  const env = makeEnv();
  await dispatch(env, 'install');
  env.net.online = false;
  assert.equal(await (await dispatch(env, 'fetch', get('./', 'navigate'))).text(), '/app/@v1');
  assert.equal(await (await dispatch(env, 'fetch', get('./some-unknown-route', 'navigate'))).text(), '/app/index.html@v1');
  assert.equal(await (await dispatch(env, 'fetch', get('../data/seed_content.json'))).text(), '/data/seed_content.json@v1');
});

test('API and cross-origin requests are not intercepted', async () => {
  const env = makeEnv();
  assert.equal(await dispatch(env, 'fetch', get('/api/health')), undefined);
  assert.equal(await dispatch(env, 'fetch', {request: {method: 'GET', url: 'https://example.org/x.js', mode: 'cors'}}), undefined);
  assert.equal(await dispatch(env, 'fetch', {request: {method: 'POST', url: new URL('/app/', SW_URL).href, mode: 'cors'}}), undefined);
});
