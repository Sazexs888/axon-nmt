/**
 * Модуль M1 — Головний контролер улюбленця (pets/pet.js)
 * Підтримує 8 обраних високодеталізованих персонажів:
 * atomik, sigma, teabit, planetka, kometa, chorna_dira, molekula, sonechko.
 */

import { renderPixelSVG, renderVectorPetSVG, renderAvatarSVG, mergeFrames } from './pixel.js';
import { ACCESSORIES, ACCESSORY_PALETTE, getAccessoryOffset } from './accessories.js';
import { attachSpaceFx, spawnRewardParticles, isReducedMotion } from './space_fx.js';
import { showBubble } from './bubble.js';
import { ensurePetStyles } from './pet_styles.js';

import atomik from './atomik.js';

// Only the default character ships with the first load; the other eight (~38 KB
// each) are fetched when chosen. createPet() falls back to Atomik until then.
export const PET_REGISTRY = { atomik };
const PET_LOADERS = {
  sigma: () => import('./sigma.js'),
  teabit: () => import('./teabit.js'),
  planetka: () => import('./planetka.js'),
  kometa: () => import('./kometa.js'),
  chorna_dira: () => import('./chorna_dira.js'),
  molekula: () => import('./molekula.js'),
  sonechko: () => import('./sonechko.js')
};
export const PET_IDS = ['atomik', ...Object.keys(PET_LOADERS)];

/** Resolves once the character's data is in PET_REGISTRY (unknown ids → Atomik). */
export async function loadPetData(id) {
  if (PET_REGISTRY[id]) return PET_REGISTRY[id];
  const loader = PET_LOADERS[id];
  if (!loader) return PET_REGISTRY.atomik;
  try {
    PET_REGISTRY[id] = (await loader()).default;
    return PET_REGISTRY[id];
  } catch {
    return PET_REGISTRY.atomik;
  }
}

const STORAGE_KEY = 'vector_pet_corner_v1';

function loadSavedCorner() {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    if (val && val.startsWith('{')) {
      const parsed = JSON.parse(val);
      if (Number.isFinite(parsed.x) && Number.isFinite(parsed.y)) return parsed;
    }
    if (['tl', 'tr', 'bl', 'br'].includes(val)) return val;
  } catch (_) {}
  return 'br';
}

function saveCorner(corner) {
  try {
    localStorage.setItem(STORAGE_KEY, typeof corner === 'string' ? corner : JSON.stringify(corner));
  } catch (_) {}
}

export function createPet(container, {
  id = 'atomik',
  name,
  state = 'idle',
  scale = 3,
  accessory = 'none',
  enableSpaceFx,
  floating = false,
  renderMode = 'hd'
} = {}) {
  ensurePetStyles();
  const petData = PET_REGISTRY[id] || PET_REGISTRY.atomik;
  const displayName = name || petData.name;
  let currentState = petData.frames[state] ? state : 'idle';
  let currentAccessory = ACCESSORIES[accessory] ? accessory : 'none';
  let currentScale = [2, 3, 4].includes(scale) ? scale : 3;
  let frameIndex = 0;
  let collapsed = false;

  const root = document.createElement('div');
  root.className = `vpet-root vpet-state-${currentState}` + (floating ? ' vpet-floating' : '');

  const petBtn = document.createElement('button');
  petBtn.type = 'button';
  petBtn.className = 'vpet-btn';
  petBtn.setAttribute('aria-label', `Помічник ${displayName}`);

  const stage = document.createElement('div');
  stage.className = 'vpet-fx-stage';

  const petLayer = document.createElement('div');
  petLayer.className = 'vpet-layer-pet';
  petLayer.setAttribute('aria-hidden', 'true');
  stage.appendChild(petLayer);
  petBtn.appendChild(stage);

  const collapseBtn = document.createElement('button');
  collapseBtn.type = 'button';
  collapseBtn.className = 'vpet-collapse-btn';
  collapseBtn.setAttribute('aria-label', `Згорнути помічника ${displayName}`);
  collapseBtn.textContent = '–';
  collapseBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    collapsed = !collapsed;
    root.classList.toggle('vpet-collapsed', collapsed);
    collapseBtn.textContent = collapsed ? '+' : '–';
  });

  root.append(petBtn, collapseBtn);
  container.appendChild(root);

  const useSpaceFx = enableSpaceFx !== undefined ? enableSpaceFx : true;
  const fxController = attachSpaceFx(stage, {
    petId: petData.id,
    enableStardust: useSpaceFx,
    enableOrbit: Boolean(petData.orbitDefault)
  });

  const mergedPalette = { ...petData.palette, ...ACCESSORY_PALETTE };

  let currentMode = renderMode;

  function renderCurrentFrame() {
    const reduced = isReducedMotion();
    const stateKey = reduced ? 'idle' : currentState;
    if (currentMode === 'hd' || currentMode === 'physics') {
      const svg = renderVectorPetSVG(petData.id, {
        state: stateKey,
        accessory: currentAccessory,
        scale: currentScale,
        purePhysics: currentMode === 'physics'
      });
      petLayer.textContent = '';
      petLayer.appendChild(svg);
      return;
    }
    const framesList = petData.frames[stateKey] || petData.frames.idle;
    const rawFrame = framesList[reduced ? 0 : (frameIndex % framesList.length)];

    const accObj = ACCESSORIES[currentAccessory];
    const offset = getAccessoryOffset(petData.id);
    const finalFrame = accObj && accObj.frame
      ? mergeFrames(rawFrame, accObj.frame, offset.dx, offset.dy)
      : rawFrame;

    const svg = renderPixelSVG(finalFrame, mergedPalette, currentScale);
    petLayer.textContent = '';
    petLayer.appendChild(svg);
  }

  renderCurrentFrame();

  let timerId = null;
  function startLoop() {
    stopLoop();
    if (document.hidden || isReducedMotion()) return;
    timerId = setInterval(() => {
      if (document.hidden || isReducedMotion()) {
        renderCurrentFrame();
        return;
      }
      frameIndex = (frameIndex + 1) % 24;
      if (currentMode !== 'hd') renderCurrentFrame();
    }, 125); // 8 fps crisp frame animation + 60 fps CSS/RAF layer motion
  }

  function stopLoop() {
    if (timerId) {
      clearInterval(timerId);
      timerId = null;
    }
  }

  function onVisibilityChange() {
    if (document.hidden) stopLoop();
    else startLoop();
  }

  document.addEventListener('visibilitychange', onVisibilityChange);
  startLoop();

  let currentCorner = loadSavedCorner();
  let dragging = false;
  let startX = 0;
  let startY = 0;
  let curX = 0;
  let curY = 0;

  function getCornerCoords(corner) {
    const rect = container.getBoundingClientRect();
    const rootRect = root.getBoundingClientRect();
    const pad = 14;
    const maxW = Math.max(pad, rect.width - rootRect.width - pad);
    const maxH = Math.max(pad, rect.height - rootRect.height - pad);
    return {
      tl: { x: pad, y: pad },
      tr: { x: maxW, y: pad },
      bl: { x: pad, y: maxH },
      br: { x: maxW, y: maxH }
    }[corner] || { x: maxW, y: maxH };
  }

  function snapToCorner(corner) {
    if (!floating) return;
    if (typeof corner === 'object') {
      const rect = container.getBoundingClientRect();
      const rootRect = root.getBoundingClientRect();
      curX = Math.max(14, Math.min(Math.max(14, rect.width - rootRect.width - 14), corner.x * rect.width));
      curY = Math.max(14, Math.min(Math.max(14, rect.height - rootRect.height - 14), corner.y * rect.height));
      root.style.transform = `translate3d(${curX.toFixed(0)}px, ${curY.toFixed(0)}px, 0)`;
      return;
    }
    currentCorner = corner;
    saveCorner(corner);
    const pos = getCornerCoords(corner);
    curX = pos.x;
    curY = pos.y;
    root.style.transform = `translate3d(${curX.toFixed(0)}px, ${curY.toFixed(0)}px, 0)`;
  }

  if (floating) {
    container.style.position = container.style.position || 'relative';
    requestAnimationFrame(() => snapToCorner(currentCorner));

    petBtn.addEventListener('pointerdown', (e) => {
      dragging = true;
      root.classList.add('vpet-dragging');
      startX = e.clientX - curX;
      startY = e.clientY - curY;
      petBtn.setPointerCapture(e.pointerId);
    });

    petBtn.addEventListener('pointermove', (e) => {
      if (!dragging) return;
      curX = e.clientX - startX;
      curY = e.clientY - startY;
      root.style.transform = `translate3d(${curX.toFixed(0)}px, ${curY.toFixed(0)}px, 0)`;
    });

    const endDrag = (e) => {
      if (!dragging) return;
      dragging = false;
      root.classList.remove('vpet-dragging');
      try { petBtn.releasePointerCapture(e.pointerId); } catch (_) {}
      const rect = container.getBoundingClientRect();
      const rootRect = root.getBoundingClientRect();
      const maxX = Math.max(14, rect.width - rootRect.width - 14);
      const maxY = Math.max(14, rect.height - rootRect.height - 14);
      const nearLeft = curX <= 24, nearRight = maxX - curX <= 24, nearTop = curY <= 24, nearBottom = maxY - curY <= 24;
      if (nearLeft || nearRight || nearTop || nearBottom) {
        const corner = (nearTop ? 't' : nearBottom ? 'b' : curY < rect.height / 2 ? 't' : 'b') + (nearLeft ? 'l' : nearRight ? 'r' : curX < rect.width / 2 ? 'l' : 'r');
        snapToCorner(corner);
      } else {
        currentCorner = {x: Math.max(0, Math.min(1, curX / Math.max(1, rect.width))), y: Math.max(0, Math.min(1, curY / Math.max(1, rect.height)))};
        saveCorner(currentCorner);
      }
    };

    petBtn.addEventListener('pointerup', endDrag);
    petBtn.addEventListener('pointercancel', endDrag);
  }

  function setState(nextState) {
    if (!petData.frames[nextState]) return;
    root.classList.remove(`vpet-state-${currentState}`);
    currentState = nextState;
    root.classList.add(`vpet-state-${currentState}`);
    frameIndex = 0;
    renderCurrentFrame();
    if (nextState === 'happy' || nextState === 'cheer') {
      fxController.triggerSalute();
    }
  }

  function setAccessory(nextAcc) {
    currentAccessory = ACCESSORIES[nextAcc] ? nextAcc : 'none';
    renderCurrentFrame();
  }

  function setScale(nextScale) {
    if ([2, 3, 4].includes(nextScale)) {
      currentScale = nextScale;
      renderCurrentFrame();
    }
  }

  function triggerReward(type = 'plus1') {
    setState('happy');
    spawnRewardParticles(stage, type);
  }

  function showMessage(bubbleOpts) {
    return showBubble(root, bubbleOpts);
  }

  function destroy() {
    stopLoop();
    document.removeEventListener('visibilitychange', onVisibilityChange);
    fxController.destroy();
    if (root.parentNode) root.remove();
  }

  function setRenderMode(m) { currentMode = ['hd', 'physics', 'pixel'].includes(m) ? m : 'hd'; renderCurrentFrame(); }

  function resetPosition() {
    currentCorner = 'br';
    saveCorner(currentCorner);
    if (floating) requestAnimationFrame(() => snapToCorner(currentCorner));
  }

  return {
    setState,
    setRenderMode,
    setAccessory,
    setScale,
    triggerReward,
    showMessage,
    renderAvatar: (sc = 2) => renderAvatarSVG(petData.avatar, mergedPalette, sc),
    destroy,
    resetPosition,
    element: root
  };
}

export default createPet;
