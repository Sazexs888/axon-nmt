// Settings → «Акаунт без пароля» (task 68): create an account from a 12-word phrase, sign in on another
// device, save progress to the encrypted cloud vault and restore it. The phrase itself is never stored;
// this device keeps only the derived key, account id and write token until the learner signs out.
// All text goes through textContent (AGENTS.md §6).
import {$, showToast} from './dom.js';
import {PILOT_CLOUD} from './pilot_config.js';
import {generatePhrase, parsePhrase, deriveAccount, importAccountKey, encryptJson, decryptJson, PHRASE_WORDS} from './account/phrase.js';
import {createVault} from './account/vault.js';
import {createBackupFlow} from './app_backup_flow.js';

const ACCOUNT_KEY = 'axon-account-v1';

function readAccount(storage = globalThis.localStorage) {
  try {
    const value = JSON.parse(storage?.getItem(ACCOUNT_KEY) || 'null');
    return value && /^[0-9a-f]{32}$/.test(value.accountId) && /^[0-9a-f]{64}$/.test(value.writeToken) && typeof value.rawKey === 'string' ? value : null;
  } catch { return null; }
}
function writeAccount(value, storage = globalThis.localStorage) {
  try { if (value) storage.setItem(ACCOUNT_KEY, JSON.stringify(value)); else storage.removeItem(ACCOUNT_KEY); return true; }
  catch { return false; }
}
const shortId = id => `${id.slice(0, 4)}…${id.slice(-4)}`;
const when = iso => { const d = new Date(iso); return Number.isFinite(d.getTime()) ? d.toLocaleString('uk-UA', {dateStyle: 'medium', timeStyle: 'short'}) : ''; };

export function createAccountUi(ctx, {vault = createVault({config: PILOT_CLOUD})} = {}) {
  const backupFlow = createBackupFlow(ctx);
  let mode = null;          // 'confirm' (new account) | 'login'
  let pendingPhrase = '';   // the freshly generated phrase, kept only while the dialog is open
  let opener = null;
  let busy = false;

  function renderStatus() {
    const account = readAccount();
    $('#account-actions-out').hidden = Boolean(account);
    $('#account-actions-in').hidden = !account;
    $('#account-status').textContent = account
      ? `Акаунт підключено (ідентифікатор ${shortId(account.accountId)}).${account.syncedAt ? ` Останнє збереження в хмару: ${when(account.syncedAt)}.` : ' У хмару ще нічого не збережено.'}`
      : 'Акаунт не підключено: прогрес зберігається лише на цьому пристрої.';
  }

  function setBusy(value, label = '') {
    busy = value;
    for (const id of ['#account-enter-submit', '#account-upload', '#account-download', '#account-signout', '#account-delete', '#account-create', '#account-restore']) {
      const button = $(id); if (button) button.disabled = value;
    }
    if (label) $('#account-status').textContent = label;
  }

  function openDialog(step) {
    opener = document.activeElement;
    $('#account-dialog-error').textContent = '';
    $('#account-step-show').hidden = step !== 'show';
    $('#account-step-enter').hidden = step !== 'enter';
    $('#account-dialog').showModal();
  }
  function closeDialog() {
    pendingPhrase = ''; mode = null;
    $('#account-phrase-input').value = '';
    $('#account-words').replaceChildren();
    if ($('#account-dialog').open) $('#account-dialog').close();
  }

  function showPhrase(phrase) {
    $('#account-dialog-title').textContent = 'Твоя фраза для входу';
    const list = $('#account-words');
    list.replaceChildren(...phrase.split(' ').map(word => { const li = document.createElement('li'); li.textContent = word; return li; }));
    $('#account-saved-check').checked = false;
    $('#account-show-next').disabled = true;
    openDialog('show');
    $('#account-saved-check').focus();
  }

  function askPhrase(nextMode) {
    mode = nextMode;
    $('#account-dialog-title').textContent = nextMode === 'confirm' ? 'Перевір, що фразу записано' : 'Вхід фразою';
    $('#account-enter-help').textContent = nextMode === 'confirm'
      ? `Введи всі ${PHRASE_WORDS} слів зі свого запису. Досить перших чотирьох літер кожного слова.`
      : `Введи ${PHRASE_WORDS} слів своєї фрази через пробіл. Досить перших чотирьох літер кожного слова.`;
    $('#account-enter-submit').textContent = nextMode === 'confirm' ? 'Створити акаунт' : 'Увійти';
    $('#account-phrase-input').value = '';
    if (!$('#account-dialog').open) openDialog('enter');
    else { $('#account-step-show').hidden = true; $('#account-step-enter').hidden = false; }
    $('#account-phrase-input').focus();
  }

  async function upload(account, {force = false} = {}) {
    const key = await importAccountKey(account.rawKey);
    const blob = await encryptJson(await backupFlow.collectBackup(), key, account.accountId);
    try {
      return await vault.put(account.accountId, account.writeToken, blob, force ? null : (account.version ?? null));
    } catch (error) {
      if (error.code !== 'conflict') throw error;
      if (!await ctx.askConfirm('У хмарі є новіша версія прогресу з іншого пристрою. Перезаписати її прогресом із цього пристрою?', {ok: 'Перезаписати', danger: true})) return null;
      return vault.put(account.accountId, account.writeToken, blob, null);
    }
  }

  async function download(account) {
    const stored = await vault.get(account.accountId);
    if (!stored) return {found: false};
    const backup = await decryptJson(stored.blob, await importAccountKey(account.rawKey), account.accountId);
    const replaced = await backupFlow.restoreBackup(backup, `Замінити прогрес на цьому пристрої прогресом з акаунта (збережено ${when(stored.updatedAt)})?`);
    return {found: true, replaced, version: stored.version};
  }

  async function submitPhrase() {
    if (busy) return;
    const error = $('#account-dialog-error');
    const parsed = parsePhrase($('#account-phrase-input').value);
    if (!parsed.ok) { error.textContent = parsed.reason; return; }
    if (mode === 'confirm' && parsed.phrase !== pendingPhrase) { error.textContent = 'Фраза не збігається з показаною. Перевір запис і порядок слів.'; return; }
    error.textContent = 'Готуємо ключ шифрування… Це займає кілька секунд.';
    setBusy(true);
    try {
      const derived = await deriveAccount(parsed.phrase);
      const account = {accountId: derived.accountId, writeToken: derived.writeToken, rawKey: derived.rawKey, version: null, syncedAt: null};
      if (mode === 'confirm') {
        const version = await upload(account, {force: true});
        Object.assign(account, {version, syncedAt: new Date().toISOString()});
        if (!writeAccount(account)) throw new Error('Не вдалося зберегти акаунт у браузері.');
        closeDialog(); showToast('Акаунт створено, прогрес зашифровано й збережено в хмарі.');
      } else {
        const stored = await vault.get(account.accountId);
        if (!stored) { error.textContent = 'За цією фразою в хмарі нічого немає. Перевір кожне слово й порядок.'; return; }
        if (!writeAccount({...account, version: stored.version, syncedAt: stored.updatedAt})) throw new Error('Не вдалося зберегти акаунт у браузері.');
        closeDialog();
        const result = await download(readAccount());
        if (!result.replaced) showToast('Вхід виконано. Прогрес на цьому пристрої не змінено.');
      }
    } catch (err) {
      error.textContent = err.message || 'Не вдалося виконати дію.';
    } finally {
      setBusy(false); renderStatus();
    }
  }

  async function withAccount(action, okText) {
    const account = readAccount(); if (!account || busy) return;
    setBusy(true, 'Зачекай, обмінюємося даними з хмарою…');
    try {
      const outcome = await action(account);
      if (outcome !== null && outcome !== undefined) showToast(okText(outcome));
    } catch (err) { showToast(err.message || 'Не вдалося виконати дію.'); }
    finally { setBusy(false); renderStatus(); }
  }

  function bind() {
    if (!$('#account-panel')) return;
    renderStatus();
    $('#account-create').addEventListener('click', () => {
      try { pendingPhrase = generatePhrase(); } catch (err) { showToast(err.message); return; }
      showPhrase(pendingPhrase);
    });
    $('#account-saved-check').addEventListener('change', e => { $('#account-show-next').disabled = !e.target.checked; });
    $('#account-show-next').addEventListener('click', () => askPhrase('confirm'));
    $('#account-restore').addEventListener('click', () => askPhrase('login'));
    $('#account-step-enter').addEventListener('submit', e => { e.preventDefault(); submitPhrase(); });
    $('#account-dialog-cancel').addEventListener('click', closeDialog);
    $('#account-dialog').addEventListener('close', () => { pendingPhrase = ''; mode = null; $('#account-words').replaceChildren(); opener?.focus?.(); });
    $('#account-upload').addEventListener('click', () => withAccount(async account => {
      const version = await upload(account);
      if (version === null) return null;
      writeAccount({...account, version, syncedAt: new Date().toISOString()});
      return version;
    }, () => 'Прогрес зашифровано й збережено в хмарі.'));
    $('#account-download').addEventListener('click', () => withAccount(async account => {
      const result = await download(account);
      if (!result.found) return 'empty';
      if (result.replaced) writeAccount({...account, version: result.version, syncedAt: new Date().toISOString()});
      return null; // restoreBackup already told the learner whether progress was replaced
    }, () => 'У хмарі ще немає збереженого прогресу.'));
    $('#account-signout').addEventListener('click', async () => {
      if (!await ctx.askConfirm('Вийти з акаунта на цьому пристрої? Прогрес тут залишиться, а повернутися можна буде лише фразою.', {ok: 'Вийти'})) return;
      writeAccount(null); renderStatus(); showToast('Ти вийшов з акаунта на цьому пристрої.');
    });
    $('#account-delete').addEventListener('click', () => withAccount(async account => {
      if (!await ctx.askConfirm('Назавжди видалити зашифрований прогрес із хмари? Прогрес на цьому пристрої залишиться. Цю дію не можна скасувати.', {ok: 'Видалити', danger: true})) return null;
      await vault.remove(account.accountId, account.writeToken);
      writeAccount(null);
      return true;
    }, () => 'Дані акаунта видалено з хмари.'));
  }

  return {bind, renderStatus};
}
