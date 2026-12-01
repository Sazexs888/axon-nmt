// Encrypted account vault on Supabase (task 68). Talks only to the RPC functions from
// supabase/account_vault.sql; the table itself is closed to the public key.
// What is sent: the account id (random hex), the write token (hex) and the AES-GCM ciphertext.
import {cloudConfigured} from '../pilot_cloud.js';

export const VAULT_MAX_BLOB = 7_000_000;

export class VaultError extends Error {
  constructor(code, message) { super(message); this.code = code; }
}

const MESSAGES = {
  offline: 'Немає з’єднання з сервером. Прогрес на цьому пристрої не змінено; спробуй пізніше.',
  missing: 'Хмарне сховище акаунтів ще не налаштовано на сервері.',
  forbidden: 'Сервер відмовив у записі: ця фраза не є власником акаунта.',
  conflict: 'У хмарі є новіша версія з іншого пристрою.',
  too_big: 'Прогрес завеликий для хмари (понад 7 МБ навіть після стиснення).',
  invalid: 'Сервер відхилив запит як некоректний.',
  server: 'Сервер тимчасово недоступний. Спробуй пізніше.',
};

export function createVault({config, fetchImpl = (...args) => globalThis.fetch(...args)} = {}) {
  const enabled = cloudConfigured(config);
  const base = enabled ? config.supabaseUrl.replace(/\/$/, '') : '';

  async function rpc(name, body) {
    if (!enabled) throw new VaultError('missing', MESSAGES.missing);
    let response;
    try {
      response = await fetchImpl(`${base}/rest/v1/rpc/${name}`, {
        method: 'POST',
        headers: {apikey: config.anonKey, Authorization: `Bearer ${config.anonKey}`, 'Content-Type': 'application/json'},
        body: JSON.stringify(body),
      });
    } catch { throw new VaultError('offline', MESSAGES.offline); }
    if (response.status === 404) throw new VaultError('missing', MESSAGES.missing);
    if (!response.ok) {
      const text = await response.text().catch(() => '');
      // The SQL functions raise one of these words; anything else is a generic server error.
      const code = ['forbidden', 'conflict', 'too_big', 'invalid'].find(word => text.includes(`vault_${word}`)) || 'server';
      throw new VaultError(code, MESSAGES[code]);
    }
    // A `returns void` function answers 204 with an empty body (found on the live server, 28.11.2026).
    const text = await response.text();
    return text ? JSON.parse(text) : null;
  }

  /** → {blob, version, updatedAt} or null when the account has nothing stored yet. */
  async function get(accountId) {
    const rows = await rpc('vault_get', {p_account: accountId});
    const row = Array.isArray(rows) ? rows[0] : rows;
    return row?.blob ? {blob: row.blob, version: row.version, updatedAt: row.updated_at} : null;
  }

  /** Store the blob. expectedVersion = the version this device last saw (null = first upload or forced overwrite). */
  async function put(accountId, writeToken, blob, expectedVersion = null) {
    if (blob.length > VAULT_MAX_BLOB) throw new VaultError('too_big', MESSAGES.too_big);
    const version = await rpc('vault_put', {p_account: accountId, p_token: writeToken, p_blob: blob, p_expected_version: expectedVersion});
    return Number(version);
  }

  /** Delete the cloud copy. Deleting an account that is already gone counts as success (retry after a lost reply). */
  async function remove(accountId, writeToken) {
    try { await rpc('vault_delete', {p_account: accountId, p_token: writeToken}); }
    catch (error) {
      if (error.code !== 'forbidden' || await get(accountId)) throw error;
    }
  }

  return {enabled, get, put, remove};
}
