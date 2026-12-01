import test from 'node:test';
import assert from 'node:assert/strict';
import {isPracticeHotkeyTargetInteractive, practiceHotkey} from '../app/keyboard.js';

test('practice letter shortcuts use the physical key, so they work on the Ukrainian layout', () => {
  assert.equal(practiceHotkey({code: 'KeyH', key: 'р'}), 'hint');
  assert.equal(practiceHotkey({code: 'KeyB', key: 'и'}), 'bookmark');
  assert.equal(practiceHotkey({code: 'KeyH', key: 'h'}), 'hint');
  assert.equal(practiceHotkey({code: 'Digit3', key: '3'}), 3);
  assert.equal(practiceHotkey({code: 'Numpad2', key: '2'}), 2);
  assert.equal(practiceHotkey({code: 'Digit6', key: '6'}), null);
  // Browser shortcuts (Ctrl+B, Cmd+H) must not toggle bookmarks or hints.
  assert.equal(practiceHotkey({code: 'KeyB', key: 'b', ctrlKey: true}), null);
  assert.equal(practiceHotkey({code: 'KeyH', key: 'h', metaKey: true}), null);
  assert.equal(practiceHotkey({code: 'KeyQ', key: 'й'}), null);
});

test('practice shortcuts do not capture Enter or answer keys from controls', () => {
  for (const selector of ['button', 'input', 'select', 'textarea', 'summary', '[role="tab"]', 'a']) {
    assert.equal(isPracticeHotkeyTargetInteractive({closest: value => value === 'button,a,select,input,textarea,summary,[role="tab"],[contenteditable="true"]' ? selector : null}), true, selector);
  }
  assert.equal(isPracticeHotkeyTargetInteractive({closest: () => null}), false);
});
