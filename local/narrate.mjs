// Generate one short MSA narration segment locally. Text is read from stdin.
import { NabraTTS } from 'nabra-tts';
import { writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname } from 'node:path';
import { pathToFileURL } from 'node:url';

const output = process.argv[2];
if (!output) throw new Error('Provide the WAV output path.');
let text = '';
for await (const chunk of process.stdin) text += chunk;
if (!text.trim()) throw new Error('The script is empty.');
const ortDir = dirname(createRequire(import.meta.url).resolve('nabra-tts/package.json'));
const requireFromNabra = createRequire(`${ortDir}/package.json`);
const wasmDir = dirname(requireFromNabra.resolve('onnxruntime-web'));
const tts = await NabraTTS.load({ worker: false, device: 'wasm', wasmPaths: pathToFileURL(`${wasmDir}/`).href });
try {
  const { audio, sampleRate } = await tts.generate(text);
  if (!audio.length || !audio.every(Number.isFinite)) throw new Error('Speech generation failed.');
  await writeFile(output, Buffer.from(await tts.toWav(audio, sampleRate).arrayBuffer()));
} finally {
  await tts.dispose();
}
