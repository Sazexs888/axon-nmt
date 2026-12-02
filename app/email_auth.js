// Persistent Email + Password authentication via Supabase Auth + cloud progress sync.
// Session stays in localStorage across reloads and refreshes automatically via refresh_token.
import {$, $$, showToast} from './dom.js';
import {PILOT_CLOUD} from './pilot_config.js';
import {createBackupFlow} from './app_backup_flow.js';

const AUTH_KEY = 'axon-email-auth-v1';
const BACKOFF_KEY = 'axon-auth-backoff-v1';
const BACKOFF_STEPS_MS = [0, 2000, 5000, 15000, 30000, 60000];

export function nextAuthDelayMs(failures) {
  const idx = Math.max(0, Math.min(BACKOFF_STEPS_MS.length - 1, Math.floor(Number(failures) || 0)));
  return BACKOFF_STEPS_MS[idx];
}

function readBackoff(storage = globalThis.localStorage) {
  try {
    const row = JSON.parse(storage?.getItem(BACKOFF_KEY) || 'null');
    return row && Number.isFinite(row.failures) && Number.isFinite(row.until) ? row : {failures: 0, until: 0};
  } catch { return {failures: 0, until: 0}; }
}
function writeBackoff(failures, until, storage = globalThis.localStorage) {
  try {
    if (!failures && !until) storage.removeItem(BACKOFF_KEY);
    else storage.setItem(BACKOFF_KEY, JSON.stringify({failures, until}));
  } catch {}
}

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
  let authMode = 'signin';
  let autoSyncTimer = null;
  let cooldownTimer = null;
  let refreshInFlight = null;

  function applyCooldownUi() {
    const {until} = readBackoff();
    const leftMs = until - Date.now();
    const errEl = $('#auth-error');
    const submitBtn = $('#auth-submit');
    if (leftMs <= 0) {
      if (cooldownTimer) { clearInterval(cooldownTimer); cooldownTimer = null; }
      if (submitBtn && !busy) submitBtn.disabled = false;
      return false;
    }
    const sec = Math.ceil(leftMs / 1000);
    if (submitBtn) submitBtn.disabled = true;
    if (errEl) errEl.textContent = `Зачекай ${sec} с перед наступною спробою.`;
    if (!cooldownTimer) {
      cooldownTimer = setInterval(() => {
        if (!applyCooldownUi() && errEl && /Зачекай \d+ с/.test(errEl.textContent || '')) errEl.textContent = '';
      }, 500);
    }
    return true;
  }

  const cfg = () => ({
    url: String(PILOT_CLOUD?.supabaseUrl || '').replace(/\/$/, ''),
    key: String(PILOT_CLOUD?.anonKey || ''),
  });

  function setMode(nextMode) {
    authMode = nextMode === 'signup' ? 'signup' : 'signin';
    $$('[data-auth-mode]').forEach(btn => {
      const on = btn.dataset.authMode === authMode;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-selected', String(on));
    });
    const classWrap = $('#auth-class-wrap');
    const submitBtn = $('#auth-submit');
    const hintEl = $('#auth-mode-hint');
    const pwInput = $('#auth-password');
    const errEl = $('#auth-error');
    if (classWrap) classWrap.hidden = authMode !== 'signup';
    if (submitBtn) submitBtn.textContent = authMode === 'signup' ? 'Створити акаунт' : 'Увійти в акаунт';
    if (hintEl) {
      hintEl.textContent = authMode === 'signup'
        ? 'Одразу після створення ти ввійдеш у свій кабінет без підтвердження пошти.'
        : 'Сесія зберігається на цьому пристрої — перезаходити щоразу не потрібно.';
    }
    if (pwInput) pwInput.setAttribute('autocomplete', authMode === 'signup' ? 'new-password' : 'current-password');
    if (errEl) errEl.textContent = '';
  }

  function renderStatus() {
    const s = readEmailSession();
    const outBox = $('#auth-actions-out');
    const inBox = $('#auth-actions-in');
    const statusEl = $('#auth-status');
    const emailEl = $('#auth-user-email');
    const sideSub = $('.profile-copy small');
    const topCta = $('#top-auth-cta');
    const topAvatar = $('.top-avatar');
    if (outBox) outBox.hidden = Boolean(s);
    if (inBox) inBox.hidden = !s;
    if (topCta) topCta.hidden = Boolean(s);
    if (topAvatar) topAvatar.hidden = !s;
    if (emailEl) emailEl.textContent = s?.email || s?.userId || '';
    if (sideSub) sideSub.textContent = s ? (s.email || 'Акаунт підключено') : 'Увійти або налаштування';
    if (statusEl) {
      statusEl.textContent = s
        ? `Сесія збережена на цьому пристрої.${s.syncedAt ? ` Остання синхронізація: ${new Date(s.syncedAt).toLocaleString('uk-UA', {dateStyle: 'short', timeStyle: 'short'})}.` : ''}`
        : '';
    }
  }

  function setBusy(val) {
    busy = val;
    for (const id of ['#auth-submit', '#auth-sync-up', '#auth-sync-down', '#auth-signout']) {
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
    if (refreshInFlight) return refreshInFlight;
    const s = readEmailSession();
    if (!s) return null;
    if (Date.now() < (s.expiresAt || 0) - 60_000) return s;
    const {url, key} = cfg();
    if (!url || !key) return s;
    refreshInFlight = (async () => {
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
      } finally {
        refreshInFlight = null;
      }
    })();
    return refreshInFlight;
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

  async function submitAuth() {
    if (busy || applyCooldownUi()) return;
    const email = ($('#auth-email')?.value || '').trim();
    const password = $('#auth-password')?.value || '';
    const errEl = $('#auth-error');
    if (errEl) errEl.textContent = '';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      if (errEl) errEl.textContent = 'Введи коректний Email.';
      $('#auth-email')?.focus();
      return;
    }
    // New accounts need 8+ characters (security audit MED-5); existing 6-character passwords can still sign in.
    const minLength = authMode === 'signup' ? 8 : 6;
    if (password.length < minLength) {
      if (errEl) errEl.textContent = `Пароль має містити щонайменше ${minLength} символів.`;
      $('#auth-password')?.focus();
      return;
    }
    const {url, key} = cfg();
    if (!url || !key) {
      if (errEl) errEl.textContent = 'Сервер авторизації не налаштований.';
      return;
    }
    setBusy(true);
    try {
      const endpoint = authMode === 'signup' ? `${url}/auth/v1/signup` : `${url}/auth/v1/token?grant_type=password`;
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', apikey: key},
        body: JSON.stringify({email, password}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const cur = readBackoff();
        const failures = cur.failures + 1;
        const delay = nextAuthDelayMs(failures);
        writeBackoff(failures, Date.now() + delay);
        const msg = data.error_description || data.msg || data.message || `Помилка (${res.status})`;
        // Neutral wording: do not confirm whether an e-mail is registered (security audit MED-5).
        const baseMsg = /already registered/i.test(msg)
          ? 'Не вдалося створити акаунт із цим Email. Якщо він уже твій — спробуй вкладку «Увійти».'
          : /invalid login/i.test(msg)
            ? 'Невірний Email або пароль.'
            : msg;
        if (errEl) errEl.textContent = delay ? `${baseMsg} Пауза ${Math.round(delay / 1000)} с.` : baseMsg;
        if (delay) applyCooldownUi();
        return;
      }
      writeBackoff(0, 0);
      const session = saveAuthPayload(data);
      if (!session) {
        if (errEl) errEl.textContent = 'Підтвердь Email за посиланням у листі, а потім натисни «Увійти».';
        return;
      }
      if ($('#auth-password')) $('#auth-password').value = '';
      ctx.state.profile ||= {};
      if (authMode === 'signup') {
        const classCode = ($('#auth-class-code')?.value || '').trim().slice(0, 32);
        if (classCode) {
          ctx.state.profile.classCode = classCode;
          const profileClassInput = $('#profile-class-code');
          if (profileClassInput) profileClassInput.value = classCode;
        }
      }
      ctx.saveState();
      renderStatus();
      if (authMode === 'signup') {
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
      applyCooldownUi();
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
    setMode('signin');
    renderStatus();
    applyCooldownUi();
    void ensureFreshToken().then(s => { if (s) renderStatus(); });

    $$('[data-auth-mode]').forEach(btn => btn.addEventListener('click', () => setMode(btn.dataset.authMode)));
    $$('[data-open-auth]').forEach(btn => btn.addEventListener('click', () => {
      const mode = btn.dataset.openAuth === 'signup' ? 'signup' : 'signin';
      setMode(mode);
      document.querySelector('.nav-item.profile-link')?.click();
      setTimeout(() => {
        document.getElementById('settings-tab-profile')?.click();
        document.getElementById('email-auth-panel')?.scrollIntoView({behavior: 'smooth', block: 'center'});
        document.getElementById('auth-email')?.focus();
      }, 40);
    }));
    $('#auth-form')?.addEventListener('submit', event => {
      event.preventDefault();
      void submitAuth();
    });
    $('#auth-toggle-pw')?.addEventListener('click', () => {
      const pw = $('#auth-password');
      const eye = $('#auth-toggle-pw');
      if (!pw || !eye) return;
      const show = pw.type === 'password';
      pw.type = show ? 'text' : 'password';
      eye.setAttribute('aria-pressed', String(show));
      eye.setAttribute('aria-label', show ? 'Приховати пароль' : 'Показати пароль');
    });
    $('#auth-sync-up')?.addEventListener('click', async () => {
      if (busy) return;
      setBusy(true);
      try { await pushProgress(); } finally { setBusy(false); applyCooldownUi(); }
    });
    $('#auth-sync-down')?.addEventListener('click', async () => {
      if (busy) return;
      setBusy(true);
      try { await pullProgress(); } finally { setBusy(false); applyCooldownUi(); }
    });
    $('#auth-signout')?.addEventListener('click', async () => {
      const s = readEmailSession();
      const {url, key} = cfg();
      if (s?.accessToken && url && key) {
        try {
          await fetch(`${url}/auth/v1/logout`, {
            method: 'POST',
            headers: {apikey: key, Authorization: `Bearer ${s.accessToken}`},
          });
        } catch {}
      }
      writeEmailSession(null);
      renderStatus();
      showToast('Ви вийшли з акаунту на цьому пристрої.');
    });
  }

  return {bind, renderStatus, scheduleCloudSync, pushProgress, pullProgress};
}
