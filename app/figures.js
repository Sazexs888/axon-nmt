// Accessible SVG generators for the «Освоїти з нуля» course.
// They are pure functions so the same figures work in static previews and in the app.
const escapeSvg = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const attrs = 'fill:none;stroke:currentColor;stroke-width:2.5';
// SVG <text> cannot hold KaTeX markup: turn simple TeX into readable plain text.
const plainMath = value => String(value ?? '').replace(/\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}/g, '$1/$2').replace(/\\cdot/g, '·').replace(/\$/g, '');

function wrapSvg(title, description, body, viewBox = '0 0 720 220') {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${viewBox}" role="img" aria-labelledby="course-fig-title course-fig-desc" focusable="false"><title id="course-fig-title">${escapeSvg(title)}</title><desc id="course-fig-desc">${escapeSvg(description)}</desc><style>text{font:600 20px system-ui,-apple-system,sans-serif;fill:#0f172a}.figure-line{fill:none;stroke:#0f172a;stroke-width:2.5;stroke-linecap:round;stroke-linejoin:round}.figure-mark{fill:#0d9488;stroke:#0f172a;stroke-width:2}.figure-soft{fill:#ccfbf1;stroke:#0d9488;stroke-width:2}</style><rect width="100%" height="100%" rx="14" fill="#f8fafc"/>${body}</svg>`;
}

export function renderCourseFigure(spec, title = 'Навчальна схема') {
  if (!spec || typeof spec !== 'object' || !spec.kind || !spec.data) throw new TypeError('Некоректні дані навчального рисунка');
  const description = spec.aria_label || spec.alt || spec.caption || title;
  const d = spec.data;
  if (spec.kind === 'number_line') {
    const min = Number(d.min), max = Number(d.max);
    if (!Number.isInteger(min) || !Number.isInteger(max) || max <= min || max - min > 60) throw new RangeError('Некоректний діапазон числової прямої');
    const x0 = 50, x1 = 670, y = 112, scale = (x1 - x0) / (max - min);
    const points = new Set((d.points || []).map(Number));
    const body = [`<line class="figure-line" x1="${x0}" y1="${y}" x2="${x1}" y2="${y}"/>`];
    for (let n = min; n <= max; n++) {
      const x = x0 + (n - min) * scale;
      const highlight = points.has(n) || (Number(d.highlight_multiples_of) > 0 && n % Number(d.highlight_multiples_of) === 0);
      body.push(`<circle ${highlight ? 'class="figure-mark"' : 'fill="currentColor"'} cx="${x.toFixed(1)}" cy="${y}" r="${highlight ? 7 : 3}"/>`);
      if (highlight || n === min || n === max || n === 0) body.push(`<text x="${x.toFixed(1)}" y="${y + 34}" text-anchor="middle">${n}</text>`);
    }
    return wrapSvg(title, description, body.join(''));
  }
  if (spec.kind === 'fraction_strip' || spec.kind === 'bar_model') {
    const total = Number(d.denominator ?? d.whole), filled = Number(d.filled ?? d.part);
    if (!Number.isInteger(total) || total < 1 || total > 1000 || !Number.isInteger(filled) || filled < 0 || filled > total) throw new RangeError('Некоректна модель частини й цілого');
    const x = 50, y = 72, w = 620, h = 68, unit = w / total;
    const step = total <= 24 ? 1 : Math.max(1, Math.floor(total / 20));
    const cells = [];
    for (let i = 0; i < total; i += step) {
      const size = Math.min(step, total - i) * unit;
      cells.push(`<rect class="${i < filled ? 'figure-soft' : 'figure-line'}" x="${(x + i * unit).toFixed(2)}" y="${y}" width="${size.toFixed(2)}" height="${h}"/>`);
    }
    return wrapSvg(title, description, `${cells.join('')}<text x="360" y="188" text-anchor="middle">Виділено ${filled} із ${total} рівних частин</text>`);
  }
  if (spec.kind === 'balance_scale') {
    const left = escapeSvg(plainMath(d.left || 'x')), right = escapeSvg(plainMath(d.right || 'число'));
    const body = `<line class="figure-line" x1="360" y1="45" x2="360" y2="165"/><path class="figure-soft" d="M300 165h120l-60-65z"/><line class="figure-line" x1="180" y1="78" x2="540" y2="78"/><line class="figure-line" x1="205" y1="78" x2="205" y2="130"/><line class="figure-line" x1="515" y1="78" x2="515" y2="130"/><path class="figure-soft" d="M155 130h100l-15 20h-70z"/><path class="figure-soft" d="M465 130h100l-15 20h-70z"/><text x="205" y="120" text-anchor="middle">${left}</text><text x="515" y="120" text-anchor="middle">${right}</text>`;
    return wrapSvg(title, description, body);
  }
  if (spec.kind === 'place_value_chart') {
    const labels = d.columns, digits = d.digits;
    if (!Array.isArray(labels) || !Array.isArray(digits) || !labels.length || labels.length !== digits.length || labels.length > 8) throw new TypeError('Некоректна таблиця розрядів');
    const cell = 620 / labels.length, y = 56;
    const body = labels.map((label, i) => {
      const x = 50 + cell * i;
      return `<rect class="figure-soft" x="${x.toFixed(2)}" y="${y}" width="${cell.toFixed(2)}" height="104"/><text x="${(x + cell / 2).toFixed(2)}" y="${y + 36}" text-anchor="middle">${escapeSvg(label)}</text><text x="${(x + cell / 2).toFixed(2)}" y="${y + 78}" text-anchor="middle" font-size="24">${escapeSvg(digits[i])}</text>`;
    }).join('');
    return wrapSvg(title, description, body);
  }
  throw new RangeError(`Невідомий тип навчального рисунка: ${escapeSvg(spec.kind)}`);
}
