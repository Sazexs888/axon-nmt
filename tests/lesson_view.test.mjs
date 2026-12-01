import test from 'node:test';
import assert from 'node:assert/strict';
import {createLessonView, LESSON_STEPS} from '../app/views/lesson.js';
import {escapeHTML, escapeAttr} from '../app/dom.js';

function setup({step = 0, purpose = 'lesson_check'} = {}) {
  const nodes = new Map();
  const getNode = id => {
    if (!nodes.has(id)) nodes.set(id, {id, innerHTML: '', textContent: '', disabled: false, hidden: false, insertAdjacentHTML(_position, html) { this.innerHTML += html; }});
    return nodes.get(id);
  };
  const topic = {
    id: 'math.test', title: 'Тестова тема', subjectTitle: 'Математика', requires: [],
    lesson: {status: 'draft', explain_from_zero: ['Пояснення <тут>'], full_explanation: ['Повне правило'],
      worked_example: {prompt: 'x + 1', steps: ['Відніми 1'], answer: 'x = 2'}, common_errors: [{mistake: 'Помилка', why: 'Причина'}],
      check_question: 'q1', source: 'src', references: [], summary: ['Коротко']},
  };
  const question = {id: 'q1', subjectId: 'math', purposes: purpose ? [purpose] : []};
  let quizRendered = false;
  const view = createLessonView({
    $: selector => getNode(selector.slice(1)),
    getLessonView: () => ({topicId: topic.id, step, visited: new Set([step])}),
    getContent: () => ({sources: [{id: 'src', title: 'Джерело'}]}),
    getState: () => ({zeroRoute: null}),
    topicById: id => id === topic.id ? topic : null,
    questionById: id => id === question.id ? question : null,
    hasPurpose: (row, name) => row.purposes?.includes(name),
    escapeHTML, escapeAttr,
    renderQuiz: () => { quizRendered = true; },
    recordAnswer: () => ({id: 'attempt'}), afterWrongAnswer: () => '',
    saveState: () => true, refreshAfterAnswer: () => {},
  });
  return {view, nodes, getNode, get quizRendered() { return quizRendered; }, question, topic};
}

test('lesson view renders escaped beginner text and all five navigation steps', () => {
  const {view, getNode} = setup();
  view.renderLesson();
  assert.equal(LESSON_STEPS.length, 5);
  assert.match(getNode('lesson-body').innerHTML, /Пояснення &lt;тут&gt;/);
  assert.match(getNode('lesson-steps').innerHTML, /aria-selected="true"/);
  assert.match(getNode('lesson-body').innerHTML, /Джерело тексту: Джерело/);
  assert.equal(getNode('lesson-prev').disabled, true);
  assert.equal(getNode('lesson-next').hidden, false);
});

test('lesson view refuses to render a check question without lesson_check purpose', () => {
  const {view, getNode, quizRendered} = setup({step: 4, purpose: 'practice'});
  view.renderLesson();
  assert.match(getNode('lesson-body').innerHTML, /поки недоступне/);
  assert.equal(quizRendered, false);
});
