/**
 * Модуль M1 — Гібридний рендер улюбленців (pets/pixel.js):
 * 1) renderVectorPetSVG(petId, {state, accessory, scale}) — високодеталізована багатошарова 60fps SVG-графіка
 * 2) renderPixelSVG(frame, palette, scale) — класичний 24×24 піксельний рендер з RLE-злиттям у <rect>
 * 3) renderAvatarSVG(avatarFrame, palette, scale) — іконка-аватар 16×16 для профілю
 */

const SVG_NS = 'http://www.w3.org/2000/svg';

export {ensureHdPetStyles} from './pixel_styles.js';
export {renderVectorPetSVG} from './vector_pet.js';

export function mergeFrames(baseFrame, overlayFrame, dx = 0, dy = 0) {
  if (!overlayFrame || !Array.isArray(overlayFrame)) return baseFrame;
  const h = baseFrame.length;
  const w = baseFrame[0].length;
  const result = baseFrame.map(row => row.split(''));

  for (let y = 0; y < overlayFrame.length; y++) {
    const row = overlayFrame[y];
    const ty = y + dy;
    if (ty < 0 || ty >= h) continue;
    for (let x = 0; x < row.length; x++) {
      const ch = row[x];
      if (ch === '.' || ch === ' ') continue;
      const tx = x + dx;
      if (tx >= 0 && tx < w) {
        result[ty][tx] = ch;
      }
    }
  }
  return result.map(r => r.join(''));
}

export function renderPixelSVG(frame, palette = {}, scale = 2) {
  const height = Array.isArray(frame) ? frame.length : 24;
  const width = height > 0 && frame[0] ? frame[0].length : 24;
  const pxWidth = width * scale;
  const pxHeight = height * scale;

  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('width', String(pxWidth));
  svg.setAttribute('height', String(pxHeight));
  svg.setAttribute('shape-rendering', 'crispEdges');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');
  svg.style.imageRendering = 'pixelated';
  svg.style.display = 'block';
  svg.style.overflow = 'visible';

  for (let y = 0; y < height; y++) {
    const row = frame[y] || '';
    let x = 0;
    while (x < width) {
      const ch = row[x];
      const color = ch && ch !== '.' && ch !== ' ' ? palette[ch] : null;
      if (!color) {
        x++;
        continue;
      }
      let runWidth = 1;
      while (x + runWidth < width && row[x + runWidth] === ch) {
        runWidth++;
      }
      const rect = document.createElementNS(SVG_NS, 'rect');
      rect.setAttribute('x', String(x));
      rect.setAttribute('y', String(y));
      rect.setAttribute('width', String(runWidth));
      rect.setAttribute('height', '1');
      rect.setAttribute('fill', color);
      svg.appendChild(rect);
      x += runWidth;
    }
  }

  return svg;
}

export function renderAvatarSVG(avatarFrame, palette = {}, scale = 2) {
  return renderPixelSVG(avatarFrame, palette, scale);
}

export default renderPixelSVG;
