import test from 'node:test';
import assert from 'node:assert/strict';
import {parseExamDraft, serializeExamDraft} from '../app/session_draft.js';

test('demo exam draft resumes only for the same participant, content and ordered pool', () => {
  const pool=['a','b','c'];
  const value=JSON.parse(serializeExamDraft({participantId:'p1',contentVersion:'c1',questionIds:pool,poolIndex:1,picks:{a:{response:2}},started:100}));
  assert.equal(parseExamDraft(value,pool,'p1','c1').picks.a.response,2);
  assert.equal(parseExamDraft(value,pool,'p2','c1'),null);
  assert.equal(parseExamDraft(value,pool,'p1','c2'),null);
  assert.equal(parseExamDraft(value,['b','a','c'],'p1','c1'),null);
});
