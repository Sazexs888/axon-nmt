// Crisp, vector-sharp official УЦОЯО NMT Mathematics Reference Sheet (all sections).
// Mirrors the exact layout and order of the official exam booklet, rendered with KaTeX + SVG.

function squaresTableHtml() {
  const rows = [1, 2, 3, 4].map(t => {
    const cells = Array.from({length: 10}, (_, u) => {
      const n = t * 10 + u;
      return `<td>${n * n}</td>`;
    }).join('');
    return `<tr><th>${t}</th>${cells}</tr>`;
  }).join('');
  return `
    <div class="nmt-sheet-block">
      <div class="nmt-sheet-subhead">Таблиця квадратів від 10 до 49</div>
      <table class="nmt-squares-table">
        <thead>
          <tr><th rowspan="2">Десятки</th><th colspan="10">Одиниці</th></tr>
          <tr>${Array.from({length: 10}, (_, i) => `<th>${i}</th>`).join('')}</tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}

const UNIT_CIRCLE_SVG = `<svg viewBox="0 0 180 170" class="nmt-sheet-svg" role="img" aria-label="Тригонометричне коло">
  <line x1="14" y1="88" x2="168" y2="88" stroke="#0f172a" stroke-width="1.4"/>
  <line x1="90" y1="12" x2="90" y2="162" stroke="#0f172a" stroke-width="1.4"/>
  <polygon points="168,88 161,85 161,91" fill="#0f172a"/>
  <polygon points="90,12 87,19 93,19" fill="#0f172a"/>
  <circle cx="90" cy="88" r="52" fill="none" stroke="#0f172a" stroke-width="1.6"/>
  <line x1="90" y1="88" x2="64" y2="43" stroke="#0f172a" stroke-width="1.5"/>
  <line x1="64" y1="43" x2="64" y2="88" stroke="#0f172a" stroke-width="1.1" stroke-dasharray="3 3"/>
  <line x1="64" y1="43" x2="90" y2="43" stroke="#0f172a" stroke-width="1.1" stroke-dasharray="3 3"/>
  <path d="M 104 88 A 14 14 0 0 0 83 76" fill="none" stroke="#0f172a" stroke-width="1.2"/>
  <circle cx="64" cy="43" r="2.6" fill="#0f172a"/>
  <text x="163" y="100" font-size="11" font-style="italic">x</text>
  <text x="95" y="20" font-size="11" font-style="italic">y</text>
  <text x="93" y="99" font-size="10">0</text>
  <text x="145" y="99" font-size="10">1</text>
  <text x="24" y="99" font-size="10">−1</text>
  <text x="94" y="33" font-size="10">1</text>
  <text x="94" y="150" font-size="10">−1</text>
  <text x="96" y="75" font-size="10" font-style="italic">α</text>
  <text x="56" y="100" font-size="10" font-style="italic">xₐ</text>
  <text x="94" y="47" font-size="10" font-style="italic">yₐ</text>
  <text x="26" y="34" font-size="10" font-style="italic">M(xₐ, yₐ)</text>
</svg>`;

const GEOMETRY_SVGS = {
  triangle: `<svg viewBox="0 0 136 86" class="nmt-sheet-svg" role="img" aria-label="Довільний трикутник">
    <polygon points="16,72 118,72 48,14" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="48" y1="14" x2="48" y2="72" stroke="#0f172a" stroke-width="1.1" stroke-dasharray="3 2"/>
    <path d="M 30 72 A 14 14 0 0 0 24 62" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <path d="M 103 72 A 15 15 0 0 1 107 62" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <path d="M 41 25 A 12 12 0 0 0 56 22" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <text x="64" y="83" font-size="10" font-style="italic">a</text>
    <text x="52" y="50" font-size="10" font-style="italic">hₐ</text>
    <text x="21" y="42" font-size="10" font-style="italic">b</text>
    <text x="89" y="40" font-size="10" font-style="italic">c</text>
    <text x="31" y="67" font-size="9" font-style="italic">β</text>
    <text x="95" y="67" font-size="9" font-style="italic">γ</text>
    <text x="45" y="33" font-size="9" font-style="italic">α</text>
  </svg>`,
  rightTriangle: `<svg viewBox="0 0 120 76" class="nmt-sheet-svg" role="img" aria-label="Прямокутний трикутник">
    <polygon points="18,64 106,64 18,14" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <polyline points="18,54 28,54 28,64" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <path d="M 92 64 A 14 14 0 0 0 94 57" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <text x="9" y="42" font-size="10" font-style="italic">a</text>
    <text x="58" y="74" font-size="10" font-style="italic">b</text>
    <text x="64" y="34" font-size="10" font-style="italic">c</text>
    <text x="80" y="61" font-size="9" font-style="italic">α</text>
  </svg>`,
  parallelogram: `<svg viewBox="0 0 120 72" class="nmt-sheet-svg" role="img" aria-label="Паралелограм">
    <polygon points="14,60 90,60 108,14 32,14" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="32" y1="14" x2="32" y2="60" stroke="#0f172a" stroke-width="1.1" stroke-dasharray="3 2"/>
    <path d="M 27 60 A 13 13 0 0 0 19 48" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <text x="52" y="70" font-size="10" font-style="italic">a</text>
    <text x="13" y="36" font-size="10" font-style="italic">b</text>
    <text x="36" y="40" font-size="10" font-style="italic">hₐ</text>
    <text x="26" y="56" font-size="9" font-style="italic">γ</text>
  </svg>`,
  rectangle: `<svg viewBox="0 0 110 68" class="nmt-sheet-svg" role="img" aria-label="Прямокутник">
    <rect x="16" y="12" width="78" height="44" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <text x="52" y="66" font-size="10" font-style="italic">a</text>
    <text x="7" y="37" font-size="10" font-style="italic">b</text>
  </svg>`,
  rhombus: `<svg viewBox="0 0 110 70" class="nmt-sheet-svg" role="img" aria-label="Ромб">
    <polygon points="55,10 98,35 55,60 12,35" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="12" y1="35" x2="98" y2="35" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="55" y1="10" x2="55" y2="60" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <text x="37" y="31" font-size="9" font-style="italic">d₁</text>
    <text x="61" y="49" font-size="9" font-style="italic">d₂</text>
  </svg>`,
  trapezoid: `<svg viewBox="0 0 120 72" class="nmt-sheet-svg" role="img" aria-label="Трапеція">
    <polygon points="14,60 106,60 84,14 34,14" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="34" y1="14" x2="34" y2="60" stroke="#0f172a" stroke-width="1.1" stroke-dasharray="3 2"/>
    <text x="56" y="11" font-size="10" font-style="italic">b</text>
    <text x="58" y="70" font-size="10" font-style="italic">a</text>
    <text x="38" y="42" font-size="10" font-style="italic">h</text>
  </svg>`,
  circle: `<svg viewBox="0 0 90 76" class="nmt-sheet-svg" role="img" aria-label="Коло">
    <circle cx="45" cy="40" r="28" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <circle cx="45" cy="40" r="2" fill="#0f172a"/>
    <line x1="45" y1="40" x2="68" y2="56" stroke="#0f172a" stroke-width="1.2"/>
    <text x="27" y="32" font-size="9" font-style="italic">M(x₀,y₀)</text>
    <text x="53" y="56" font-size="9" font-style="italic">R</text>
  </svg>`,
  disk: `<svg viewBox="0 0 80 76" class="nmt-sheet-svg" role="img" aria-label="Круг">
    <circle cx="40" cy="40" r="28" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.5"/>
    <circle cx="40" cy="40" r="2" fill="#0f172a"/>
    <line x1="40" y1="40" x2="68" y2="40" stroke="#0f172a" stroke-width="1.2"/>
    <text x="51" y="36" font-size="9" font-style="italic">R</text>
  </svg>`,
  prism: `<svg viewBox="0 0 96 84" class="nmt-sheet-svg" role="img" aria-label="Пряма призма">
    <polygon points="16,24 62,24 78,12 32,12" fill="none" stroke="#0f172a" stroke-width="1.4"/>
    <polyline points="16,24 16,72 62,72 62,24" fill="none" stroke="#0f172a" stroke-width="1.4"/>
    <polyline points="62,72 78,60 78,12" fill="none" stroke="#0f172a" stroke-width="1.4"/>
    <line x1="32" y1="12" x2="32" y2="60" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="16" y1="72" x2="32" y2="60" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="32" y1="60" x2="78" y2="60" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <text x="82" y="42" font-size="10" font-style="italic">H</text>
  </svg>`,
  pyramid: `<svg viewBox="0 0 96 86" class="nmt-sheet-svg" role="img" aria-label="Правильна піраміда">
    <polygon points="14,68 62,74 82,58 34,54" fill="none" stroke="#0f172a" stroke-width="1.2" stroke-dasharray="3 2"/>
    <polyline points="14,68 62,74 82,58" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="48" y1="12" x2="14" y2="68" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="48" y1="12" x2="62" y2="74" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="48" y1="12" x2="82" y2="58" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="48" y1="12" x2="48" y2="64" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="48" y1="12" x2="72" y2="66" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <text x="37" y="48" font-size="9" font-style="italic">H</text>
    <text x="69" y="44" font-size="9" font-style="italic">m</text>
  </svg>`,
  cylinder: `<svg viewBox="0 0 90 86" class="nmt-sheet-svg" role="img" aria-label="Циліндр">
    <ellipse cx="45" cy="18" rx="26" ry="8" fill="none" stroke="#0f172a" stroke-width="1.4"/>
    <path d="M 19 68 A 26 8 0 0 0 71 68" fill="none" stroke="#0f172a" stroke-width="1.4"/>
    <path d="M 19 68 A 26 8 0 0 1 71 68" fill="none" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="19" y1="18" x2="19" y2="68" stroke="#0f172a" stroke-width="1.4"/>
    <line x1="71" y1="18" x2="71" y2="68" stroke="#0f172a" stroke-width="1.4"/>
    <line x1="45" y1="18" x2="45" y2="68" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="45" y1="68" x2="71" y2="68" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <text x="34" y="46" font-size="9" font-style="italic">H</text>
    <text x="55" y="61" font-size="9" font-style="italic">R</text>
  </svg>`,
  cone: `<svg viewBox="0 0 96 88" class="nmt-sheet-svg" role="img" aria-label="Конус">
    <path d="M 20 68 A 28 8 0 0 0 76 68" fill="none" stroke="#0f172a" stroke-width="1.4"/>
    <path d="M 20 68 A 28 8 0 0 1 76 68" fill="none" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="20" y1="68" x2="48" y2="12" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="76" y1="68" x2="48" y2="12" stroke="#0f172a" stroke-width="1.5"/>
    <line x1="48" y1="12" x2="48" y2="68" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <line x1="48" y1="68" x2="76" y2="68" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <text x="36" y="46" font-size="9" font-style="italic">H</text>
    <text x="67" y="40" font-size="9" font-style="italic">L</text>
    <text x="59" y="61" font-size="9" font-style="italic">R</text>
  </svg>`,
  sphere: `<svg viewBox="0 0 84 80" class="nmt-sheet-svg" role="img" aria-label="Куля, сфера">
    <circle cx="42" cy="40" r="28" fill="none" stroke="#0f172a" stroke-width="1.5"/>
    <path d="M 14 40 A 28 9 0 0 0 70 40" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <path d="M 14 40 A 28 9 0 0 1 70 40" fill="none" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>
    <circle cx="42" cy="40" r="2" fill="#0f172a"/>
    <line x1="42" y1="40" x2="64" y2="23" stroke="#0f172a" stroke-width="1.2"/>
    <text x="45" y="27" font-size="9" font-style="italic">R</text>
  </svg>`,
  segmentMidpoint: `<svg viewBox="0 0 170 48" class="nmt-sheet-svg" style="max-width:165px" role="img" aria-label="Середина відрізка AB">
    <line x1="16" y1="26" x2="154" y2="26" stroke="#0f172a" stroke-width="1.4"/>
    <circle cx="16" cy="26" r="2.5" fill="#0f172a"/>
    <circle cx="85" cy="26" r="2.5" fill="#0f172a"/>
    <circle cx="154" cy="26" r="2.5" fill="#0f172a"/>
    <line x1="48" y1="22" x2="52" y2="30" stroke="#0f172a" stroke-width="1.1"/>
    <line x1="118" y1="22" x2="122" y2="30" stroke="#0f172a" stroke-width="1.1"/>
    <text x="4" y="42" font-size="8.5" font-style="italic">A(x₁,y₁,z₁)</text>
    <text x="64" y="16" font-size="8.5" font-style="italic">M(x₀,y₀,z₀)</text>
    <text x="122" y="42" font-size="8.5" font-style="italic">B(x₂,y₂,z₂)</text>
  </svg>`,
  vectorsAngle: `<svg viewBox="0 0 140 58" class="nmt-sheet-svg" style="max-width:135px" role="img" aria-label="Кут між векторами">
    <line x1="16" y1="46" x2="118" y2="46" stroke="#0f172a" stroke-width="1.4"/>
    <polygon points="118,46 111,43 111,49" fill="#0f172a"/>
    <line x1="16" y1="46" x2="88" y2="14" stroke="#0f172a" stroke-width="1.4"/>
    <polygon points="88,14 80,15 83,20" fill="#0f172a"/>
    <path d="M 38 46 A 22 22 0 0 0 35 37" fill="none" stroke="#0f172a" stroke-width="1.1"/>
    <text x="41" y="43" font-size="9" font-style="italic">φ</text>
    <line x1="24" y1="6.5" x2="30.5" y2="6.5" stroke="#1b2230" stroke-width="0.85"/><polyline points="28.5,5 30.8,6.5 28.5,8" fill="none" stroke="#1b2230" stroke-width="0.85"/>
    <text x="24" y="15" font-size="9" font-style="italic">a</text><text x="31" y="15" font-size="9">(a₁,a₂,a₃)</text>
    <line x1="62" y1="47.5" x2="68.5" y2="47.5" stroke="#1b2230" stroke-width="0.85"/><polyline points="66.5,46 68.8,47.5 66.5,49" fill="none" stroke="#1b2230" stroke-width="0.85"/>
    <text x="62" y="56" font-size="9" font-style="italic">b</text><text x="69" y="56" font-size="9">(b₁,b₂,b₃)</text>
  </svg>`
};

export function renderOfficialNmtSheet(container) {
  if (!container) return;
  container.innerHTML = `
    <div class="nmt-official-sheet">
      <div class="nmt-sheet-title">ДОВІДКОВІ МАТЕРІАЛИ</div>
      ${squaresTableHtml()}

      <div class="nmt-sheet-bar">АЛГЕБРА І ПОЧАТКИ АНАЛІЗУ</div>
      <div class="nmt-sheet-grid">
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Формули скороченого множення</div>
          <p>$a^2 - b^2 = (a - b)(a + b)$</p>
          <p>$(a + b)^2 = a^2 + 2ab + b^2$</p>
          <p>$(a - b)^2 = a^2 - 2ab + b^2$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Квадратне рівняння</div>
          <p>$ax^2 + bx + c = 0,\\ a \\neq 0$</p>
          <p>$D = b^2 - 4ac$ — дискримінант</p>
          <p>$x_1 = \\frac{-b - \\sqrt{D}}{2a},\\ x_2 = \\frac{-b + \\sqrt{D}}{2a}$, якщо $D > 0$</p>
          <p>$x_1 = x_2 = \\frac{-b}{2a}$, якщо $D = 0$</p>
          <p>$ax^2 + bx + c = a(x - x_1)(x - x_2)$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Модуль числа</div>
          <p>$|a| = \\begin{cases} a, & \\text{якщо } a \\ge 0 \\\\ -a, & \\text{якщо } a < 0 \\end{cases}$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Степені</div>
          <p>$a^1 = a,\\ a^n = \\underbrace{a \\cdot a \\cdot \\ldots \\cdot a}_{n \\text{ разів}}$ для $a \\in \\mathbb{R},\\ n \\in \\mathbb{N},\\ n \\ge 2$</p>
          <p>$a^0 = 1$, де $a \\neq 0;\\ \\sqrt{a^2} = |a|$</p>
          <p>$a^{-n} = \\frac{1}{a^n}$ для $a \\neq 0,\\ n \\in \\mathbb{N}$</p>
          <p>$a^{\\frac{m}{n}} = \\sqrt[n]{a^m},\\ a > 0,\\ m \\in \\mathbb{Z},\\ n \\in \\mathbb{N},\\ n \\ge 2$</p>
          <p>$a^x \\cdot a^y = a^{x+y},\\ \\frac{a^x}{a^y} = a^{x-y},\\ (a^x)^y = a^{xy}$</p>
          <p>$(ab)^x = a^x b^x,\\ \\left(\\frac{a}{b}\\right)^x = \\frac{a^x}{b^x}$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Логарифми</div>
          <p>$a > 0,\\ a \\neq 1,\\ b > 0,\\ c > 0,\\ k \\neq 0$</p>
          <p>$a^{\\log_a b} = b,\\ \\log_a a = 1,\\ \\log_a 1 = 0$</p>
          <p>$\\log_a(b \\cdot c) = \\log_a b + \\log_a c$</p>
          <p>$\\log_a\\frac{b}{c} = \\log_a b - \\log_a c$</p>
          <p>$\\log_a b^n = n\\log_a b,\\ \\log_{a^k} b = \\frac{1}{k}\\log_a b$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Прогресії</div>
          <p>Арифметична: $a_n = a_1 + d(n-1)$, $S_n = \\frac{a_1+a_n}{2}\\cdot n$</p>
          <p>Геометрична: $b_n = b_1 q^{n-1}$, $S_n = \\frac{b_1(q^n-1)}{q-1},\\ (q \\neq 1)$</p>
        </div>
      </div>

      <div class="nmt-sheet-grid" style="margin-top:8px">
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Теорія ймовірностей</div>
          <p>$P(A) = \\frac{k}{n}$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Комбінаторика</div>
          <p>$P_n = 1 \\cdot 2 \\cdot 3 \\cdot \\ldots \\cdot n = n!,\\ C_n^k = \\frac{n!}{k!\\cdot(n-k)!},\\ A_n^k = \\frac{n!}{(n-k)!}$</p>
        </div>
      </div>

      <div class="nmt-sheet-grid" style="margin-top:10px">
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Похідна функції</div>
          <p>$C, \\alpha$ — сталі</p>
          <p>$(C)' = 0,\\ x' = 1,\\ (x^\\alpha)' = \\alpha x^{\\alpha-1}$</p>
          <p>$(\\sqrt{x})' = \\frac{1}{2\\sqrt{x}},\\ (e^x)' = e^x,\\ (\\ln x)' = \\frac{1}{x}$</p>
          <p>$(\\sin x)' = \\cos x,\\ (\\cos x)' = -\\sin x,\\ (\\operatorname{tg} x)' = \\frac{1}{\\cos^2 x}$</p>
          <p>$(u\\pm v)' = u'\\pm v',\\ (uv)' = u'v + uv'$</p>
          <p>$(Cu)' = Cu',\\ \\left(\\frac{u}{v}\\right)' = \\frac{u'v - uv'}{v^2}$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Первісна функції та інтеграл</div>
          <table class="nmt-mini-table">
            <thead><tr><th>$f(x)$</th><th>$F(x)+C$</th></tr></thead>
            <tbody>
              <tr><td>$0$</td><td>$C$</td></tr>
              <tr><td>$1$</td><td>$x+C$</td></tr>
              <tr><td>$x^\\alpha\\ (\\alpha\\neq -1)$</td><td>$\\frac{x^{\\alpha+1}}{\\alpha+1}+C$</td></tr>
              <tr><td>$\\frac{1}{x}$</td><td>$\\ln|x|+C$</td></tr>
              <tr><td>$e^x$</td><td>$e^x+C$</td></tr>
              <tr><td>$\\sin x$</td><td>$-\\cos x+C$</td></tr>
              <tr><td>$\\cos x$</td><td>$\\sin x+C$</td></tr>
              <tr><td>$\\frac{1}{\\cos^2 x}$</td><td>$\\operatorname{tg} x+C$</td></tr>
            </tbody>
          </table>
          <p style="margin-top:4px">$\\int_a^b f(x)\\,dx = F(b) - F(a)$</p>
        </div>
      </div>

      <div class="nmt-sheet-block" style="margin-top:10px">
        <div class="nmt-sheet-subhead">Тригонометрія</div>
        <div class="nmt-trig-row">
          <div>
            <p>$\\sin\\alpha = y_\\alpha,\\ \\cos\\alpha = x_\\alpha,\\ \\operatorname{tg}\\alpha = \\frac{\\sin\\alpha}{\\cos\\alpha}$</p>
            <p>$\\sin^2\\alpha + \\cos^2\\alpha = 1,\\ 1 + \\operatorname{tg}^2\\alpha = \\frac{1}{\\cos^2\\alpha}$</p>
            <p>$\\sin 2\\alpha = 2\\sin\\alpha\\cos\\alpha$</p>
            <p>$\\cos 2\\alpha = \\cos^2\\alpha - \\sin^2\\alpha$</p>
            <p>$\\sin(90^\\circ+\\alpha) = \\cos\\alpha,\\ \\sin(180^\\circ-\\alpha) = \\sin\\alpha$</p>
            <p>$\\cos(90^\\circ+\\alpha) = -\\sin\\alpha,\\ \\cos(180^\\circ-\\alpha) = -\\cos\\alpha$</p>
            <p>$\\operatorname{tg}(90^\\circ+\\alpha) = -\\frac{1}{\\operatorname{tg}\\alpha},\\ \\operatorname{tg}(180^\\circ-\\alpha) = -\\operatorname{tg}\\alpha$</p>
          </div>
          ${UNIT_CIRCLE_SVG}
        </div>
        <div class="nmt-sheet-subhead" style="margin-top:8px">Таблиця значень тригонометричних функцій деяких кутів</div>
        <table class="nmt-mini-table nmt-trig-table">
          <thead>
            <tr><th rowspan="2">$\\alpha$</th><th>рад</th><td>$0$</td><td>$\\frac{\\pi}{6}$</td><td>$\\frac{\\pi}{4}$</td><td>$\\frac{\\pi}{3}$</td><td>$\\frac{\\pi}{2}$</td><td>$\\pi$</td><td>$\\frac{3\\pi}{2}$</td><td>$2\\pi$</td></tr>
            <tr><th>град</th><td>$0^\\circ$</td><td>$30^\\circ$</td><td>$45^\\circ$</td><td>$60^\\circ$</td><td>$90^\\circ$</td><td>$180^\\circ$</td><td>$270^\\circ$</td><td>$360^\\circ$</td></tr>
          </thead>
          <tbody>
            <tr><th colspan="2">$\\sin\\alpha$</th><td>$0$</td><td>$\\frac{1}{2}$</td><td>$\\frac{\\sqrt{2}}{2}$</td><td>$\\frac{\\sqrt{3}}{2}$</td><td>$1$</td><td>$0$</td><td>$-1$</td><td>$0$</td></tr>
            <tr><th colspan="2">$\\cos\\alpha$</th><td>$1$</td><td>$\\frac{\\sqrt{3}}{2}$</td><td>$\\frac{\\sqrt{2}}{2}$</td><td>$\\frac{1}{2}$</td><td>$0$</td><td>$-1$</td><td>$0$</td><td>$1$</td></tr>
            <tr><th colspan="2">$\\operatorname{tg}\\alpha$</th><td>$0$</td><td>$\\frac{1}{\\sqrt{3}}$</td><td>$1$</td><td>$\\sqrt{3}$</td><td>—</td><td>$0$</td><td>—</td><td>$0$</td></tr>
          </tbody>
        </table>
      </div>

      <div class="nmt-sheet-bar">ГЕОМЕТРІЯ</div>
      <div class="nmt-sheet-grid">
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Довільний та прямокутний трикутники</div>
          <div class="nmt-svg-pair">${GEOMETRY_SVGS.triangle}${GEOMETRY_SVGS.rightTriangle}</div>
          <p>$p = \\frac{a+b+c}{2},\\ \\alpha+\\beta+\\gamma = 180^\\circ$</p>
          <p>$S = \\frac{1}{2}a h_a = \\frac{1}{2}bc\\sin\\alpha = \\sqrt{p(p-a)(p-b)(p-c)}$</p>
          <p>$a^2 = b^2 + c^2 - 2bc\\cos\\alpha$, $\\ \\frac{a}{\\sin\\alpha} = \\frac{b}{\\sin\\beta} = \\frac{c}{\\sin\\gamma} = 2R$</p>
          <p>Прямокутний: $a^2 + b^2 = c^2,\\ \\frac{a}{c}=\\sin\\alpha,\\ \\frac{b}{c}=\\cos\\alpha,\\ \\frac{a}{b}=\\operatorname{tg}\\alpha$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Чотирикутники</div>
          <div class="nmt-svg-quad">${GEOMETRY_SVGS.parallelogram}${GEOMETRY_SVGS.rectangle}${GEOMETRY_SVGS.rhombus}${GEOMETRY_SVGS.trapezoid}</div>
          <p>Паралелограм: $S = a h_a = ab\\sin\\gamma$</p>
          <p>Прямокутник: $S = ab$; Ромб: $S = \\frac{1}{2}d_1 d_2$</p>
          <p>Трапеція: $S = \\frac{a+b}{2}\\cdot h$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Коло та круг</div>
          <div class="nmt-svg-pair">${GEOMETRY_SVGS.circle}${GEOMETRY_SVGS.disk}</div>
          <p>Коло: $L = 2\\pi R,\\ (x-x_0)^2+(y-y_0)^2=R^2$</p>
          <p>Круг: $S = \\pi R^2$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Об’ємні фігури та тіла</div>
          <div class="nmt-svg-quad">${GEOMETRY_SVGS.prism}${GEOMETRY_SVGS.pyramid}${GEOMETRY_SVGS.cylinder}${GEOMETRY_SVGS.cone}${GEOMETRY_SVGS.sphere}</div>
          <p>Пряма призма: $V = S_{\\text{осн}}\\cdot H,\\ S_{\\text{б}} = P_{\\text{осн}}\\cdot H$</p>
          <p>Правильна піраміда: $V = \\frac{1}{3}S_{\\text{осн}}\\cdot H,\\ S_{\\text{б}} = \\frac{1}{2}P_{\\text{осн}}\\cdot m$</p>
          <p>Циліндр: $V = \\pi R^2 H,\\ S_{\\text{б}} = 2\\pi R H$</p>
          <p>Конус: $V = \\frac{1}{3}\\pi R^2 H,\\ S_{\\text{б}} = \\pi R L$</p>
          <p>Куля, сфера: $V = \\frac{4}{3}\\pi R^3,\\ S = 4\\pi R^2$</p>
        </div>
        <div class="nmt-sheet-card">
          <div class="nmt-sheet-subhead">Координати та вектори</div>
          <div class="nmt-svg-pair">${GEOMETRY_SVGS.segmentMidpoint}${GEOMETRY_SVGS.vectorsAngle}</div>
          <p>Середина $AB$: $x_0=\\frac{x_1+x_2}{2},\\ y_0=\\frac{y_1+y_2}{2},\\ z_0=\\frac{z_1+z_2}{2}$</p>
          <p>$\\vec{AB}(x_2-x_1;\\ y_2-y_1;\\ z_2-z_1)$</p>
          <p>$|\\vec{AB}| = \\sqrt{(x_2-x_1)^2+(y_2-y_1)^2+(z_2-z_1)^2}$</p>
          <p>$\\vec{a}\\cdot\\vec{b} = a_1 b_1 + a_2 b_2 + a_3 b_3 = |\\vec{a}||\\vec{b}|\\cos\\varphi$</p>
        </div>
      </div>
    </div>`;
}
