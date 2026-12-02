import {activitySummary, pluralUk} from './model.js';
import {GEMINI_THEMES} from './gemini_themes.js';
import {applyCustomMedia} from './media_prefs.js';

const CURATED_GEMINI_IDS = ['rankova_kava','lon','shavliya','terakota','burshtyn','zakhid_u_karpatakh','hlybokyi_okean','pivnichne_syayvo','obsydian','tsytrus','pop_art','sakura','vektor'];
const CURATED_NATIVE = {
  axon: {label:'AXON · срібло на чорному', base:'dark'},
  'warm-paper': {label:'Теплий папір', base:'light'}, sepia:{label:'Сепія',base:'light'}, white:{label:'Чистий білий',base:'light'},
  'mint-pastel':{label:'М’ятна пастель',base:'light'}, lavender:{label:'Лавандова',base:'light'}, graphite:{label:'Графіт',base:'dark'},
  'night-blue':{label:'Нічний синій',base:'dark'}, chocolate:{label:'Темний шоколад',base:'dark'}, oled:{label:'OLED чорний',base:'dark'}, 'contrast-light':{label:'Висока контрастність · світла',base:'light'}, 'contrast-dark':{label:'Висока контрастність · темна',base:'dark'},
};
export const THEMES = {...CURATED_NATIVE, ...Object.fromEntries(CURATED_GEMINI_IDS.map(id => [id, {label:GEMINI_THEMES[id].label, base:GEMINI_THEMES[id].base}]))};

export function normalizeTheme(theme) {
  if (theme === 'light') return 'white';
  if (theme === 'dark') return 'graphite';
  return Object.hasOwn(THEMES, theme) ? theme : 'graphite';
}

export function resolveTheme(theme, mode='manual', colorScheme=globalThis.matchMedia?.('(prefers-color-scheme: light)').matches ? 'light' : 'dark', hour=new Date().getHours()) {
  if (mode === 'system') return colorScheme === 'light' ? 'white' : 'graphite';
  if (mode === 'time') return hour >= 7 && hour < 18 ? 'white' : hour >= 18 && hour < 21 ? 'sepia' : 'graphite';
  return normalizeTheme(theme);
}

export function applyAppearance(state, doc=globalThis.document) {
  const media = globalThis.matchMedia?.('(prefers-color-scheme: light)');
  const palette = resolveTheme(state.theme, state.themeMode, media?.matches ? 'light' : 'dark');
  const definition = THEMES[palette];
  if (!doc?.body || !definition) return palette;
  doc.body.dataset.theme = definition.base;
  doc.body.dataset.palette = palette;
  doc.body.dataset.accent = state.accent || 'violet';
  for (const theme of Object.values(GEMINI_THEMES)) for (const token of [...Object.keys(theme.tokens || {}), ...Object.keys(theme.pet || {}), '--atom-core', '--atom-electron']) doc.body.style.removeProperty(token);
  const gemini = GEMINI_THEMES[palette];
  if (gemini?.tokens) for (const [token, value] of Object.entries(gemini.tokens)) doc.body.style.setProperty(token, value);
  if (gemini?.pet) for (const [token, value] of Object.entries(gemini.pet)) doc.body.style.setProperty(token, value);
  if (gemini?.atom?.core) doc.body.style.setProperty('--atom-core', gemini.atom.core);
  if (gemini?.atom?.electron) doc.body.style.setProperty('--atom-electron', gemini.atom.electron);
  const customAccent = /^#[0-9a-f]{6}$/i.test(state.profile?.customAccent || '') ? state.profile.customAccent : '';
  // Accent tokens are declared on body for each light/dark palette. Apply the
  // user override at the same scope so the palette selector cannot overwrite it.
  const accentStyle = doc.body.style;
  if (customAccent) { accentStyle.setProperty('--accent', customAccent); accentStyle.setProperty('--accent-2', `color-mix(in srgb, ${customAccent} 72%, #000)`); accentStyle.setProperty('--accent-wash', `color-mix(in srgb, ${customAccent} 14%, transparent)`); }
  else {
    accentStyle.removeProperty('--accent-wash');
    // A branded palette keeps its own accent; only the base palettes fall back to the CSS default.
    if (gemini?.tokens?.['--accent']) {
      accentStyle.setProperty('--accent', gemini.tokens['--accent']);
      if (gemini.tokens['--accent-2']) accentStyle.setProperty('--accent-2', gemini.tokens['--accent-2']); else accentStyle.removeProperty('--accent-2');
      accentStyle.setProperty('--accent-wash', `color-mix(in srgb, ${gemini.tokens['--accent']} 14%, transparent)`);
    } else { accentStyle.removeProperty('--accent'); accentStyle.removeProperty('--accent-2'); }
  }
  const type = state.profile?.typography || {};
  const uiFamilies = {
    system:'system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif',
    Inter:'Inter,system-ui,sans-serif',
    Manrope:'Manrope,system-ui,sans-serif',
    Rubik:'Rubik,system-ui,sans-serif',
    Literata:'Literata,Georgia,serif',
    Verdana:'Verdana,Geneva,sans-serif',
    'Trebuchet MS':'"Trebuchet MS",sans-serif',
  };
  const readingFamilies = {
    system:'Georgia,"Times New Roman",serif',
    Literata:'Literata,Georgia,serif',
    'Source Serif 4':'"Source Serif 4",Georgia,serif',
    'Noto Serif':'"Noto Serif",Georgia,serif',
    Inter:'Inter,system-ui,sans-serif',
    Manrope:'Manrope,system-ui,sans-serif',
    Verdana:'Verdana,Geneva,sans-serif',
  };
  doc.documentElement.style.setProperty('--ui-font', uiFamilies[type.uiFamily] || uiFamilies.system);
  doc.documentElement.style.setProperty('--ui-scale', `${Math.max(90,Math.min(140,Number(type.uiScale)||100))/100}`);
  doc.documentElement.style.setProperty('--reading-font', readingFamilies[type.readingFamily] || readingFamilies.system);
  doc.documentElement.style.setProperty('--reading-size', `${16*Math.max(90,Math.min(140,Number(type.readingScale)||110))/100}px`);
  doc.documentElement.style.setProperty('--reading-line-height', `${Math.max(1.45,Math.min(2.2,Number(type.lineHeight)||1.8))}`);
  doc.documentElement.style.setProperty('--reading-letter-spacing', `${Math.max(-0.02,Math.min(0.08,Number(type.letterSpacing)||0))}em`);
  doc.documentElement.style.setProperty('--reading-column-width', `${Math.max(560,Math.min(920,Number(type.columnWidth)||760))}px`);
  doc.documentElement.style.setProperty('--ui-weight', `${[400,500,600,700].includes(Number(type.uiWeight)) ? Number(type.uiWeight) : 500}`);
  // Warm the selected local faces so offline settings and first paint do not fall back
  // to a platform font while the browser is still resolving the WOFF2 ranges.
  if (doc.fonts?.load) {
    const uiFace = type.uiFamily && uiFamilies[type.uiFamily] ? type.uiFamily : 'system';
    const readingFace = type.readingFamily && readingFamilies[type.readingFamily] ? type.readingFamily : 'system';
    const loads = [];
    if (uiFace !== 'system') loads.push(doc.fonts.load(`16px ${uiFace}`, 'Українська ґ є і ї'));
    if (readingFace !== 'system') loads.push(doc.fonts.load(`16px \"${readingFace}\"`, 'Ґрунтовне читання'));
    Promise.all(loads).catch(() => {});
  }
  doc.body.classList.toggle('reduce-motion', Boolean(state.reduceMotion));
  doc.body.dataset.uiStyle = ['classic', 'editorial', 'cushion', 'swiss', 'glass'].includes(state?.profile?.uiStyle) ? state.profile.uiStyle : 'classic';
  applyCustomMedia(doc);
  return palette;
}

export function renderProfile(state, doc=globalThis.document) {
  if (!doc) return;
  const profile = state.profile || {};
  const petSelect = doc.querySelector('#pet-character'); if (petSelect) petSelect.value = ['atomik','sigma','teabit','planetka','kometa','chorna_dira','molekula','sonechko'].includes(profile.petCharacter) ? profile.petCharacter : 'atomik';
  const petEnabled=doc.querySelector('#pet-enabled'); if(petEnabled) petEnabled.checked=profile.petEnabled!==false; const petScale=doc.querySelector('#pet-scale'); if(petScale) petScale.value=String(profile.petScale||3); const petOpacity=doc.querySelector('#pet-opacity'); if(petOpacity) petOpacity.value=String(Math.round((Number(profile.petOpacity??1))*100)); const petStyle=doc.querySelector('#pet-style'); if(petStyle) petStyle.value=profile.petStyle==='pixel'?'pixel':'hd'; const petRemember=doc.querySelector('#pet-remember-position'); if(petRemember) petRemember.checked=profile.petRememberPosition!==false;
  const input = doc.querySelector('#profile-name');
  if (input && doc.activeElement !== input) input.value = profile.name || '';
  const classInput = doc.querySelector('#profile-class-code');
  if (classInput && doc.activeElement !== classInput) classInput.value = profile.classCode || '';
  const uiStyleSelect = doc.querySelector('#ui-style-mode');
  if (uiStyleSelect) uiStyleSelect.value = ['classic', 'editorial', 'cushion', 'swiss', 'glass'].includes(profile.uiStyle) ? profile.uiStyle : 'classic';
  const color = ['violet','mint','blue','amber','rose','cyan','coral','green'].includes(profile.avatarColor) ? profile.avatarColor : 'violet';
  const initial = (profile.name || 'Учень').trim().split(/\s+/).slice(0,2).map(part => [...part][0] || '').join('').toLocaleUpperCase('uk') || 'У';
  doc.querySelectorAll('.avatar,.top-avatar').forEach(node => { node.textContent = initial; node.dataset.avatarColor = color; });
  applyCustomMedia(doc);
  const nameLabel = doc.querySelector('.profile-copy b');
  if (nameLabel) nameLabel.textContent = profile.name?.trim() || 'Мій профіль';
  const greeting=doc.querySelector('#home-greeting'); if(greeting) greeting.textContent=profile.name?.trim() || 'досліднику';
  const progress = doc.querySelector('#profile-stats');
  if (progress) {
    const completed = Object.values(state.courseProgress || {}).filter(row => row?.completedAt > 0).length;
    const knownWords = Object.entries(state.cardSchedule || {}).filter(([id,row]) => id.startsWith('eng-vocab-') && row?.lastRating === 'known').length;
    const hours = Math.floor((Number(state.totalSeconds) || 0) / 3600);
    const streak = activitySummary(state.attempts, new Date(), state.studyEvents).streak;
    progress.innerHTML = `<div><b>${streak}</b><small>${pluralUk(streak, ['день поспіль', 'дні поспіль', 'днів поспіль'])}</small></div><div><b>${hours}</b><small>${pluralUk(hours, ['година навчання', 'години навчання', 'годин навчання'])}</small></div><div><b>${completed}</b><small>пройдені уроки</small></div><div><b>${knownWords}</b><small>вивчені англійські слова</small></div><div><b>${Math.max(0,Number(state.attempts?.length)||0)}</b><small>збережені відповіді</small></div>`;
  }
  const goalScores = state.planner?.targetScores || {};
  for (const id of ['math','ukrainian','history','english']) {
    const field = doc.querySelector(`#profile-goal-${id}`);
    if (field && doc.activeElement !== field) field.value = goalScores[id] || '';
  }
  const examDate=doc.querySelector('#profile-exam-date'); if(examDate && doc.activeElement!==examDate) examDate.value=state.planner?.examDate||'';
  const minutes=doc.querySelector('#profile-minutes-per-day'); if(minutes && doc.activeElement!==minutes) minutes.value=String(state.planner?.minutesPerDay||20);
  const avatarSelect=doc.querySelector('#profile-avatar'); if(avatarSelect) avatarSelect.value=color;
  const type=profile.typography||{};
  const selects = {uiFamily:type.uiFamily,uiScale:type.uiScale,uiWeight:type.uiWeight,readingFamily:type.readingFamily,readingScale:type.readingScale,lineHeight:type.lineHeight,letterSpacing:type.letterSpacing,columnWidth:type.columnWidth};
  for (const [key,value] of Object.entries(selects)) {
    const field=doc.querySelector(`[data-typography="${key}"]`);
    if(field && doc.activeElement!==field && value!=null) field.value=String(value);
  }
  const mode=doc.querySelector('#theme-mode');
  if(mode && doc.activeElement!==mode) mode.value=state.themeMode||'manual';
  const palette=resolveTheme(state.theme,state.themeMode);
  const theme=doc.querySelector(`[data-theme-choice="${palette}"]`);
  doc.querySelectorAll('[data-theme-choice]').forEach(button=>{const selected=button===theme;button.classList.toggle('selected',selected);button.setAttribute('aria-pressed',String(selected));});
  const themeSelect=doc.querySelector('#custom-theme-select');
  if (themeSelect) {
    const themes=Array.isArray(profile.customThemes) ? profile.customThemes.slice(0,10) : [];
    themeSelect.replaceChildren(new Option(themes.length ? 'Обрати тему…' : 'Немає збережених тем',''));
    themes.forEach((item,index)=>themeSelect.append(new Option(item.name || `Тема ${index+1}`,String(index))));
  }
  const sound=state.soundscape||{};
  const soundSelect=doc.querySelector('#soundscape-choice'); if(soundSelect) soundSelect.value=sound.kind||'off';
  const volume=doc.querySelector('#soundscape-volume'); if(volume) volume.value=String(Math.round((Number(sound.volume)||0.25)*100));
  const timer=doc.querySelector('#soundscape-timer'); if(timer) timer.value=String(sound.sleepMinutes||0);
  const soundButton=doc.querySelector('#soundscape-toggle');
  if(soundButton){soundButton.textContent=sound.enabled?'Зупинити фоновий звук':'Увімкнути фоновий звук';soundButton.setAttribute('aria-pressed',String(Boolean(sound.enabled)));}
  const uiOutput=doc.querySelector('#ui-scale-output'); if(uiOutput) uiOutput.value=`${type.uiScale||100}%`;
  const readingOutput=doc.querySelector('#reading-scale-output'); if(readingOutput) readingOutput.value=`${type.readingScale||110}%`;
}
