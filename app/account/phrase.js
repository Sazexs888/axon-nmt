// Password-free AXON accounts (task 68): a 12-word English phrase, as in crypto wallets.
//
// The phrase never leaves the device. From it the browser derives (PBKDF2-SHA256 → 640 bits):
//   • an AES-256-GCM key that encrypts the progress backup before upload;
//   • an account id (128 bits, hex) under which the server stores the encrypted blob;
//   • a write token (256 bits, hex); the server keeps only its SHA-256, so it can refuse
//     overwrites by anyone without the phrase but can never derive the phrase or the key.
// The server therefore sees only random-looking ids and ciphertext: no name, e-mail or password.
import {WORDLIST} from './wordlist.js';

export const PHRASE_WORDS = 12;
export const KDF_ITERATIONS = 310_000;
const KDF_SALT = 'axon-account-v1';
const BLOB_FORMAT = 'axon-vault-v1';
const WORD_SET = new Set(WORDLIST);
const BY_PREFIX = new Map(WORDLIST.map(word => [word.slice(0, 4), word]));

const subtle = () => {
  const api = globalThis.crypto?.subtle;
  if (!api) throw new Error('Цей браузер не підтримує шифрування. Онови браузер або відкрий сайт через https.');
  return api;
};
const toHex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
const toBase64 = bytes => { let s = ''; for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000)); return btoa(s); };
const fromBase64 = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));

/** Uniform random index below n (rejection sampling: no modulo bias). */
function randomIndex(n, cryptoApi) {
  const limit = Math.floor(0x1_0000_0000 / n) * n;
  const buf = new Uint32Array(1);
  do cryptoApi.getRandomValues(buf); while (buf[0] >= limit);
  return buf[0] % n;
}

export function generatePhrase(cryptoApi = globalThis.crypto) {
  if (typeof cryptoApi?.getRandomValues !== 'function') throw new Error('Немає надійного генератора випадкових чисел.');
  return Array.from({length: PHRASE_WORDS}, () => WORDLIST[randomIndex(WORDLIST.length, cryptoApi)]).join(' ');
}

/**
 * Normalise what a learner typed: any case, extra spaces, commas, numbering («1. ability»), and the
 * first four letters of a word are enough (each 4-letter prefix is unique in the list).
 * Returns {ok, phrase} or {ok: false, reason, unknown: [words]}.
 */
export function parsePhrase(text) {
  const tokens = String(text || '').toLowerCase().replace(/[^a-z\s]+/g, ' ').split(/\s+/).filter(Boolean);
  const words = [], unknown = [];
  for (const token of tokens) {
    const word = WORD_SET.has(token) ? token : (token.length >= 4 ? BY_PREFIX.get(token.slice(0, 4)) : undefined);
    if (word) words.push(word);
    else unknown.push(token);
  }
  if (unknown.length) return {ok: false, unknown, reason: `Таких слів немає у словнику фраз: ${unknown.slice(0, 3).join(', ')}. Перевір написання.`};
  if (words.length !== PHRASE_WORDS) return {ok: false, unknown: [], reason: `Фраза має складатися з ${PHRASE_WORDS} слів, а введено ${words.length}.`};
  return {ok: true, phrase: words.join(' ')};
}

/** Derive {key: CryptoKey, accountId, writeToken} from a normalised phrase. Slow on purpose (≈0,3–1 с). */
export async function deriveAccount(phrase, {iterations = KDF_ITERATIONS} = {}) {
  const parsed = parsePhrase(phrase);
  if (!parsed.ok) throw new Error(parsed.reason);
  const api = subtle();
  const base = await api.importKey('raw', new TextEncoder().encode(parsed.phrase), 'PBKDF2', false, ['deriveBits']);
  const bits = new Uint8Array(await api.deriveBits({name: 'PBKDF2', hash: 'SHA-256', salt: new TextEncoder().encode(KDF_SALT), iterations}, base, 640));
  const rawKey = bits.slice(0, 32);
  return {
    rawKey: toBase64(rawKey),
    key: await api.importKey('raw', rawKey, 'AES-GCM', false, ['encrypt', 'decrypt']),
    accountId: toHex(bits.slice(32, 48)),
    writeToken: toHex(bits.slice(48, 80)),
  };
}

/** Rebuild the AES key from the stored raw key (so the learner does not retype the phrase every time). */
export async function importAccountKey(rawKeyBase64) {
  return subtle().importKey('raw', fromBase64(rawKeyBase64), 'AES-GCM', false, ['encrypt', 'decrypt']);
}

async function gzip(bytes) {
  if (typeof CompressionStream !== 'function') return {bytes, zip: false};
  const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream('gzip'));
  return {bytes: new Uint8Array(await new Response(stream).arrayBuffer()), zip: true};
}
async function gunzip(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

/** Encrypt any JSON value. The account id is bound as associated data: a blob cannot be moved to another account. */
export async function encryptJson(value, key, accountId, cryptoApi = globalThis.crypto) {
  const packed = await gzip(new TextEncoder().encode(JSON.stringify(value)));
  const iv = new Uint8Array(12); cryptoApi.getRandomValues(iv);
  const cipher = new Uint8Array(await subtle().encrypt({name: 'AES-GCM', iv, additionalData: new TextEncoder().encode(accountId)}, key, packed.bytes));
  return JSON.stringify({format: BLOB_FORMAT, zip: packed.zip, iv: toBase64(iv), data: toBase64(cipher)});
}

export async function decryptJson(blobText, key, accountId) {
  let blob;
  try { blob = JSON.parse(blobText); } catch { throw new Error('Дані в хмарі пошкоджені.'); }
  if (blob?.format !== BLOB_FORMAT || typeof blob.iv !== 'string' || typeof blob.data !== 'string') throw new Error('Невідомий формат даних у хмарі.');
  let plain;
  try {
    plain = new Uint8Array(await subtle().decrypt({name: 'AES-GCM', iv: fromBase64(blob.iv), additionalData: new TextEncoder().encode(accountId)}, key, fromBase64(blob.data)));
  } catch { throw new Error('Не вдалося розшифрувати: фраза не підходить або дані змінено.'); }
  if (blob.zip) plain = await gunzip(plain);
  return JSON.parse(new TextDecoder().decode(plain));
}
