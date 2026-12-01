export function createSubjectHubView({$, escapeHTML, escapeAttr, subjectColors, glyphs, pluralUk}) {
  const actions = [
    {id: 'course', icon: '◎', title: 'Освоїти з нуля', copy: 'Уроки з поясненнями від основ'},
    {id: 'topics', icon: '▦', title: 'Теми й навички', copy: 'Уроки, карта тем і тренування'},
    {id: 'errors', icon: '↻', title: 'Мої помилки', copy: 'Повернутися до складних завдань'},
    {id: 'weak', icon: '⌁', title: 'Слабкі теми', copy: 'Коротка добірка з цього предмета'},
    {id: 'exam', icon: '◷', title: 'Пробний блок НМТ', copy: 'Варіант із таймером'},
    {id: 'cards', icon: '▤', title: 'Картки', copy: 'Повторити правила й поняття'},
    {id: 'summaries', icon: '≡', title: 'Шпаргалки', copy: 'Короткі підсумки уроків'},
    {id: 'progress', icon: '↗', title: 'Мій прогрес', copy: 'Сильні теми й те, що варто повторити'},
  ];

  function render(subject) {
    if (!subject) return;
    const color = subjectColors[subject.color] || '#9a81ff';
    $('#subject-hub-eyebrow').textContent = `${subject.title.toLocaleUpperCase('uk')} · НАВЧАЛЬНИЙ ПРОСТІР`;
    $('#subject-hub-title').textContent = subject.title;
    $('#subject-hub-copy').textContent = 'Обери наступний крок.';
    $('#subject-hub-map-title').textContent = `Теми: ${subject.title}`;
    const yearCounts = new Map();
    for (const question of subject.questions || []) {
      if (!question.format_year || !question.source || !/^(ucocyao|lrczno|zno)-/.test(question.source)) continue;
      const year = Number(question.format_year);
      yearCounts.set(year, (yearCounts.get(year) || 0) + 1);
    }
    const yearTiles = [...yearCounts].sort((a, b) => b[0] - a[0]).map(([year, count]) => ({
      id: `year:${year}`, icon: '▣', title: `Завдання ${year} року`, copy: `${count} ${pluralUk(count, ['офіційне завдання', 'офіційні завдання', 'офіційних завдань'])}`,
    }));
    const tiles = [...actions.slice(0, 4), ...yearTiles, ...actions.slice(4)];
    if (subject.id === 'english') {
      tiles.splice(4, 0, {id: 'vocab', icon: 'Aa', title: 'Словник 5000', copy: 'Усі слова, «Знаю / Не знаю», рівні й квіз'});
    }
    $('#subject-hub-grid').innerHTML = tiles.map(tile => {
      const action = tile.id.startsWith('year:') ? 'year' : tile.id;
      const year = tile.id.startsWith('year:') ? tile.id.slice(5) : '';
      const disabled = false;
      return `<button class="subject-hub-tile ${disabled ? 'is-coming-soon' : ''}" data-hub-action="${escapeAttr(action)}" ${year ? `data-hub-year="${escapeAttr(year)}"` : ''} ${disabled ? 'disabled aria-describedby="subject-hub-course-status"' : ''} style="--subject-accent:${color};--subject-icon:${escapeAttr(glyphs[subject.id] || '')}"><span class="subject-hub-icon" aria-hidden="true">${escapeHTML(tile.icon)}</span><span class="subject-hub-tile-copy"><b>${escapeHTML(tile.title)}</b><small>${escapeHTML(tile.copy)}</small>${disabled ? '<span class="subject-hub-status" id="subject-hub-course-status">Повний курс з нуля ще готується</span>' : ''}</span><span class="subject-hub-arrow" aria-hidden="true">→</span></button>`;
    }).join('');
  }

  return {render};
}
