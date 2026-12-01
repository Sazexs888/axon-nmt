// Звуковий відгук не впливає на оцінювання й безпечно вимикається браузером.
export function playFeedbackSound(correct, enabled, style = 'classic') {
  if (!enabled) return;
  try {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return;
    const context = new Audio();
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    oscillator.type = style === 'soft' ? 'triangle' : 'sine';
    oscillator.frequency.setValueAtTime(correct ? (style === 'soft' ? 540 : 660) : (style === 'soft' ? 320 : 260), context.currentTime);
    oscillator.frequency.exponentialRampToValueAtTime(correct ? (style === 'soft' ? 720 : 880) : (style === 'soft' ? 245 : 190), context.currentTime + 0.09);
    gain.gain.setValueAtTime(0.0001, context.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.035, context.currentTime + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, context.currentTime + 0.12);
    oscillator.connect(gain); gain.connect(context.destination);
    oscillator.start(); oscillator.stop(context.currentTime + 0.13);
    oscillator.addEventListener('ended', () => context.close(), {once: true});
  } catch { /* sound is optional */ }
}

/** Offline ambience. It creates audio only after the learner presses Start. */
export function createAmbientSoundController({AudioContextClass = globalThis.AudioContext || globalThis.webkitAudioContext, onState = () => {}} = {}) {
  let context = null, nodes = [], master = null, sleepTimer = null, current = 'off';
  const stop = async () => {
    clearTimeout(sleepTimer); sleepTimer = null;
    if (!context) { current = 'off'; onState(current); return; }
    const old = context, gain = master;
    try { gain?.gain?.setTargetAtTime(0, old.currentTime, 0.12); } catch {}
    nodes.forEach(node => { try { node.stop?.(old.currentTime + 0.5); } catch {} });
    nodes = []; context = null; master = null; current = 'off'; onState(current);
    setTimeout(() => old.close().catch(() => {}), 600);
  };
  const setVolume = value => {
    const volume = Math.max(0, Math.min(1, Number(value) || 0));
    if (master && context) master.gain.setTargetAtTime(volume * 0.14, context.currentTime, 0.08);
  };
  const start = async (kind, {volume = 0.25, sleepMinutes = 0} = {}) => {
    // Tear down synchronously so the new AudioContext is constructed in the
    // button's user-activation task; awaiting stop first can lose autoplay
    // permission in some browsers.
    if(context) void stop(); else { clearTimeout(sleepTimer); sleepTimer=null; current='off'; }
    if (!AudioContextClass || !['rain','brown','cafe','ambient'].includes(kind)) return false;
    try {
      context = new AudioContextClass();
      const resumed=context.resume();
      const ctx = context; master = ctx.createGain(); master.gain.value = Math.max(0,Math.min(1,Number(volume)||0))*0.14; master.connect(ctx.destination);
      if (kind === 'ambient') {
        const bus=ctx.createGain(); bus.gain.value=.32; bus.connect(master);
        [110,164.81,220].forEach((frequency,index)=>{const osc=ctx.createOscillator(),gain=ctx.createGain();osc.type='sine';osc.frequency.value=frequency;gain.gain.value=[.12,.08,.05][index];osc.connect(gain);gain.connect(bus);osc.start();nodes.push(osc,gain);});
      } else {
        const seconds=3, buffer=ctx.createBuffer(1,ctx.sampleRate*seconds,ctx.sampleRate), data=buffer.getChannelData(0);
        let brown=0; for(let i=0;i<data.length;i++){const white=Math.random()*2-1;brown=(brown+(.02*white))/1.02;data[i]=kind==='brown'?brown*3.5:white*.55+brown*.8;}
        const source=ctx.createBufferSource();source.buffer=buffer;source.loop=true;
        const filter=ctx.createBiquadFilter();filter.type=kind==='rain'?'bandpass':kind==='cafe'?'lowpass':'lowpass';filter.frequency.value=kind==='rain'?1500:kind==='cafe'?850:480;filter.Q.value=kind==='rain'?.55:.45;
        const gain=ctx.createGain();gain.gain.value=kind==='rain'?.42:kind==='cafe'?.32:.48;
        source.connect(filter);filter.connect(gain);gain.connect(master);source.start();nodes.push(source,filter,gain);
        if(kind==='cafe') {const high=ctx.createBiquadFilter(),highGain=ctx.createGain(),extra=ctx.createBufferSource();extra.buffer=buffer;extra.loop=true;high.type='bandpass';high.frequency.value=2400;high.Q.value=.3;highGain.gain.value=.035;extra.connect(high);high.connect(highGain);highGain.connect(master);extra.start();nodes.push(extra,high,highGain);}
      }
      await resumed;
      current=kind; onState(current);
      if(Number(sleepMinutes)>0) sleepTimer=setTimeout(()=>void stop(),Math.max(1,Math.min(180,Number(sleepMinutes)))*60000);
      return true;
    } catch { await stop(); return false; }
  };
  const visibility = () => { if(!context)return; if(document.hidden) void context.suspend().catch(()=>{}); else if(current!=='off') void context.resume().catch(()=>{}); };
  globalThis.document?.addEventListener('visibilitychange',visibility);
  return {start,stop,setVolume,getState:()=>current,destroy(){globalThis.document?.removeEventListener('visibilitychange',visibility);void stop();}};
}
