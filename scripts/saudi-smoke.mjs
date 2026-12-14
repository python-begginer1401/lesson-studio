import { NabraTTS } from 'nabra-tts';
import { writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname } from 'node:path';
import { pathToFileURL } from 'node:url';
const requireFromNabra = createRequire(createRequire(import.meta.url).resolve('nabra-tts/package.json'));
const wasmPaths = pathToFileURL(dirname(requireFromNabra.resolve('onnxruntime-web')) + '/').href;
const base = 'https://huggingface.co/Aziiizco/nabra-saudi-7m-sherpa-onnx/resolve/560f90822b83124c8f4d21e690256ef8117206ff';
const tts = await NabraTTS.load({ worker: false, device: 'wasm', wasmPaths, modelUrl: base + '/model.onnx', voiceUrl: base + '/voices.bin' });
try {
  const { audio, sampleRate } = await tts.generate('يا أهلاً وسهلاً، كيف حالكم؟ إن شاء الله طيبين وبأحسن حال.');
  if (!audio.length || !audio.every(Number.isFinite)) throw Error('No valid speech');
  console.log('Generated seconds:', audio.length / sampleRate);
  await writeFile(process.argv[2] || 'saudi-test.wav', Buffer.from(await tts.toWav(audio).arrayBuffer()));
} finally { await tts.dispose(); }
