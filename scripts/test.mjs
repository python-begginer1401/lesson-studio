import {test} from 'node:test';import assert from 'node:assert/strict';import {splitScript,stamp,wav,srtText} from '../logic.js';
test('preserves all words in Arabic and English',()=>{const text='السلام عليكم ورحمة الله وبركاته. This is a test. '.repeat(500).trim();const chunks=splitScript(text);assert.equal(chunks.join(' '),text.replace(/\s+/g,' '));assert.ok(chunks.length>100);});
test('long subtitle times',()=>{assert.equal(stamp(1800.125),'00:30:00,125');assert.match(srtText([{start:1800,end:1805,text:'مرحبا'}]),/00:30:05,000/);});
test('WAV format',async()=>{const b=await wav(new Float32Array([0,.5,-.5]),24000).arrayBuffer();assert.equal(b.byteLength,50);assert.equal(new DataView(b).getUint32(24,true),24000);});
