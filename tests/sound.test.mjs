import test from 'node:test';
import assert from 'node:assert/strict';
import {createAmbientSoundController} from '../app/sound.js';

function audioMock(){
  const events=[];
  class Node {constructor(){this.gain={value:0,setTargetAtTime(){}};this.frequency={value:0};this.Q={value:0};}connect(){}start(){}stop(){}}
  class Context {
    constructor(){events.push('constructed');this.currentTime=0;this.sampleRate=8;this.destination={};this.state='suspended';}
    async resume(){events.push('resumed');this.state='running';}
    async suspend(){this.state='suspended';}
    async close(){events.push('closed');}
    createGain(){return new Node();} createOscillator(){return new Node();} createBiquadFilter(){return new Node();}
    createBuffer(_channels,length){const data=new Float32Array(length);return {getChannelData:()=>data};}
    createBufferSource(){return new Node();}
  }
  return {Context,events};
}

test('ambient audio creates no context before an explicit start and releases it on stop',async()=>{
  const mock=audioMock(),states=[];
  const audio=createAmbientSoundController({AudioContextClass:mock.Context,onState:value=>states.push(value)});
  assert.equal(audio.getState(),'off');assert.deepEqual(mock.events,[]);
  assert.equal(await audio.start('brown',{volume:.3}),true);
  assert.deepEqual(mock.events,['constructed','resumed']);assert.equal(audio.getState(),'brown');
  audio.setVolume(.2);await audio.stop();assert.equal(audio.getState(),'off');assert.deepEqual(states,['brown','off']);
  await new Promise(resolve=>setTimeout(resolve,650));assert.ok(mock.events.includes('closed'));
  audio.destroy();
});

test('unsupported or invalid ambience stays off without creating audio',async()=>{
  const audio=createAmbientSoundController({AudioContextClass:null});
  assert.equal(await audio.start('rain'),false);assert.equal(await audio.start('unknown'),false);assert.equal(audio.getState(),'off');
  await audio.stop();audio.destroy();
});
