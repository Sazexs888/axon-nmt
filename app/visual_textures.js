/**
 * Модуль M3 — Процедурні текстури поверхні для навчального PWA «Вектор»
 * Чистий ES-модуль без зовнішніх залежностей. Кожен data-URI <= 1 КБ (ліміт <= 4 КБ).
 * Працює на світлих і темних темах, без анімацій.
 */

function clampIntensity(val) {
  const num = Number(val);
  if (Number.isNaN(num)) return 0.35;
  return Math.max(0, Math.min(1, num));
}

function encodeSvgColor(color) {
  const raw = String(color || '#64748b').trim();
  return raw
    .replace(/%/g, '%25')
    .replace(/#/g, '%23')
    .replace(/\(/g, '%28')
    .replace(/\)/g, '%29')
    .replace(/\s+/g, '%20');
}

function svgUri(svgContent) {
  return `url("data:image/svg+xml;utf8,${svgContent}")`;
}

export const TEXTURES = {
  'paper-smooth': {
    name: 'Гладкий папір',
    css(color = '#64748b', intensity = 0.35) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op = +(0.03 + k * 0.16).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'>` +
        `<filter id='f'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/>` +
        `<feColorMatrix type='matrix' values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 ${op} 0'/></filter>` +
        `<rect width='120' height='120' fill='${c}' filter='url(%23f)'/></svg>`
      );
    }
  },

  'paper-kraft': {
    name: 'Крафтовий папір',
    css(color = '#78553a', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op1 = +(0.05 + k * 0.24).toFixed(3);
      const op2 = +(0.02 + k * 0.09).toFixed(3);
      const noise = svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='140' height='140'>` +
        `<filter id='k'><feTurbulence type='fractalNoise' baseFrequency='0.45 1.15' numOctaves='3' seed='4' stitchTiles='stitch'/>` +
        `<feColorMatrix type='matrix' values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 ${op1} 0'/></filter>` +
        `<rect width='140' height='140' fill='${c}' filter='url(%23k)'/>` +
        `<path d='M12 24h9M68 84h14M104 42h7M34 116h11' stroke='${c}' stroke-opacity='${op2}' stroke-width='1.2'/></svg>`
      );
      return noise;
    }
  },

  'paper-watercolor': {
    name: 'Акварельний папір',
    css(color = '#5b7285', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op = +(0.05 + k * 0.25).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'>` +
        `<filter id='w'><feTurbulence type='turbulence' baseFrequency='0.045' numOctaves='3' seed='7' stitchTiles='stitch'/>` +
        `<feColorMatrix type='matrix' values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 ${op} 0'/></filter>` +
        `<rect width='160' height='160' fill='${c}' filter='url(%23w)'/></svg>`
      );
    }
  },

  'notebook-grid': {
    name: 'Зошит у клітинку',
    css(color = '#4a6fa5', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const opGrid = +(0.06 + k * 0.28).toFixed(3);
      const opMargin = +(0.14 + k * 0.42).toFixed(3);
      const gridSvg = svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='20' height='20'>` +
        `<path d='M20 0H0v20' fill='none' stroke='${c}' stroke-width='1' stroke-opacity='${opGrid}'/></svg>`
      );
      const marginGrad = `linear-gradient(90deg, transparent 54px, rgba(225, 65, 75, ${opMargin}) 54px, rgba(225, 65, 75, ${opMargin}) 56px, transparent 56px)`;
      return `${marginGrad}, ${gridSvg}`;
    }
  },

  'notebook-lines': {
    name: 'Зошит у лінійку',
    css(color = '#4a6fa5', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const opLine = +(0.07 + k * 0.30).toFixed(3);
      const opMargin = +(0.14 + k * 0.42).toFixed(3);
      const lineSvg = svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='28' height='28'>` +
        `<line x1='0' y1='27.5' x2='28' y2='27.5' stroke='${c}' stroke-width='1' stroke-opacity='${opLine}'/></svg>`
      );
      const marginGrad = `linear-gradient(90deg, transparent 54px, rgba(225, 65, 75, ${opMargin}) 54px, rgba(225, 65, 75, ${opMargin}) 56px, transparent 56px)`;
      return `${marginGrad}, ${lineSvg}`;
    }
  },

  'asphalt': {
    name: 'Асфальт',
    css(color = '#64748b', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op = +(0.06 + k * 0.30).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='128' height='128'>` +
        `<filter id='a'><feTurbulence type='turbulence' baseFrequency='0.65' numOctaves='3' seed='11' stitchTiles='stitch'/>` +
        `<feColorMatrix type='matrix' values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 ${op} -0.02'/></filter>` +
        `<rect width='128' height='128' fill='${c}' filter='url(%23a)'/></svg>`
      );
    }
  },

  'linen': {
    name: 'Льняне полотно',
    css(color = '#78716c', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op1 = +(0.05 + k * 0.22).toFixed(3);
      const op2 = +(0.03 + k * 0.14).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='8' height='8'>` +
        `<path d='M0 1h8M0 5h8' stroke='${c}' stroke-width='1' stroke-opacity='${op1}'/>` +
        `<path d='M1 0v8M5 0v8' stroke='${c}' stroke-width='1' stroke-opacity='${op2}'/></svg>`
      );
    }
  },

  'film-grain': {
    name: 'Плівкове зерно',
    css(color = '#94a3b8', intensity = 0.35) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op = +(0.05 + k * 0.26).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='96' height='96'>` +
        `<filter id='g'><feTurbulence type='fractalNoise' baseFrequency='1.35' numOctaves='2' seed='19' stitchTiles='stitch'/>` +
        `<feColorMatrix type='matrix' values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 ${op} 0'/></filter>` +
        `<rect width='96' height='96' fill='${c}' filter='url(%23g)'/></svg>`
      );
    }
  },

  'chalkboard': {
    name: 'Шкільна дошка',
    css(color = '#94a3b8', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op1 = +(0.04 + k * 0.20).toFixed(3);
      const op2 = +(0.02 + k * 0.10).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='144' height='144'>` +
        `<filter id='c'><feTurbulence type='fractalNoise' baseFrequency='0.18 0.72' numOctaves='2' seed='23' stitchTiles='stitch'/>` +
        `<feColorMatrix type='matrix' values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 ${op1} 0'/></filter>` +
        `<rect width='144' height='144' fill='${c}' filter='url(%23c)'/>` +
        `<path d='M0 36L144 12M0 108L144 84' stroke='${c}' stroke-width='6' stroke-opacity='${op2}'/></svg>`
      );
    }
  },

  'marble': {
    name: 'Мармур',
    css(color = '#7c6f79', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op1 = +(0.05 + k * 0.24).toFixed(3);
      const op2 = +(0.03 + k * 0.14).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180' viewBox='0 0 180 180'>` +
        `<path d='M-10 35C35 20 65 55 110 40S160 15 190 30M-10 115C40 95 85 140 135 110S165 85 190 105' fill='none' stroke='${c}' stroke-width='1.5' stroke-opacity='${op1}'/>` +
        `<path d='M25 -10C45 40 15 95 55 140S95 165 110 190M110 -10C130 35 105 75 145 120S170 160 185 190' fill='none' stroke='${c}' stroke-width='0.9' stroke-opacity='${op2}'/></svg>`
      );
    }
  },

  'blueprint': {
    name: 'Міліметрівка',
    css(color = '#38bdf8', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const opMinor = +(0.04 + k * 0.15).toFixed(3);
      const opMajor = +(0.09 + k * 0.30).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='50' height='50'>` +
        `<defs><pattern id='s' width='10' height='10' patternUnits='userSpaceOnUse'>` +
        `<path d='M10 0H0v10' fill='none' stroke='${c}' stroke-width='0.6' stroke-opacity='${opMinor}'/></pattern></defs>` +
        `<rect width='50' height='50' fill='url(%23s)'/>` +
        `<path d='M50 0H0v50' fill='none' stroke='${c}' stroke-width='1.1' stroke-opacity='${opMajor}'/></svg>`
      );
    }
  },

  'parchment': {
    name: 'Пергамент',
    css(color = '#8b6b43', intensity = 0.4) {
      const k = clampIntensity(intensity);
      if (k === 0) return 'none';
      const c = encodeSvgColor(color);
      const op1 = +(0.05 + k * 0.24).toFixed(3);
      const op2 = +(0.03 + k * 0.14).toFixed(3);
      return svgUri(
        `<svg xmlns='http://www.w3.org/2000/svg' width='150' height='150'>` +
        `<filter id='p'><feTurbulence type='fractalNoise' baseFrequency='0.065' numOctaves='3' seed='31' stitchTiles='stitch'/>` +
        `<feColorMatrix type='matrix' values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 ${op1} 0'/></filter>` +
        `<rect width='150' height='150' fill='${c}' filter='url(%23p)'/>` +
        `<circle cx='38' cy='44' r='16' fill='${c}' fill-opacity='${op2}'/>` +
        `<circle cx='114' cy='108' r='22' fill='${c}' fill-opacity='${op2}'/></svg>`
      );
    }
  },

  'none': {
    name: 'Без текстури',
    css() {
      return 'none';
    }
  }
};

export default TEXTURES;
