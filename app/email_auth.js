// Persistent Email + Password authentication via Supabase Auth + cloud progress sync.
// Session stays in localStorage across reloads and refreshes automatically via refresh_token.
import {$, showToast} from './dom.js';
import {PILOT_CLOUD} from './pilot_config.js';
import {createBackupFlow} from './app_backup_flow.js';

const AUTH_KEY = 'axon-email-auth-v1';

export function readEmailSession(storage = globalThis.localStorage) {
  try {
    const row = JSON.parse(storage?.getItem(AUTH_KEY) || 'null');
    return row && typeof row.accessToken === 'string' && typeof row.refreshToken === 'string' && typeof row.userId === 'string'
      ? row
      : null;
  } catch {
    return null;
  }
}

function writeEmailSession(session, storage = globalThis.localStorage) {
  try {
    if (session) storage.setItem(AUTH_KEY, JSON.stringify(session));
    else storage.removeItem(AUTH_KEY);
  } catch {}
}

export function createEmailAuthUi(ctx) {
  const backupFlow = createBackupFlow(ctx);
  let busy = false;
  let autoSyncTimer = null;

  const cfg = () => ({
    url: String(PILOT_CLOUD?.supabaseUrl || '').replace(/\/$/, ''),
    key: String(PILOT_CLOUD?.anonKey || ''),
  });

  function renderStatus() {
    const s = readEmailSession();
    const outBox = $('#auth-actions-out');
    const inBox = $('#auth-actions-in');
    const statusEl = $('#auth-status');
    if (outBox) outBox.hidden = Boolean(s);
    if (inBox) inBox.hidden = !s;
    if (statusEl) {
      statusEl.textContent = s
        ? `Ви увійшли як ${s.email || s.userId}. Сесія збережена — перезаходити щоразу не потрібно.${s.syncedAt ? ` Синхронізовано: ${new Date(s.syncedAt).toLocaleString('uk-UA', {dateStyle: 'short', timeStyle: 'short'})}.` : ''}`
        : 'Увійди або створи акаунт через Email і пароль, щоб зберігати прогрес між ПК і телефоном.';
    }
  }

  function setBusy(val) {
    busy = val;
    for (const id of ['#auth-signin', '#auth-signup', '#auth-sync-up', '#auth-sync-down', '#auth-signout']) {
      const btn = $(id);
      if (btn) btn.disabled = val;
    }
  }

  function saveAuthPayload(data) {
    if (!data?.access_token || !data?.refresh_token || !data?.user?.id) return null;
    const expiresIn = Math.max(60, Number(data.expires_in) || 3600);
    const session = {
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      expiresAt: Date.now() + expiresIn * 1000,
      userId: data.user.id,
      email: data.user.email || '',
      syncedAt: readEmailSession()?.syncedAt || null,
    };
    writeEmailSession(session);
    return session;
  }

  async function ensureFreshToken() {
    const s = readEmailSession();
    if (!s) return null;
    if (Date.now() < (s.expiresAt || 0) - 60_000) return s;
    const {url, key} = cfg();
    if (!url || !key) return s;
    try {
      const res = await fetch(`${url}/auth/v1/token?grant_type=refresh_token`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', apikey: key},
        body: JSON.stringify({refresh_token: s.refreshToken}),
      });
      if (!res.ok) {
        if (res.status === 400 || res.status === 401) {
          writeEmailSession(null);
          renderStatus();
          return null;
        }
        return s;
      }
      const data = await res.json();
      return saveAuthPayload(data) || s;
    } catch {
      return s;
    }
  }

  async function pushProgress({silent = false} = {}) {
    const s = await ensureFreshToken();
    const {url, key} = cfg();
    if (!s || !url || !key) return false;
    try {
      const payload = await backupFlow.collectBackup();
      const res = await fetch(`${url}/rest/v1/user_progress`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          apikey: key,
          Authorization: `Bearer ${s.accessToken}`,
          Prefer: 'resolution=merge-duplicates',
        },
        body: JSON.stringify({
          user_id: s.userId,
          email: s.email || '',
          payload,
          updated_at: new Date().toISOString(),
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      writeEmailSession({...s, syncedAt: new Date().toISOString()});
      renderStatus();
      if (!silent) showToast('Прогрес збережено в хмару.');
      return true;
    } catch {
      if (!silent) showToast('Не вдалося зберегти прогрес у хмару.');
      return false;
    }
  }

  async function pullProgress({silent = false} = {}) {
    const s = await ensureFreshToken();
    const {url, key} = cfg();
    if (!s || !url || !key) return false;
    try {
      const res = await fetch(`${url}/rest/v1/user_progress?user_id=eq.${encodeURIComponent(s.userId)}&select=payload,updated_at`, {
        headers: {apikey: key, Authorization: `Bearer ${s.accessToken}`},
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const rows = await res.json();
      const row = Array.isArray(rows) ? rows[0] : null;
      if (!row?.payload) {
        if (!silent) showToast('У хмарі ще немає збереженого прогресу — зберігаємо поточний.');
        return false;
      }
      await backupFlow.applyBackup(row.payload);
      writeEmailSession({...s, syncedAt: row.updated_at || new Date().toISOString()});
      renderStatus();
      if (!silent) showToast('Прогрес відновлено з хмари.');
      return true;
    } catch {
      if (!silent) showToast('Не вдалося завантажити прогрес із хмари.');
      return false;
    }
  }

  async function submitAuth(mode) {
    if (busy) return;
    const email = ($('#auth-email')?.value || '').trim();
    const password = $('#auth-password')?.value || '';
    const errEl = $('#auth-error');
    if (errEl) errEl.textContent = '';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      if (errEl) errEl.textContent = 'Введи коректний Email.';
      return;
    }
    if (password.length < 6) {
      if (errEl) errEl.textContent = 'Пароль має містити щонайменше 6 символів.';
      return;
    }
    const {url, key} = cfg();
    if (!url || !key) {
      if (errEl) errEl.textContent = 'Сервер авторизації не налаштований.';
      return;
    }
    setBusy(true);
    try {
      const endpoint = mode === 'signup' ? `${url}/auth/v1/signup` : `${url}/auth/v1/token?grant_type=password`;
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', apikey: key},
        body: JSON.stringify({email, password}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const msg = data.error_description || data.msg || data.message || `Помилка (${res.status})`;
        if (errEl) errEl.textContent = /already registered/i.test(msg)
          ? 'Цей Email уже зареєстровано. Натисни «Увійти».'
          : /invalid login/i.test(msg)
            ? 'Невірний Email або пароль.'
            : msg;
        return;
      }
      const session = saveAuthPayload(data);
      if (!session) {
        if (errEl) errEl.textContent = 'Підтвердь Email за посиланням у листі, а потім натисни «Увійти».';
        return;
      }
      if ($('#auth-password')) $('#auth-password').value = '';
      if (!ctx.state.profile?.name) {
        ctx.state.profile.name = email.split('@')[0].slice(0, 40);
        ctx.saveState();
      }
      renderStatus();
      if (mode === 'signup') {
        await pushProgress({silent: true});
        showToast('Акаунт створено! Сесію збережено.');
      } else {
        const pulled = await pullProgress({silent: true});
        showToast(pulled ? 'Вхід виконано, прогрес відновлено!' : 'Вхід виконано! Сесію збережено.');
      }
    } catch {
      if (errEl) errEl.textContent = 'Помилка мережі. Перевір інтернет.';
    } finally {
      setBusy(false);
    }
  }

  function scheduleCloudSync() {
    if (!readEmailSession() || (typeof navigator !== 'undefined' && navigator.onLine === false)) return;
    if (autoSyncTimer) clearTimeout(autoSyncTimer);
    autoSyncTimer = setTimeout(() => {
      autoSyncTimer = null;
      void pushProgress({silent: true});
    }, 10000);
  }

  function bind() {
    renderStatus();
    void ensureFreshToken().then(s => { if (s) renderStatus(); });
    $('#auth-signin')?.addEventListener('click', () => void submitAuth('signin'));
    $('#auth-signup')?.addEventListener('click', () => void submitAuth('signup'));
    $('#auth-sync-up')?.addEventListener('click', () => void pushProgress());
    $('#auth-sync-down')?.addEventListener('click', () => void pullProgress());
    $('#auth-signout')?.addEventListener('click', () => {
      writeEmailSession(null);
      renderStatus();
      showToast('Ви вийшли з акаунту на цьому пристрої.');
    });
  }

  return {bind, renderStatus, scheduleCloudSync, pushProgress, pullProgress};
}
