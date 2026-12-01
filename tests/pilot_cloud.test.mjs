import test from 'node:test';
import assert from 'node:assert/strict';
import {createPilotCloud, cloudConfigured, describeCloudStatus} from '../app/pilot_cloud.js';
import {susScore, SUS_ITEMS} from '../app/pilot_sus.js';
import {PILOT_CLOUD} from '../app/pilot_config.js';
// app.js was split into modules in task 66; appSource() reads all of them (see tests/app_source.mjs).
import {appSource} from './app_source.mjs';

const config = {supabaseUrl: 'https://abcd1234.supabase.co', anonKey: 'x'.repeat(40)};
function memoryStorage() { const m = new Map(); return {getItem: k => m.has(k) ? m.get(k) : null, setItem: (k, v) => m.set(k, String(v))}; }
const ok = status => ({ok: status < 300, status, json: async () => true});

test('config: empty or malformed config keeps the cloud off', () => {
  assert.equal(cloudConfigured({supabaseUrl: '', anonKey: ''}), false);
  assert.equal(cloudConfigured({supabaseUrl: 'http://abc.supabase.co', anonKey: 'x'.repeat(40)}), false);
  assert.equal(cloudConfigured(config), true);
  assert.ok(!/service_role/i.test(JSON.stringify(PILOT_CLOUD)), 'never ship a service_role key');
});

test('disabled cloud never calls the network', async () => {
  let calls = 0;
  const cloud = createPilotCloud({config: {}, storage: memoryStorage(), fetchImpl: async () => { calls++; return ok(201); }});
  assert.equal(cloud.enqueue('pilot_attempts', {id: 'a1'}), false);
  await cloud.flush();
  assert.equal(calls, 0);
});

test('queue survives failures and empties after a successful upload', async () => {
  const storage = memoryStorage(); let fail = true; const bodies = [];
  const fetchImpl = async (url, init) => { bodies.push([url, JSON.parse(init.body)]); return ok(fail ? 503 : 201); };
  const cloud = createPilotCloud({config, storage, fetchImpl});
  assert.ok(cloud.enqueue('pilot_attempts', {id: 'a1', participant_code: 'P01', payload: {}}));
  assert.equal(cloud.enqueue('pilot_attempts', {id: 'a1', participant_code: 'P01', payload: {}}), false, 'dedup by id');
  cloud.enqueue('pilot_surveys', {id: 's1', participant_code: 'P01', payload: {}});
  let r = await cloud.flush();
  assert.equal(r.error, 503); assert.equal(cloud.status().pending, 2);
  fail = false; r = await cloud.flush();
  assert.equal(r.pending, 0); assert.equal(cloud.status().synced, 2);
  assert.ok(bodies.every(([url]) => url.startsWith('https://abcd1234.supabase.co/rest/v1/pilot_')));
});

test('a duplicate (409) batch is resent row by row and counted as stored', async () => {
  const storage = memoryStorage(); const seen = new Set();
  const fetchImpl = async (url, init) => {
    const rows = JSON.parse(init.body);
    if (rows.some(row => seen.has(row.id))) return ok(409);
    rows.forEach(row => seen.add(row.id)); return ok(201);
  };
  const cloud = createPilotCloud({config, storage, fetchImpl});
  seen.add('a1');
  cloud.enqueue('pilot_attempts', {id: 'a1', participant_code: 'P01', payload: {}});
  cloud.enqueue('pilot_attempts', {id: 'a2', participant_code: 'P01', payload: {}});
  const r = await cloud.flush();
  assert.equal(r.pending, 0); assert.ok(seen.has('a2'));
});

test('network exception keeps rows queued', async () => {
  const cloud = createPilotCloud({config, storage: memoryStorage(), fetchImpl: async () => { throw new Error('offline'); }});
  cloud.enqueue('pilot_attempts', {id: 'a1', participant_code: 'P01', payload: {}});
  const r = await cloud.flush();
  assert.equal(r.error, 'network'); assert.equal(cloud.status().pending, 1);
});

test('SUS scoring follows Brooke (1996)', () => {
  assert.equal(SUS_ITEMS.length, 10);
  assert.equal(susScore([5, 1, 5, 1, 5, 1, 5, 1, 5, 1]), 100);
  assert.equal(susScore([1, 5, 1, 5, 1, 5, 1, 5, 1, 5]), 0);
  assert.equal(susScore([3, 3, 3, 3, 3, 3, 3, 3, 3, 3]), 50);
  assert.equal(susScore([4, 2, 4, 2, 4, 2, 4, 2, 4, 2]), 75);
  assert.equal(susScore([4, 2, 4]), null);
  assert.equal(susScore([0, 2, 4, 2, 4, 2, 4, 2, 4, 2]), null);
});

test('shipped Supabase key is the public anon role, never service_role', () => {
  if (!PILOT_CLOUD.anonKey) return;
  const [, body] = PILOT_CLOUD.anonKey.split('.');
  const role = body ? JSON.parse(Buffer.from(body, 'base64url').toString('utf8')).role : null;
  assert.ok(PILOT_CLOUD.anonKey.startsWith('sb_publishable_') || role === 'anon', `unexpected key role: ${role}`);
});

// Live check 25.11.2026: 20 answers + 1 session row showed «20 відповідей … надіслано (21)».
test('status counts uploaded answers separately from service rows', async () => {
  const storage = memoryStorage();
  const cloud = createPilotCloud({config, storage, fetchImpl: async () => ok(201)});
  cloud.enqueue('pilot_sessions', {id: 's-P29', participant_code: 'P29', payload: {}});
  for (let i = 0; i < 20; i++) cloud.enqueue('pilot_attempts', {id: `a${i}`, participant_code: 'P29', payload: {}});
  cloud.enqueue('pilot_events', {id: 'e1', participant_code: 'P29', payload: {}});
  assert.equal(cloud.status().pendingAttempts, 20);
  await cloud.flush();
  const s = cloud.status();
  assert.equal(s.synced, 22); assert.equal(s.syncedAttempts, 20); assert.equal(s.pending, 0);
  assert.equal(describeCloudStatus(s), 'Надіслано в базу дослідження: 20 відповідей, черга порожня.');
});

test('partial failure still records rows already stored, per table', async () => {
  const storage = memoryStorage();
  const fetchImpl = async url => ok(url.endsWith('pilot_events') ? 503 : 201);
  const cloud = createPilotCloud({config, storage, fetchImpl});
  cloud.enqueue('pilot_attempts', {id: 'a1', participant_code: 'P29', payload: {}});
  cloud.enqueue('pilot_events', {id: 'e1', participant_code: 'P29', payload: {}});
  const r = await cloud.flush();
  assert.equal(r.error, 503);
  const s = cloud.status();
  assert.equal(s.syncedAttempts, 1); assert.equal(s.pending, 1); assert.equal(s.pendingAttempts, 0);
  assert.equal(describeCloudStatus(s), 'Надіслано в базу дослідження: 1 відповідь; чекають надсилання: 1 запис (надішлються, щойно буде інтернет).');
});

test('cloud status copy: off, legacy meta without per-table counts, plural forms', () => {
  assert.equal(describeCloudStatus({enabled: false}), 'Дані зберігаються лише на цьому пристрої.');
  assert.match(describeCloudStatus({enabled: true, synced: 21, syncedAttempts: null, pending: 0}), /21 відповідь,/);
  assert.match(describeCloudStatus({enabled: true, synced: 3, syncedAttempts: 3, pending: 2}), /3 відповіді; чекають надсилання: 2 записи/);
});

// Task 65 stage 6: the consent dialog and docs/PRIVACY.md must list the same uploaded data.
test('consent dialog and PRIVACY.md name the same uploaded data and the same reader', async () => {
  const {readFileSync} = await import('node:fs');
  const html = readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  const consent = html.slice(html.indexOf('id="pilot-consent"'), html.indexOf('</dialog>', html.indexOf('id="pilot-consent"')));
  const privacy = readFileSync(new URL('../docs/PRIVACY.md', import.meta.url), 'utf8');
  const pilotPrivacy = privacy.slice(privacy.indexOf('## Виняток: дослідницький пілот'), privacy.indexOf('\n## ', privacy.indexOf('## Виняток: дослідницький пілот') + 5));
  for (const phrase of ['тема й навички', 'завдання', 'відповідь', 'правильність', 'час', 'режим', 'рекомендац', 'анкет', 'час згоди', 'версії застосунку й контенту', 'варіант алгоритму']) {
    assert.ok(consent.includes(phrase), `consent lacks «${phrase}»`);
    assert.ok(pilotPrivacy.includes(phrase), `PRIVACY.md pilot section lacks «${phrase}»`);
  }
  const app = appSource();
  assert.match(app, /Читати їх може лише дослідник/);
  assert.match(pilotPrivacy, /читати їх може тільки дослідник/);
});
