import test from 'node:test';
import assert from 'node:assert/strict';
import {TEXTURES} from '../app/visual_textures.js';

test('procedural texture catalogue is complete and bounded', () => {
  const expected = ['paper-smooth','paper-kraft','paper-watercolor','notebook-grid','notebook-lines','asphalt','linen','film-grain','chalkboard','marble','blueprint','parchment','none'];
  assert.deepEqual(Object.keys(TEXTURES), expected);
  for (const id of expected) {
    assert.equal(TEXTURES[id].css('#64748b', 0), 'none');
    const css = TEXTURES[id].css('#64748b', .4);
    assert.ok(css === 'none' || css.length < 4096, `${id} URI is too large`);
  }
});
