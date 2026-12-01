import test from 'node:test';
import assert from 'node:assert/strict';
import {THEMES,normalizeTheme,resolveTheme,applyAppearance} from '../app/appearance.js';

test('all named palettes resolve to a light or dark color scheme',()=>{
  assert.equal(Object.keys(THEMES).length,25); // 12 native (incl. AXON brand) + 13 curated Gemini themes
  for(const [id,theme] of Object.entries(THEMES)) assert.ok(['light','dark'].includes(theme.base),id);
});

test('legacy light and dark preferences migrate and invalid palettes fall back safely',()=>{
  assert.equal(normalizeTheme('light'),'white');
  assert.equal(normalizeTheme('dark'),'graphite');
  assert.equal(normalizeTheme('made-up'),'graphite');
});

test('system and time modes choose predictable palettes without changing the saved manual choice',()=>{
  assert.equal(resolveTheme('sepia','system','light',22),'white');
  assert.equal(resolveTheme('sepia','system','dark',12),'graphite');
  assert.equal(resolveTheme('lavender','time','dark',9),'white');
  assert.equal(resolveTheme('lavender','time','dark',19),'sepia');
  assert.equal(resolveTheme('lavender','time','dark',22),'graphite');
  assert.equal(resolveTheme('lavender','manual','dark',22),'lavender');
});

test('custom accent is applied at body scope and removed when reset',()=>{
  const props = new Map();
  const style = {setProperty:(key,value)=>props.set(key,value),removeProperty:key=>props.delete(key)};
  const doc = {body:{dataset:{},style,classList:{toggle:()=>{}}},documentElement:{style}};
  const state = {theme:'morning-coffee',themeMode:'manual',accent:'violet',profile:{customAccent:'#123456'}};
  applyAppearance(state,doc);
  assert.equal(props.get('--accent'),'#123456');
  assert.match(props.get('--accent-2'),/color-mix/);
  state.profile.customAccent='';
  applyAppearance(state,doc);
  assert.equal(props.has('--accent'),false);
});
