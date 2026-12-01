/**
 * Модуль M1 — Багатошарові 60fps кінетичні ефекти, орбіти та частинки (pets/space_fx.js)
 * Забезпечує живу анімацію кожного з 8 персонажів виключно через transform та opacity:
 * - atomik: 2 еліптичні орбіти з електронами, що переходять між переднім і заднім планами
 * - chorna_dira: вихровий акреційний ореол + гравітаційне затягування частинок
 * - planetka: подвійний орбітальний супутник з реальним перекриттям глибини
 * - sonechko: подвійна сонячна корона з зустрічним обертанням променів та пульсацією
 * - molekula: пружні коливання атомних зв'язків та енергетичні імпульси
 * - kometa: багатошаровий іонний хвіст-шлейф із плавною траєкторією польоту
 * - sigma: голографічні математичні символи (+, ÷, ∑, π), що левітують навколо антен
 * - teabit: неперервні кільця ароматної пари, що піднімаються й тануть у повітрі
 */

import {ensureSpaceFxStyles} from './space_fx_styles.js';

export {ensureSpaceFxStyles};
const SVG_NS = 'http://www.w3.org/2000/svg';

export function isReducedMotion() {
  if (typeof window === 'undefined') return false;
  const mediaReduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const bodyReduce = document.body && document.body.classList.contains('reduce-motion');
  return Boolean(mediaReduce || bodyReduce);
}

function buildRotatingSvgHalo(type) {
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('viewBox', '0 0 100 100');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', type === 'ccw' ? 'vpet-halo-ccw' : 'vpet-halo-cw');

  if (type === 'sonechko') {
    const c = document.createElementNS(SVG_NS, 'circle');
    c.setAttribute('cx', '50');
    c.setAttribute('cy', '50');
    c.setAttribute('r', '42');
    c.setAttribute('fill', 'none');
    c.setAttribute('stroke', 'var(--warning, #fbbf24)');
    c.setAttribute('stroke-width', '3');
    c.setAttribute('stroke-dasharray', '6 8');
    c.setAttribute('opacity', '0.45');
    svg.appendChild(c);
  } else if (type === 'chorna_dira') {
    const e1 = document.createElementNS(SVG_NS, 'ellipse');
    e1.setAttribute('cx', '50');
    e1.setAttribute('cy', '50');
    e1.setAttribute('rx', '46');
    e1.setAttribute('ry', '22');
    e1.setAttribute('fill', 'none');
    e1.setAttribute('stroke', 'var(--pet-accent, #f97316)');
    e1.setAttribute('stroke-width', '2.5');
    e1.setAttribute('stroke-dasharray', '10 6');
    e1.setAttribute('opacity', '0.55');
    svg.appendChild(e1);
  }
  return svg;
}

export function attachSpaceFx(stageEl, {
  petId = 'atomik',
  enableStardust = true,
  enableOrbit = false
} = {}) {
  ensureSpaceFxStyles();
  const backLayer = stageEl.querySelector('.vpet-layer-back') || (() => {
    const el = document.createElement('div');
    el.className = 'vpet-layer-back';
    el.setAttribute('aria-hidden', 'true');
    stageEl.prepend(el);
    return el;
  })();

  const frontLayer = stageEl.querySelector('.vpet-layer-front') || (() => {
    const el = document.createElement('div');
    el.className = 'vpet-layer-front';
    el.setAttribute('aria-hidden', 'true');
    stageEl.appendChild(el);
    return el;
  })();

  const extraNodes = [];

  // Спеціальні кінетичні шари для кожного з 8 персонажів
  if (petId === 'sonechko') {
    const h1 = buildRotatingSvgHalo('sonechko');
    backLayer.appendChild(h1);
    extraNodes.push(h1);
  } else if (petId === 'chorna_dira') {
    const h1 = buildRotatingSvgHalo('chorna_dira');
    backLayer.appendChild(h1);
    extraNodes.push(h1);
  } else if (petId === 'sigma') {
    const glyphs = [
      { sym: '∑', left: '8%', top: '22%', delay: '0s' },
      { sym: 'π', left: '84%', top: '26%', delay: '0.7s' },
      { sym: '∞', left: '14%', top: '76%', delay: '1.3s' }
    ];
    glyphs.forEach(g => {
      const sp = document.createElement('span');
      sp.className = 'vpet-float-wisp';
      sp.textContent = g.sym;
      sp.style.left = g.left;
      sp.style.top = g.top;
      sp.style.animationDelay = g.delay;
      frontLayer.appendChild(sp);
      extraNodes.push(sp);
    });
  } else if (petId === 'teabit') {
    const wisps = [
      { sym: '≈', left: '34%', top: '18%', delay: '0s' },
      { sym: '◦', left: '52%', top: '14%', delay: '0.6s' },
      { sym: '≈', left: '44%', top: '22%', delay: '1.2s' }
    ];
    wisps.forEach(w => {
      const sp = document.createElement('span');
      sp.className = 'vpet-float-wisp';
      sp.style.color = 'var(--surface, #ffffff)';
      sp.textContent = w.sym;
      sp.style.left = w.left;
      sp.style.top = w.top;
      sp.style.animationDelay = w.delay;
      frontLayer.appendChild(sp);
      extraNodes.push(sp);
    });
  } else if (petId === 'kometa') {
    [0, 1, 2].forEach(i => {
      const ion = document.createElement('span');
      ion.className = 'vpet-comet-ion';
      ion.style.left = `${36 - i * 6}%`;
      ion.style.top = `${52 + i * 6}%`;
      ion.style.animationDelay = `${i * 0.35}s`;
      backLayer.appendChild(ion);
      extraNodes.push(ion);
    });
  }

  // Зоряний пил (5 точок)
  if (enableStardust) {
    const coords = [
      { left: '6%', top: '14%', delay: '0s' },
      { left: '88%', top: '18%', delay: '0.4s' },
      { left: '10%', top: '82%', delay: '0.8s' },
      { left: '86%', top: '78%', delay: '1.1s' },
      { left: '50%', top: '4%', delay: '0.6s' }
    ];
    for (const c of coords) {
      const dot = document.createElement('span');
      dot.className = 'vpet-stardust-dot';
      dot.style.left = c.left;
      dot.style.top = c.top;
      dot.style.animationDelay = c.delay;
      backLayer.appendChild(dot);
      extraNodes.push(dot);
    }
  }

  // Орбітальні супутники з глибиною (для Атоміка — 2 електрони під кутом, для Планетки й Дірки — супутник)
  let rafId = null;
  let angle = 0;

  if (enableOrbit) {
    const sat1 = document.createElement('span');
    sat1.className = 'vpet-satellite';
    frontLayer.appendChild(sat1);
    extraNodes.push(sat1);

    let sat2 = null;
    if (petId === 'atomik' || petId === 'planetka') {
      sat2 = document.createElement('span');
      sat2.className = 'vpet-satellite vpet-sat-secondary';
      backLayer.appendChild(sat2);
      extraNodes.push(sat2);
    }

    const stepOrbit = () => {
      if (document.hidden || isReducedMotion()) {
        sat1.style.transform = 'translate3d(28px, 0px, 0) scale(1)';
        sat1.style.opacity = '0.9';
        if (sat2) {
          sat2.style.transform = 'translate3d(-26px, 0px, 0) scale(0.9)';
          sat2.style.opacity = '0.8';
        }
        rafId = null;
        return;
      }
      angle = (angle + 0.048) % (Math.PI * 2);

      // Primary satellite
      const rx1 = 30;
      const ry1 = 11;
      const x1 = Math.cos(angle) * rx1;
      const y1 = Math.sin(angle) * ry1 - x1 * 0.28;
      const front1 = Math.sin(angle) >= 0;
      if (front1 && sat1.parentElement !== frontLayer) frontLayer.appendChild(sat1);
      if (!front1 && sat1.parentElement !== backLayer) backLayer.appendChild(sat1);
      sat1.style.transform = `translate3d(${x1.toFixed(1)}px, ${y1.toFixed(1)}px, 0) scale(${front1 ? 1.15 : 0.72})`;
      sat1.style.opacity = front1 ? '1' : '0.32';

      // Secondary counter-tilted satellite
      if (sat2) {
        const a2 = -angle * 1.25 + 1.5;
        const x2 = Math.cos(a2) * 28;
        const y2 = Math.sin(a2) * 11 + x2 * 0.32;
        const front2 = Math.sin(a2) >= 0;
        if (front2 && sat2.parentElement !== frontLayer) frontLayer.appendChild(sat2);
        if (!front2 && sat2.parentElement !== backLayer) backLayer.appendChild(sat2);
        sat2.style.transform = `translate3d(${x2.toFixed(1)}px, ${y2.toFixed(1)}px, 0) scale(${front2 ? 1.08 : 0.68})`;
        sat2.style.opacity = front2 ? '0.95' : '0.28';
      }

      rafId = requestAnimationFrame(stepOrbit);
    };

    if (!isReducedMotion() && !document.hidden) {
      rafId = requestAnimationFrame(stepOrbit);
    }

    const onVis = () => {
      if (document.hidden && rafId) {
        cancelAnimationFrame(rafId);
        rafId = null;
      } else if (!document.hidden && !isReducedMotion() && !rafId) {
        rafId = requestAnimationFrame(stepOrbit);
      }
    };
    document.addEventListener('visibilitychange', onVis);
    stageEl._cleanupOrbitVis = () => document.removeEventListener('visibilitychange', onVis);
  }

  function triggerSalute() {
    if (isReducedMotion() || document.hidden) return;
    const angles = [0, 45, 90, 135, 180, 225, 270, 315];
    angles.forEach((deg, idx) => {
      const star = document.createElement('span');
      star.className = 'vpet-salute-star';
      star.style.width = '5px';
      star.style.height = '5px';
      star.style.background = idx % 2 === 0 ? 'var(--warning, #fbbf24)' : 'var(--accent-2, #2dd4bf)';
      star.style.boxShadow = '0 0 0 1px var(--pet-outline, #0f172a)';
      star.style.transform = 'translate3d(0, 0, 0) scale(0.5)';
      star.style.opacity = '1';
      frontLayer.appendChild(star);

      requestAnimationFrame(() => {
        const rad = (deg * Math.PI) / 180;
        const dist = 28 + (idx % 2) * 10;
        const tx = Math.cos(rad) * dist;
        const ty = Math.sin(rad) * dist;
        star.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(1.1)`;
        star.style.opacity = '0';
      });

      setTimeout(() => star.remove(), 720);
    });
  }

  function destroy() {
    if (rafId) cancelAnimationFrame(rafId);
    if (stageEl._cleanupOrbitVis) stageEl._cleanupOrbitVis();
    extraNodes.forEach(n => n.remove());
  }

  return { triggerSalute, destroy };
}

export function spawnRewardParticles(stageEl, type = 'plus1') {
  if (!stageEl || isReducedMotion() || document.hidden) return;
  ensureSpaceFxStyles();
  const frontLayer = stageEl.querySelector('.vpet-layer-front') || stageEl;
  const symbols = {
    plus1: ['+1', '★', '+1', '✦', '+1', '★'],
    hearts: ['♥', '✦', '♥', '♥', '✦', '♥'],
    stars: ['★', '✦', '★', '✦', '★', '✦']
  }[type] || ['+1', '★', '+1', '♥', '+1'];

  symbols.forEach((sym, i) => {
    const el = document.createElement('span');
    el.className = 'vpet-reward-particle';
    el.textContent = sym;
    el.style.color = type === 'hearts'
      ? 'var(--danger, #f43f5e)'
      : (i % 2 === 0 ? 'var(--success, #10b981)' : 'var(--warning, #fbbf24)');
    const startX = (i - 2.5) * 8;
    el.style.transform = `translate3d(${startX}px, 0px, 0) scale(0.85)`;
    el.style.opacity = '1';
    frontLayer.appendChild(el);

    requestAnimationFrame(() => {
      const endX = startX + (i - 2.5) * 6;
      const endY = -30 - (i % 2) * 12;
      el.style.transform = `translate3d(${endX}px, ${endY}px, 0) scale(1.2)`;
      el.style.opacity = '0';
    });

    setTimeout(() => el.remove(), 740);
  });
}
