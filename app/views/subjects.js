import {masteryPercent} from '../dom.js';
export function createSubjectsView({$, getContent, getSelectedSubject, getSession,
  subjectColors, glyphs, getMastery, allTopics, getSubject, confidenceLabel,
  pluralUk, percent, escapeHTML, escapeAttr, hasPurpose, getChosenSubjects = () => null,
  isSubjectLoaded = () => true}) {
  function subjectAverage(subject) {
    const seen = subject.topics.map(getMastery).filter(mastery => mastery.n >= 3);
    const total = subject.topics.length;
    if (!seen.length) return {value: null, checked: 0, total};
    return {value: percent(seen.reduce((sum, mastery) => sum + mastery.p, 0) / seen.length), checked: seen.length, total};
  }
  function subjectAverageText({value, checked, total}) {
    return value === null
      ? 'Прогрес з’явиться після 3 відповідей у темі'
      : `${value}% у ${checked} з ${total} тем · попередньо`;
  }
  function subjectCard(subject) {
    const average = subjectAverage(subject);
    const summary = subjectAverageText(average);
    const accent = subjectColors[subject.color] || '#9a81ff';
    return `<button class="subject-card" data-subject="${escapeAttr(subject.id)}" style="--subject-accent:${accent};--glow:${accent}30;--icon-bg:${accent}22;--icon-color:${accent}"><span class="subject-head"><span class="subject-icon" aria-hidden="true">${escapeHTML(subject.icon)}</span><span class="subject-arrow" aria-hidden="true">↗</span></span><h3>${escapeHTML(subject.title)}</h3><p>${subject.topics.length} ${pluralUk(subject.topics.length, ['навчальна тема', 'навчальні теми', 'навчальних тем'])}</p><span class="subject-progress"><span class="progress-mini" title="${escapeAttr(summary)}"><i style="width:${average.value ?? 0}%"></i></span><small>${escapeHTML(summary)}</small></span></button>`;
  }
  function renderSubjectCards() {
    const content = getContent();
    const subjects = content.subjects;
    // Home and the sidebar follow the learner's chosen subjects; «Предмети» lists all of them.
    const chosen = new Set(getChosenSubjects() || subjects.map(subject => subject.id));
    const mine = subjects.filter(subject => chosen.has(subject.id));
    const shown = mine.length ? mine : subjects;
    $('#home-subjects').innerHTML = shown.map(subjectCard).join('');
    $('#all-subjects').innerHTML = subjects.map(subjectCard).join('');
    const count = $('#hero-subject-count');
    if (count) count.textContent = `${shown.length} ${pluralUk(shown.length, ['предмет', 'предмети', 'предметів'])} у твоєму плані`;
    $('#subject-shortcuts').innerHTML = shown.map(subject => `<button class="subject-shortcut" data-subject="${escapeAttr(subject.id)}"><span class="subject-glyph ${escapeAttr(glyphs[subject.id] || '')}" aria-hidden="true">${escapeHTML(subject.icon)}</span>${escapeHTML(subject.title)}</button>`).join('');
    $('#practice-subjects').innerHTML = subjects.map(subject => `<button class="practice-subject-item ${subject.id === getSelectedSubject() && getSession().mode === 'learn' ? 'active' : ''}" data-practice-subject="${escapeAttr(subject.id)}"><span class="subject-glyph ${escapeAttr(glyphs[subject.id] || '')}" aria-hidden="true">${escapeHTML(subject.icon)}</span>${escapeHTML(subject.title)}</button>`).join('');
    $('#subject-select').innerHTML = subjects.map(subject => `<option value="${escapeAttr(subject.id)}">${escapeHTML(subject.title)}</option>`).join('');
    $('#subject-select').value = getSelectedSubject();
    if ($('#progress-subject')) {
      const previous = $('#progress-subject').value || 'all';
      $('#progress-subject').innerHTML = `<option value="all">Усі предмети</option>${subjects.map(subject => `<option value="${escapeAttr(subject.id)}">${escapeHTML(subject.title)}</option>`).join('')}`;
      $('#progress-subject').value = subjects.some(subject => subject.id === previous) || previous === 'all' ? previous : 'all';
    }
  }
  function masteryLabel(mastery) {
    const evidence = confidenceLabel(mastery.n).text;
    if (!mastery.n || mastery.n < 3) return evidence;
    if (mastery.p > 0.72) return `схоже, виходить · ${evidence}`;
    if (mastery.p > 0.45) return `у процесі · ${evidence}`;
    return `варто повторити · ${evidence}`;
  }
  function renderTopics() {
    const subject = getSubject(getSelectedSubject());
    if (!subject) return;
    $('#topic-map-title').textContent = `Теми: ${subject.title}`;
    $('#subject-select').value = getSelectedSubject();
    const titles = Object.fromEntries(allTopics().map(topic => [topic.id, topic.title]));
    $('#topic-list').innerHTML = subject.topics.map((topic, index) => {
      const mastery = getMastery(topic);
      const requirements = (topic.requires || []).map(id => titles[id]).filter(Boolean);
      const extras = subject.questions.filter(question => question.topic === topic.id && hasPurpose(question, 'extra_practice')).length;
      // The map only offered «Вчити з нуля»: a learner who knows the basics had no way to just practise one topic.
      const practiceCount = subject.questions.filter(question => question.topic === topic.id && hasPurpose(question, 'practice')).length;
      const canPractice = practiceCount > 0 || !isSubjectLoaded(subject.id);
      const masteryScore = mastery.n >= 3 ? `${masteryPercent(mastery.p)}%` : mastery.n ? `${mastery.n} ${pluralUk(mastery.n, ['відповідь', 'відповіді', 'відповідей'])} — ще замало даних` : '—';
      return `<div class="topic-row"><span class="topic-number">${String(index + 1).padStart(2, '0')}</span><span><b>${escapeHTML(topic.title)}</b><small>${topic.level ? `${escapeHTML(topic.level)} · ` : ''}${masteryLabel(mastery)}</small>${topic.lesson || canPractice ? '<br>' : ''}${topic.lesson ? `<button class="lesson-link" data-route-topic="${escapeHTML(topic.id)}">Вчити з нуля →</button>` : ''}${canPractice ? `<button class="lesson-link" data-practice-topic="${escapeAttr(topic.id)}" aria-label="Тренувати тему ${escapeAttr(topic.title)}">Тренувати →</button>` : ''}${extras ? `<br><button class="lesson-link" data-extra-practice-topic="${escapeHTML(topic.id)}">Ще приклади (${extras}) →</button>` : ''}</span><span class="topic-bar"><i style="width:${mastery.n >= 3 ? masteryPercent(mastery.p) : 0}%"></i></span><span class="topic-percent">${masteryScore}</span>${requirements.length ? `<span class="topic-req">Спирається на: ${escapeHTML(requirements.join(', '))}</span>` : ''}</div>`;
    }).join('');
  }
  return {renderSubjectCards, renderTopics};
}
