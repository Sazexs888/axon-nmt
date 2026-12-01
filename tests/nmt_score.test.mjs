import test from 'node:test';
import assert from 'node:assert/strict';
import {estimateNmt200} from '../app/nmt_score.js';

test('estimateNmt200 matches official NMT 2026 thresholds and conversion points', () => {
  assert.equal(estimateNmt200('math', 4, 32).passed, false);
  assert.equal(estimateNmt200('math', 5, 32).score200, 100);
  assert.equal(estimateNmt200('math', 20, 32).score200, 152);
  assert.equal(estimateNmt200('math', 32, 32).score200, 200);

  assert.equal(estimateNmt200('ukrainian', 7, 45).passed, false);
  assert.equal(estimateNmt200('ukrainian', 8, 45).score200, 100);
  assert.equal(estimateNmt200('ukrainian', 45, 45).score200, 200);

  assert.equal(estimateNmt200('history', 8, 54).passed, false);
  assert.equal(estimateNmt200('history', 9, 54).score200, 100);
  assert.equal(estimateNmt200('history', 40, 54).score200, 169);
  assert.equal(estimateNmt200('history', 54, 54).score200, 200);

  assert.equal(estimateNmt200('english', 4, 32).passed, false);
  assert.equal(estimateNmt200('english', 5, 32).score200, 100);
  assert.equal(estimateNmt200('english', 24, 32).score200, 159);
  assert.equal(estimateNmt200('english', 27, 32).score200, 169);
  assert.equal(estimateNmt200('english', 32, 32).score200, 200);
});
