// Renderer for the multi-format answer controls used in practice and exams.
export function createQuestionResponseRenderer(deps) {
  const {$, getContent, getSelectedAnswer, setSelectedAnswer, escapeHTML,
    formatNumericOption, openQuestionImage} = deps;
function renderQuestionResponse(item) {
  let selectedAnswer = getSelectedAnswer();
  const setAnswer = value => { selectedAnswer = value; setSelectedAnswer(value); };
  // Imported inline drawings are parsed as SVG XML and restricted to passive geometry/text nodes.
  function safeInlineSvg(markup) {
    if (typeof markup !== 'string' || !markup.includes('<svg')) return '';
    const parsed = new DOMParser().parseFromString(markup, 'image/svg+xml');
    const svg = parsed.documentElement;
    if (svg.localName !== 'svg' || parsed.querySelector('parsererror')) return '';
    const tags = new Set(['svg','g','path','rect','line','polyline','circle','ellipse','text','title','desc','polygon']);
    const attrs = new Set(['xmlns','viewBox','preserveAspectRatio','width','height','x','y','cx','cy','r','rx','ry','x1','x2','y1','y2','d','points','fill','stroke','stroke-width','stroke-dasharray','stroke-linecap','stroke-linejoin','transform','text-anchor','font-size','font-family','aria-label','role']);
    for (const node of [svg, ...svg.querySelectorAll('*')]) {
      if (!tags.has(node.localName)) { node.remove(); continue; }
      for (const attribute of [...node.attributes]) if (!attrs.has(attribute.name) || /^on/i.test(attribute.name) || /url\s*\(/i.test(attribute.value)) node.removeAttribute(attribute.name);
    }
    return new XMLSerializer().serializeToString(svg);
  }
  const area = $('#answer-list');
  const type = item.type === 'multi3' ? 'multiple_choice' : (item.type || 'single_choice');
  // Some banks keep the reading text inline (`stimulus` string) instead of a shared stimulus id.
  const inlineText = typeof item.stimulus === 'string' && item.stimulus.trim() ? item.stimulus.trim() : '';
  const stimulus = (getContent().stimuli || []).find(x => x.id === item.stimulus_id) || (inlineText ? {title: 'Текст до завдання', body: inlineText} : null);
  const stimulusBox = $('#question-stimulus');
  if (stimulus || item.illustration_svg) {
    stimulusBox.hidden = false;
    const illustrationMarkup = item.illustration_svg || stimulus?.illustration_svg;
    const svg = safeInlineSvg(illustrationMarkup);
    const alt = item.illustration_alt || stimulus?.illustration_alt || 'Схематичний рисунок';
    stimulusBox.innerHTML = (stimulus ? '<summary>' + escapeHTML(stimulus.title || 'Матеріал до завдання') + '</summary><div>' + escapeHTML(stimulus.body) + '</div>' : '<summary>Рисунок до завдання</summary>') +
      (svg ? '<figure class="question-figure"><div class="question-figure-canvas" data-zoom-question role="button" tabindex="0" title="Натисни, щоб збільшити рисунок">' + svg + '</div><figcaption>' + escapeHTML(alt) + ' <button type="button" class="diagram-zoom-button" data-zoom-question>🔍 Збільшити</button></figcaption></figure>' : '');
    stimulusBox.querySelectorAll('[data-zoom-question]').forEach(el => {
      el.addEventListener('click', event => openQuestionImage(svg, alt, event.currentTarget));
      if (el.getAttribute('role') === 'button') el.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openQuestionImage(svg, alt, el); } });
    });
    stimulusBox.open = Boolean(illustrationMarkup) || Boolean(inlineText);
  } else { stimulusBox.hidden = true; stimulusBox.innerHTML = ''; }
  if (type === 'short_answer') {
    area.innerHTML = `<label class="response-field">Коротка числова відповідь<input id="short-answer-input" inputmode="decimal" autocomplete="off" aria-describedby="short-answer-help"><small id="short-answer-help">Десятковий дріб запиши через кому. Крапку система також розпізнає.</small><small id="short-answer-format-reminder" class="muted" hidden>Для звичного запису НМТ заміни крапку на кому.</small><small id="short-answer-format-error" class="form-hint-error" role="alert" hidden>У бланку НМТ можна писати лише цифри, кому й знак «мінус».</small></label>`;
    const input = $('#short-answer-input');
    input.value = selectedAnswer == null ? '' : String(selectedAnswer);
    $('#submit-answer').disabled = !String(selectedAnswer ?? '').trim();
    const reminder = $('#short-answer-format-reminder');
    reminder.hidden = !/\d\.\d/.test(input.value);
    const formatError = $('#short-answer-format-error');
    // Same alphabet as the NMT answer sheet: digits, one decimal separator, a leading minus.
    const wellFormed = value => /^\s*[-−–]?\s*\d+(?:[.,]\d+)?\s*$/.test(value);
    const sync = () => {
      const value = String(selectedAnswer ?? '');
      const typing = /^\s*[-−–]?\s*\d*(?:[.,]\d*)?\s*$/.test(value);
      formatError.hidden = typing;
      input.setAttribute('aria-invalid', String(!typing));
      $('#submit-answer').disabled = !wellFormed(value);
      reminder.hidden = !/\d\.\d/.test(value);
    };
    $('#submit-answer').disabled = !wellFormed(input.value);
    input.addEventListener('input', () => { setAnswer(input.value); sync(); });
    return;
  }
  if (type === 'matching') {
    const left = item.left || [], right = item.right || [];
    setAnswer(selectedAnswer && typeof selectedAnswer === 'object' ? {...selectedAnswer} : Object.fromEntries(left.map((_, i) => [String(i), ''])));
    const paint = () => {
      const used = new Set(Object.values(selectedAnswer).filter(value => value !== ''));
      // Long options (headings, endings) are listed once, like the NMT answer sheet;
      // each row then offers compact letter buttons instead of repeating every text.
      const compact = right.some(option => String(option).length > 30);
      const mark = j => (item.subjectId === 'english' ? 'ABCDEFGH' : 'АБВГДЕЄЖ')[j] || String(j + 1);
      const legend = compact ? `<ol class="matching-legend" aria-label="Варіанти відповіді">${right.map((option, j) => `<li><span class="answer-letter" aria-hidden="true">${mark(j)}</span><span>${escapeHTML(formatNumericOption(option))}</span></li>`).join('')}</ol>` : '';
      area.innerHTML = `${legend}<div class="matching-list${compact ? ' matching-compact' : ''}">${left.map((label, i) => `<fieldset class="matching-row"><legend>${String(i + 1)}. ${escapeHTML(label)}</legend><div class="matching-options" role="radiogroup" aria-label="Варіант до: ${escapeHTML(label)}">${right.map((option, j) => {
        const value = String(j), checked = String(selectedAnswer[String(i)] ?? '') === value;
        const disabled = !checked && used.has(value);
        return `<button type="button" class="matching-option${checked ? ' selected' : ''}" data-match-left="${i}" data-match-value="${j}" role="radio" aria-checked="${checked}" ${compact ? `aria-label="${mark(j)}: ${escapeHTML(String(option))}" title="${escapeHTML(String(option))}"` : ''} ${disabled ? 'disabled' : ''}><span class="answer-letter" aria-hidden="true">${mark(j)}</span>${compact ? '' : `<span>${escapeHTML(formatNumericOption(option))}</span>`}</button>`;
      }).join('')}</div></fieldset>`).join('')}</div>`;
      area.querySelectorAll('[data-match-left]').forEach(button => button.addEventListener('click', () => {
      const {matchLeft, matchValue} = button.dataset;
      selectedAnswer[matchLeft] = matchValue; setSelectedAnswer(selectedAnswer);
      paint();
      // paint() rebuilt the buttons: keep keyboard focus on the chosen option.
      area.querySelector(`[data-match-left="${matchLeft}"][data-match-value="${matchValue}"]`)?.focus();
      const values = Object.values(selectedAnswer).filter(value => value !== '');
      $('#submit-answer').disabled = values.length !== left.length || new Set(values).size !== values.length;
    }));
    };
    paint();
    // Arrow keys move inside a row (radiogroup), Up/Down between rows.
    area.onkeydown = event => {
      const current = event.target.closest?.('[data-match-left]');
      if (!current || !['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key)) return;
      const row = Number(current.dataset.matchLeft), col = Number(current.dataset.matchValue);
      const nextRow = event.key === 'ArrowUp' ? row - 1 : event.key === 'ArrowDown' ? row + 1 : row;
      const nextCol = event.key === 'ArrowLeft' ? col - 1 : event.key === 'ArrowRight' ? col + 1 : col;
      const target = area.querySelector(`[data-match-left="${nextRow}"][data-match-value="${nextCol}"]`);
      if (target) { event.preventDefault(); target.focus(); }
    };
    const matchValues = Object.values(selectedAnswer).filter(value => value !== '');
    $('#submit-answer').disabled = matchValues.length !== left.length || new Set(matchValues).size !== matchValues.length;
    return;
  }
  if (type === 'ordering') {
    // The initial order is not an answer: it only becomes one after the learner moves an item.
    const restored = Array.isArray(selectedAnswer) && selectedAnswer.length === (item.items || []).length;
    let initial = restored ? [...selectedAnswer] : (item.items || []).map((_, i) => i);
    // 14 history items list their events already in the right order: show them shifted, never as the key.
    const key = Array.isArray(item.answer) ? item.answer.map(Number) : null;
    if (!restored && key && key.length === initial.length && key.every((v, i) => v === initial[i]) && initial.length > 1) initial = [...initial.slice(1), initial[0]];
    if (!restored || selectedAnswer.untouched) initial.untouched = true;
    setAnswer(initial);
    const paint = () => {
      area.innerHTML = `<ol class="ordering-list">${selectedAnswer.map((itemIndex, position) => `<li><span>${escapeHTML(item.items[itemIndex])}</span><button type="button" data-order="${position}" data-direction="-1" aria-label="Перемістити ${escapeHTML(item.items[itemIndex])} вище" ${position === 0 ? 'disabled' : ''}>↑</button><button type="button" data-order="${position}" data-direction="1" aria-label="Перемістити ${escapeHTML(item.items[itemIndex])} нижче" ${position === selectedAnswer.length - 1 ? 'disabled' : ''}>↓</button></li>`).join('')}</ol>`;
      area.querySelectorAll('[data-order]').forEach(button => button.addEventListener('click', () => {
        const from = Number(button.dataset.order), to = from + Number(button.dataset.direction);
        const moved = [...selectedAnswer]; [moved[from], moved[to]] = [moved[to], moved[from]]; setAnswer(moved);
        paint();
        $('#submit-answer').disabled = false;
        const keep = area.querySelector(`[data-order="${to}"][data-direction="${button.dataset.direction}"]`);
        (keep && !keep.disabled ? keep : area.querySelector(`[data-order="${to}"]:not([disabled])`))?.focus();
      }));
    };
    paint();
    $('#submit-answer').disabled = false;
    return;
  }
  if (type === 'multiple_choice') {
    setAnswer(Array.isArray(selectedAnswer) ? [...selectedAnswer] : []);
    const limit = Number(item.select) || (item.answer || []).length;
    area.innerHTML = `<p class="muted" id="multi-choice-count" aria-live="polite">Обрано ${selectedAnswer.length} з ${limit}</p>${(item.choices || []).map((choice, index) => `<label class="multi-choice-option"><input type="checkbox" data-answer="${index}" ${selectedAnswer.includes(index) ? 'checked' : ''}><span>${escapeHTML(formatNumericOption(choice))}</span></label>`).join('')}`;
    $('#submit-answer').disabled = selectedAnswer.length !== limit;
    area.querySelectorAll('[data-answer]').forEach(input => input.addEventListener('change', () => {
      setAnswer([...area.querySelectorAll('[data-answer]:checked')].map(x => Number(x.dataset.answer)));
      $('#multi-choice-count').textContent = `Обрано ${selectedAnswer.length} з ${limit}`;
      $('#submit-answer').disabled = selectedAnswer.length !== limit;
    }));
    return;
  }
  // Letters as on the NMT answer sheet: А–Д (Cyrillic) everywhere except English (A–H).
  const optionMark = index => (item.subjectId === 'english' ? 'ABCDEFGH' : 'АБВГДЕЄЖ')[index] || String(index + 1);
  if (selectedAnswer != null) setAnswer(Number(selectedAnswer));
  area.innerHTML = (item.choices || []).map((choice, index) => {
    const svg = safeInlineSvg(item.choice_svg?.[index]);
    const optionLabel = `Рисунок варіанта ${optionMark(index)}`;
    return '<div class="answer-option-row"><button type="button" class="answer-option' + (svg ? ' answer-option-with-diagram' : '') + '" data-answer="' + index + '" aria-pressed="false"><span class="answer-letter" aria-hidden="true">' + optionMark(index) + '</span><span class="answer-option-copy">' + escapeHTML(formatNumericOption(choice)) + (svg ? '<span class="choice-diagram">' + svg + '</span>' : '') + '</span></button>' + (svg ? '<button type="button" class="diagram-zoom-button choice-zoom-button" data-zoom-answer="' + index + '" aria-label="Збільшити рисунок варіанта ' + optionMark(index) + '">Збільшити</button>' : '') + '</div>';
  }).join('');
  area.querySelectorAll('[data-zoom-answer]').forEach(button => button.addEventListener('click', event => {
    const index = Number(event.currentTarget.dataset.zoomAnswer);
    openQuestionImage(safeInlineSvg(item.choice_svg?.[index]), `Рисунок варіанта ${optionMark(index)}`, event.currentTarget);
  }));
  area.querySelectorAll('[data-answer]').forEach(button => button.addEventListener('click', () => {
    if ($('#submit-answer').hidden) return;
    setAnswer(Number(button.dataset.answer));
    area.querySelectorAll('.answer-option').forEach(option => { const on = option === button; option.classList.toggle('selected', on); option.setAttribute('aria-pressed', String(on)); });
    $('#submit-answer').disabled = false;
  }));
  if (Number.isInteger(selectedAnswer)) area.querySelectorAll('.answer-option').forEach((option, index) => {
    const on = index === selectedAnswer;
    option.classList.toggle('selected', on);
    option.setAttribute('aria-pressed', String(on));
  });
}
  return {renderQuestionResponse};
}
