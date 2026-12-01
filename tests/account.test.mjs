// Password-free accounts (task 68): phrase generation, parsing, key derivation, encryption, vault client, SQL.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import {WORDLIST} from '../app/account/wordlist.js';
import {generatePhrase, parsePhrase, deriveAccount, encryptJson, decryptJson, importAccountKey, PHRASE_WORDS} from '../app/account/phrase.js';
import {createVault, VaultError} from '../app/account/vault.js';

const FAST = {iterations: 1000}; // the real 310 000 iterations are checked once below

test('wordlist is frozen: same words, unique 4-letter prefixes, plain lowercase', () => {
  const digest = crypto.createHash('sha256').update(WORDLIST.join(' ')).digest('hex');
  assert.equal(digest, '3c2b9d9ff157bf5ae8e59f2efb0b697e92bf113c4e4f62fafbd529e1672fd2ee', 'never change the wordlist: old phrases would stop working');
  assert.equal(WORDLIST.length, 685);
  assert.equal(new Set(WORDLIST.map(w => w.slice(0, 4))).size, WORDLIST.length);
  assert.ok(WORDLIST.every(w => /^[a-z]{3,8}$/.test(w)));
  assert.ok(Object.isFrozen(WORDLIST));
  assert.ok(PHRASE_WORDS * Math.log2(WORDLIST.length) > 110, 'a phrase must carry more than 110 bits');
});

test('generated phrases have 12 list words and differ', () => {
  const a = generatePhrase(), b = generatePhrase();
  assert.equal(a.split(' ').length, 12);
  assert.ok(a.split(' ').every(w => WORDLIST.includes(w)));
  assert.notEqual(a, b);
  assert.throws(() => generatePhrase({}), /генератора/);
});

test('generator has no modulo bias: index sampling uses rejection', () => {
  // A fake generator that first returns a value in the rejected tail, then 0.
  const values = [0xFFFFFFFF, 0];
  const fake = {getRandomValues: buf => { buf[0] = values.length ? values.shift() : 0; return buf; }};
  assert.equal(generatePhrase(fake).split(' ')[0], WORDLIST[0]);
});

test('parsePhrase accepts sloppy input and 4-letter prefixes, rejects unknown words and wrong length', () => {
  const phrase = WORDLIST.slice(0, 12).join(' ');
  const typed = ' 1. ABILITY, 2) absence\n' + WORDLIST.slice(2, 12).map(w => (w.length > 4 ? w.slice(0, 4) : w)).join('  ');
  assert.deepEqual(parsePhrase(typed), {ok: true, phrase});
  const bad = parsePhrase(phrase.replace('ability', 'qwerty'));
  assert.equal(bad.ok, false);
  assert.deepEqual(bad.unknown, ['qwerty']);
  assert.match(parsePhrase(WORDLIST.slice(0, 11).join(' ')).reason, /12 слів, а введено 11/);
});

test('deriveAccount is deterministic, separates id/token/key, and depends on every word', async () => {
  const phrase = WORDLIST.slice(100, 112).join(' ');
  const a = await deriveAccount(phrase, FAST);
  const b = await deriveAccount(phrase.toUpperCase(), FAST);
  assert.equal(a.accountId, b.accountId);
  assert.equal(a.writeToken, b.writeToken);
  assert.equal(a.rawKey, b.rawKey);
  assert.match(a.accountId, /^[0-9a-f]{32}$/);
  assert.match(a.writeToken, /^[0-9a-f]{64}$/);
  assert.ok(!a.writeToken.includes(a.accountId));
  const other = await deriveAccount(`${WORDLIST.slice(100, 111).join(' ')} ${WORDLIST[200]}`, FAST);
  assert.notEqual(other.accountId, a.accountId);
  await assert.rejects(() => deriveAccount('one two three', FAST), /Таких слів немає/);
});

test('real KDF parameters: 310 000 PBKDF2-SHA256 iterations match an independent implementation', async () => {
  const phrase = WORDLIST.slice(0, 12).join(' ');
  const account = await deriveAccount(phrase);
  const expected = crypto.pbkdf2Sync(phrase, 'axon-account-v1', 310000, 80, 'sha256');
  assert.equal(account.accountId, expected.subarray(32, 48).toString('hex'));
  assert.equal(account.writeToken, expected.subarray(48, 80).toString('hex'));
});

test('encryption round-trips, is bound to the account, and detects tampering', async () => {
  const acc = await deriveAccount(WORDLIST.slice(300, 312).join(' '), FAST);
  const value = {format: 'vektor-progress', version: 2, state: {attempts: [{id: 'a', topic: 't', question: 'q', correct: true, timestamp: 1}], note: 'Привіт'}};
  const blob = await encryptJson(value, acc.key, acc.accountId);
  assert.ok(!blob.includes('Привіт') && !blob.includes('attempts'), 'ciphertext must not leak plaintext');
  assert.deepEqual(await decryptJson(blob, acc.key, acc.accountId), value);
  assert.deepEqual(await decryptJson(blob, await importAccountKey(acc.rawKey), acc.accountId), value);
  const wrong = await deriveAccount(WORDLIST.slice(301, 313).join(' '), FAST);
  await assert.rejects(() => decryptJson(blob, wrong.key, wrong.accountId), /фраза не підходить/);
  await assert.rejects(() => decryptJson(blob, acc.key, wrong.accountId), /фраза не підходить/);
  const parsed = JSON.parse(blob);
  const data = Buffer.from(parsed.data, 'base64');
  data[5] ^= 1;
  await assert.rejects(() => decryptJson(JSON.stringify({...parsed, data: data.toString('base64')}), acc.key, acc.accountId), /дані змінено/);
});

test('vault client sends only id, token and ciphertext to the RPC endpoints and maps errors', async () => {
  const config = {supabaseUrl: 'https://example.supabase.co', anonKey: 'x'.repeat(40)};
  const calls = [];
  const reply = (status, body) => ({ok: status < 300, status, text: async () => JSON.stringify(body)});
  let next = reply(200, [{blob: 'B', version: 3, updated_at: 'T'}]);
  const vault = createVault({config, fetchImpl: async (url, init) => { calls.push({url, body: JSON.parse(init.body)}); return next; }});
  assert.deepEqual(await vault.get('a'.repeat(32)), {blob: 'B', version: 3, updatedAt: 'T'});
  assert.equal(calls[0].url, 'https://example.supabase.co/rest/v1/rpc/vault_get');
  next = reply(200, 4);
  assert.equal(await vault.put('a'.repeat(32), 'b'.repeat(64), 'C', 3), 4);
  assert.deepEqual(Object.keys(calls[1].body).sort(), ['p_account', 'p_blob', 'p_expected_version', 'p_token']);
  next = reply(400, {message: 'vault_conflict'});
  await assert.rejects(() => vault.put('a'.repeat(32), 'b'.repeat(64), 'C', 1), e => e instanceof VaultError && e.code === 'conflict');
  next = reply(404, {});
  await assert.rejects(() => vault.get('a'.repeat(32)), e => e.code === 'missing');
  next = reply(200, []);
  assert.equal(await vault.get('a'.repeat(32)), null);
  const offline = createVault({config, fetchImpl: async () => { throw new TypeError('network'); }});
  await assert.rejects(() => offline.get('a'.repeat(32)), e => e.code === 'offline');
  await assert.rejects(() => createVault({config: {}}).get('a'.repeat(32)), e => e.code === 'missing');
});

test('vault client accepts the empty 204 reply of vault_delete and treats an already deleted account as deleted', async () => {
  const config = {supabaseUrl: 'https://example.supabase.co', anonKey: 'x'.repeat(40)};
  const replies = [];
  const vault = createVault({config, fetchImpl: async url => replies.shift()(url)});
  const empty = () => ({ok: true, status: 204, text: async () => ''});
  replies.push(empty);
  await vault.remove('a'.repeat(32), 'b'.repeat(64));
  // Second delete: the server says forbidden because the row is gone; get() confirms → success.
  replies.push(() => ({ok: false, status: 400, text: async () => '{"message":"vault_forbidden"}'}), () => ({ok: true, status: 200, text: async () => '[]'}));
  await vault.remove('a'.repeat(32), 'b'.repeat(64));
  // A real foreign account (row exists) stays forbidden.
  replies.push(() => ({ok: false, status: 400, text: async () => '{"message":"vault_forbidden"}'}), () => ({ok: true, status: 200, text: async () => '[{"blob":"B","version":1,"updated_at":"T"}]'}));
  await assert.rejects(() => vault.remove('a'.repeat(32), 'c'.repeat(64)), e => e.code === 'forbidden');
});

test('vault SQL keeps the table closed: RLS on, no policies, only execute grants, fixed search_path', () => {
  const sql = fs.readFileSync(new URL('../supabase/account_vault.sql', import.meta.url), 'utf8');
  assert.match(sql, /alter table public\.account_vault enable row level security/);
  assert.doesNotMatch(sql, /create policy/i);
  assert.match(sql, /revoke all on public\.account_vault from anon, authenticated/);
  assert.equal((sql.match(/security definer set search_path = public, extensions/g) || []).length, 3);
  assert.doesNotMatch(sql, /grant (select|insert|update|delete)/i);
  for (const code of ['vault_invalid', 'vault_too_big', 'vault_forbidden', 'vault_conflict']) assert.ok(sql.includes(code));
});
