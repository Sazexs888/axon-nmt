// Source text of the browser client that used to live in one app/app.js.
// Task 66 (stage 3) split app.js into factory modules (app/app_*.js, app/views/dashboard.js) without
// changing behaviour. Tests that check "the code does X" by reading the source keep their exact
// assertions; they only need to search all files the old app.js became.
import {readFileSync, readdirSync} from 'node:fs';

const APP = new URL('../app/', import.meta.url);
export const APP_SPLIT_FILES = [
  'app.js',
  ...readdirSync(APP).filter(name => /^app_.*\.js$/.test(name) && name !== 'app_state.js').sort(),
  'views/dashboard.js',
];

export function appSource() {
  return APP_SPLIT_FILES.map(name => readFileSync(new URL(name, APP), 'utf8')).join('\n');
}
