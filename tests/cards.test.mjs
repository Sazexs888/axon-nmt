import test from 'node:test';
import assert from 'node:assert/strict';
import {questionFlashcards} from '../app/cards.js';

test('wrong-answer cards cover choice, short-answer and matching questions', () => {
  const questions = [
    {id:'choice',subjectId:'math',topic:'math.linear',purposes:['practice'],prompt:'Pick',type:'single_choice',choices:['wrong','right'],answer:1,explanation:'Reason'},
    {id:'short',subjectId:'math',topic:'math.linear',purposes:['practice'],prompt:'Solve',type:'short_answer',answer:'7',accepted_answers:['7,0'],explanation:'Check'},
    {id:'match',subjectId:'english',topic:'eng.reading',purposes:['practice'],prompt:'Match',type:'matching',left:['1. Cat','2. Dog'],right:['animal','plant'],answer:{0:0,1:0},explanation:'Both are animals'},
    {id:'exam',subjectId:'math',topic:'math.linear',purposes:['practice','exam'],prompt:'Exam',choices:['A','B'],answer:0},
    {id:'lesson',subjectId:'math',topic:'math.linear',purposes:['lesson_check'],prompt:'Lesson check',choices:['A','B'],answer:0},
  ];

  const ordinary = questionFlashcards(questions);
  assert.deepEqual(ordinary.map(card => card.id), ['question:choice','question:short','question:match']);
  assert.match(ordinary[1].back, /^7 \/ 7,0/);
  assert.match(ordinary[2].back, /1\. Cat → animal/);
  assert.match(ordinary[2].back, /2\. Dog → animal/);

  const scheduled = questionFlashcards(questions, {'question:exam':{dueAt:0},'question:lesson':{dueAt:0}});
  assert.deepEqual(scheduled.map(card => card.id), ['question:choice','question:short','question:match','question:exam','question:lesson']);
});

test('invalid short-answer and matching keys do not become flashcards', () => {
  const cards = questionFlashcards([
    {id:'empty',purposes:['practice'],type:'short_answer',prompt:'?',answer:''},
    {id:'bad-match',purposes:['practice'],type:'matching',prompt:'?',left:['A'],right:['B'],answer:{0:4}},
  ]);
  assert.deepEqual(cards, []);
});
