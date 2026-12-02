// Custom avatar & background photo storage + client-side canvas compression.
// Stored separately from state so large base64 images never bloat backups or cloud sync.

const AVATAR_KEY = 'vektor-custom-avatar';
const BG_KEY = 'vektor-custom-bg';
const BG_DIM_KEY = 'vektor-custom-bg-dim';

function safeGet(key, fallback = '') {
  try { return globalThis.localStorage?.getItem(key) ?? fallback; } catch { return fallback; }
}

function safeSet(key, value) {
  try {
    if (value == null || value === '') globalThis.localStorage?.removeItem(key);
    else globalThis.localStorage?.setItem(key, String(value));
    return true;
  } catch {
    return false;
  }
}

export function getCustomAvatar() { return safeGet(AVATAR_KEY, ''); }
export function getCustomBackground() { return safeGet(BG_KEY, ''); }
export function getCustomBackgroundDim() {
  const n = Number(safeGet(BG_DIM_KEY, '45'));
  return Number.isFinite(n) ? Math.max(0, Math.min(85, Math.round(n))) : 45;
}

export async function compressImageFile(file, {maxSize = 256, square = false, quality = 0.84} = {}) {
  if (!file || !String(file.type || '').startsWith('image/')) throw new Error('invalid_type');
  const dataUrl = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ''));
    reader.onerror = () => reject(new Error('read_error'));
    reader.readAsDataURL(file);
  });
  const img = await new Promise((resolve, reject) => {
    const el = new Image();
    el.onload = () => resolve(el);
    el.onerror = () => reject(new Error('decode_error'));
    el.src = dataUrl;
  });

  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return dataUrl;

  if (square) {
    canvas.width = maxSize;
    canvas.height = maxSize;
    const side = Math.min(img.naturalWidth || img.width, img.naturalHeight || img.height);
    const sx = Math.max(0, Math.floor(((img.naturalWidth || img.width) - side) / 2));
    const sy = Math.max(0, Math.floor(((img.naturalHeight || img.height) - side) / 2));
    ctx.drawImage(img, sx, sy, side, side, 0, 0, maxSize, maxSize);
  } else {
    const w = img.naturalWidth || img.width || maxSize;
    const h = img.naturalHeight || img.height || maxSize;
    const scale = Math.min(1, maxSize / Math.max(w, h));
    canvas.width = Math.max(1, Math.round(w * scale));
    canvas.height = Math.max(1, Math.round(h * scale));
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  }

  const webp = canvas.toDataURL('image/webp', quality);
  return webp.startsWith('data:image/webp') ? webp : canvas.toDataURL('image/jpeg', quality);
}

export function applyCustomMedia(doc = globalThis.document) {
  if (!doc?.body || typeof doc.querySelectorAll !== 'function' || typeof doc.getElementById !== 'function') return;
  const avatar = getCustomAvatar();
  doc.querySelectorAll('.avatar,.top-avatar').forEach(node => {
    if (avatar) {
      node.style.backgroundImage = `url("${avatar}")`;
      node.classList.add('has-photo');
      node.textContent = '';
    } else {
      node.style.backgroundImage = '';
      node.classList.remove('has-photo');
    }
  });

  const bg = getCustomBackground();
  const dim = getCustomBackgroundDim();
  let layer = doc.getElementById('axon-custom-bg-layer');
  if (bg) {
    if (!layer) {
      layer = doc.createElement('div');
      layer.id = 'axon-custom-bg-layer';
      layer.setAttribute('aria-hidden', 'true');
      doc.body.prepend(layer);
    }
    layer.style.backgroundImage = `linear-gradient(color-mix(in srgb, var(--bg) ${dim}%, transparent), color-mix(in srgb, var(--bg) ${dim}%, transparent)), url("${bg}")`;
    doc.body.classList.add('has-custom-bg');
  } else {
    layer?.remove();
    doc.body.classList.remove('has-custom-bg');
  }

  const clearAvBtn = doc.getElementById('avatar-photo-clear');
  if (clearAvBtn) clearAvBtn.disabled = !avatar;
  const clearBgBtn = doc.getElementById('bg-photo-clear');
  if (clearBgBtn) clearBgBtn.disabled = !bg;
  const dimInput = doc.getElementById('bg-photo-dim');
  if (dimInput && doc.activeElement !== dimInput) dimInput.value = String(dim);
  const dimOut = doc.getElementById('bg-photo-dim-output');
  if (dimOut) dimOut.value = `${dim}%`;
}

export function bindCustomMediaControls({doc = globalThis.document, showToast = () => {}, onChange = () => {}} = {}) {
  if (!doc) return;
  doc.getElementById('avatar-photo-input')?.addEventListener('change', async e => {
    const file = e.target?.files?.[0];
    if (!file) return;
    try {
      const compressed = await compressImageFile(file, {maxSize: 256, square: true, quality: 0.84});
      if (!safeSet(AVATAR_KEY, compressed)) {
        showToast('Не вдалося зберегти фото (брак пам’яті браузера).');
        return;
      }
      applyCustomMedia(doc);
      onChange();
      showToast('Фото аватара оновлено.');
    } catch {
      showToast('Обери зображення у форматі JPG, PNG або WebP.');
    } finally {
      e.target.value = '';
    }
  });

  doc.getElementById('avatar-photo-clear')?.addEventListener('click', () => {
    safeSet(AVATAR_KEY, '');
    applyCustomMedia(doc);
    onChange();
    showToast('Фото аватара прибрано.');
  });

  doc.getElementById('bg-photo-input')?.addEventListener('change', async e => {
    const file = e.target?.files?.[0];
    if (!file) return;
    try {
      const compressed = await compressImageFile(file, {maxSize: 1600, square: false, quality: 0.78});
      if (!safeSet(BG_KEY, compressed)) {
        showToast('Фото завелике для пам’яті браузера — спробуй менший файл.');
        return;
      }
      applyCustomMedia(doc);
      showToast('Фонове зображення встановлено.');
    } catch {
      showToast('Обери зображення у форматі JPG, PNG або WebP.');
    } finally {
      e.target.value = '';
    }
  });

  doc.getElementById('bg-photo-clear')?.addEventListener('click', () => {
    safeSet(BG_KEY, '');
    applyCustomMedia(doc);
    showToast('Фонове зображення прибрано.');
  });

  doc.getElementById('bg-photo-dim')?.addEventListener('input', e => {
    safeSet(BG_DIM_KEY, String(e.target.value));
    applyCustomMedia(doc);
  });
}
