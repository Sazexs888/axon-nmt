// Markup helpers of the vector pets: optic visor and accessories (moved out of pixel.js in task 66).
/**
 * Будує стильні не-мультяшні кібер/фотонні оптичні лінзи (або чистий науковий режим без очей).
 */
export function buildOpticVisorMarkup(cx, cy, state, {
  glowColor = 'var(--accent-2, #2dd4bf)',
  coreColor = '#ffffff',
  purePhysics = false
} = {}) {
  if (purePhysics) return '';
  const lx = cx - 7.5;
  const rx = cx + 7.5;

  if (state === 'sleep') {
    return `
      <g class="vpet-optics" opacity="0.78">
        <line x1="${lx - 3.8}" y1="${cy}" x2="${lx + 3.8}" y2="${cy}" stroke="${glowColor}" stroke-width="2.2" stroke-linecap="round"/>
        <line x1="${rx - 3.8}" y1="${cy}" x2="${rx + 3.8}" y2="${cy}" stroke="${glowColor}" stroke-width="2.2" stroke-linecap="round"/>
        <circle cx="${cx}" cy="${cy + 5.5}" r="1.4" fill="${glowColor}" class="vpet-pulse-aura-fast"/>
      </g>
    `;
  }

  if (state === 'happy' || state === 'cheer') {
    return `
      <g class="vpet-optics">
        <path d="M ${lx - 4} ${cy + 1.5} L ${lx} ${cy - 3} L ${lx + 4} ${cy + 1.5}" fill="none" stroke="${coreColor}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M ${rx - 4} ${cy + 1.5} L ${rx} ${cy - 3} L ${rx + 4} ${cy + 1.5}" fill="none" stroke="${coreColor}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M ${cx - 4.5} ${cy + 4.5} Q ${cx} ${cy + 7.5} ${cx + 4.5} ${cy + 4.5}" fill="none" stroke="${glowColor}" stroke-width="2" stroke-linecap="round"/>
      </g>
    `;
  }

  if (state === 'think') {
    return `
      <g class="vpet-optics">
        <!-- Analytical asymmetric cyber-lenses + scanning HUD ring -->
        <rect x="${lx - 3.8}" y="${cy - 1.8}" width="7.6" height="3.6" rx="1.8" fill="${coreColor}" stroke="${glowColor}" stroke-width="1.2"/>
        <circle cx="${rx}" cy="${cy}" r="3.8" fill="none" stroke="${coreColor}" stroke-width="2"/>
        <circle cx="${rx}" cy="${cy}" r="1.5" fill="${glowColor}"/>
        <line x1="${cx - 3.5}" y1="${cy + 5.5}" x2="${cx + 3.5}" y2="${cy + 5.5}" stroke="${glowColor}" stroke-width="1.8" stroke-dasharray="2 2"/>
      </g>
    `;
  }

  if (state === 'wave') {
    return `
      <g class="vpet-optics">
        <rect x="${lx - 3}" y="${cy - 3.8}" width="6" height="7.6" rx="3" fill="${coreColor}" stroke="${glowColor}" stroke-width="1.4"/>
        <path d="M ${rx - 4} ${cy + 1} L ${rx} ${cy - 2.8} L ${rx + 4} ${cy + 1}" fill="none" stroke="${coreColor}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M ${cx - 3.5} ${cy + 5} Q ${cx} ${cy + 7.2} ${cx + 3.5} ${cy + 5}" fill="none" stroke="${glowColor}" stroke-width="1.8" stroke-linecap="round"/>
      </g>
    `;
  }

  // 'idle' or 'blink' — Sleek luminous photonic capsule lenses (no childish cartoon cheeks/mouths)
  return `
    <g class="vpet-optics vpet-optic-scan">
      <rect x="${lx - 2.8}" y="${cy - 4}" width="5.6" height="8" rx="2.8" fill="${coreColor}" stroke="${glowColor}" stroke-width="1.4"/>
      <rect x="${rx - 2.8}" y="${cy - 4}" width="5.6" height="8" rx="2.8" fill="${coreColor}" stroke="${glowColor}" stroke-width="1.4"/>
      <circle cx="${lx}" cy="${cy - 1.4}" r="1.2" fill="${glowColor}"/>
      <circle cx="${rx}" cy="${cy - 1.4}" r="1.2" fill="${glowColor}"/>
    </g>
  `;
}

export function buildAccessoryMarkup(accessory, petId) {
  if (!accessory || accessory === 'none') return '';
  const dyMap = {
    atomik: -2,
    sigma: -4,
    teabit: 0,
    planetka: -2,
    kometa: -6,
    chorna_dira: -2,
    molekula: 10,
    sonechko: -4,
  };
  const dxMap = { kometa: 10 };
  const dx = dxMap[petId] || 0;
  const dy = dyMap[petId] || 0;

  if (accessory === 'grad_cap') {
    return `
      <g transform="translate(${dx}, ${dy})">
        <path d="M 34 24 L 66 24 L 63 30 Q 50 34 37 30 Z" fill="#0f172a" stroke="var(--accent, #6366f1)" stroke-width="1.2"/>
        <polygon points="50,13 76,21 50,28 24,21" fill="#0f172a" stroke="var(--warning, #fbbf24)" stroke-width="1.5"/>
        <circle cx="50" cy="20.5" r="2.2" fill="var(--warning, #fbbf24)"/>
        <path d="M 50 20.5 Q 65 23 70 34" fill="none" stroke="var(--warning, #fbbf24)" stroke-width="1.8" stroke-linecap="round"/>
        <circle cx="70" cy="35" r="2.2" fill="var(--warning, #fbbf24)"/>
      </g>
    `;
  }
  if (accessory === 'crown_100') {
    return `
      <g transform="translate(${dx}, ${dy})">
        <path d="M 34 27 L 36 14 L 44 21 L 50 11 L 56 21 L 64 14 L 66 27 Q 50 30 34 27 Z"
              fill="var(--warning, #fbbf24)" stroke="#0f172a" stroke-width="1.8" stroke-linejoin="round"/>
        <circle cx="50" cy="21.5" r="2.2" fill="var(--accent-2, #2dd4bf)"/>
        <circle cx="41" cy="22.5" r="1.6" fill="#ffffff"/>
        <circle cx="59" cy="22.5" r="1.6" fill="#ffffff"/>
      </g>
    `;
  }
  if (accessory === 'cyber_glasses') {
    return `
      <g transform="translate(${dx}, ${dy})">
        <path d="M 28 43 L 47 45 L 45 53 L 30 51 Z" fill="var(--accent-2, #2dd4bf)" fill-opacity="0.75" stroke="#ffffff" stroke-width="1.5"/>
        <path d="M 72 43 L 53 45 L 55 53 L 70 51 Z" fill="var(--accent-2, #2dd4bf)" fill-opacity="0.75" stroke="#ffffff" stroke-width="1.5"/>
        <line x1="47" y1="45" x2="53" y2="45" stroke="#ffffff" stroke-width="2"/>
      </g>
    `;
  }
  if (accessory === 'ua_scarf') {
    return `
      <g transform="translate(${dx}, ${dy})">
        <path d="M 30 66 Q 50 72 70 66 L 68 71 Q 50 77 32 71 Z" fill="#2563eb"/>
        <path d="M 31 71 Q 50 77 69 71 L 67 76 Q 50 82 33 76 Z" fill="#facc15"/>
      </g>
    `;
  }
  if (accessory === 'gold_medal') {
    return `
      <g transform="translate(${dx}, ${dy})">
        <path d="M 41 66 L 50 77 L 59 66" fill="none" stroke="var(--accent, #38bdf8)" stroke-width="2.8" stroke-linecap="round"/>
        <polygon points="50,73 57,80 50,87 43,80" fill="var(--warning, #fbbf24)" stroke="#ffffff" stroke-width="1.5"/>
      </g>
    `;
  }
  return '';
}
