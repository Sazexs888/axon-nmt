import test from 'node:test';
import assert from 'node:assert/strict';
import {initializeAttemptHistory} from '../app/attempt_store.js';

test('a stalled IndexedDB open falls back after the configured timeout', async () => {
  let closedLate = false;
  const result = await initializeAttemptHistory({
    localAttempts: [{id:'a1', timestamp:1}], participantId: 'learner', openTimeoutMs: 10,
    openStore: () => new Promise(resolve => setTimeout(() => resolve({close(){closedLate=true;}}), 25)),
  });
  assert.equal(result.mode, 'limited');
  assert.match(result.warning, /не відповіла/);
  assert.equal(result.attempts.length, 1);
  await new Promise(resolve => setTimeout(resolve, 30));
  assert.equal(closedLate, true);
});
