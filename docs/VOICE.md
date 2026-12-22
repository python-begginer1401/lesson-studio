# Arabic narration audit

22 December 2026 · Lesson Studio · private, noncommercial family use

## Recommendation

Use **Jata Female** as the first voice to review. I listened to the full Arabic comparison recordings and the separate narration assembled by the slide renderer. The Jata speaker sounded more measured and easier to follow. The greeting and prayer were clearer to me. The Nabra control ran through some words quickly, particularly in the opening and the final supplication. Both carried a synthetic cadence. Jata still produced abrupt breaks and uncertain word endings around «وأخلاقه» and «تعالى». These are subjective observations from the test script. A fluent reviewer should check religious passages before distribution. No voice is certified for Qur’anic recitation.

The two other selections use genuine female speaker IDs trained for Modern Standard Arabic. A remote inference check succeeded for both. Their comfort over long lectures and their performance on the full evaluation script remain unverified. None of these choices uses an uploaded reference, a male default, a formant effect, or a pitch/speed preset.

## Previous voice paths

| Source | What actually runs |
| --- | --- |
| Public source at `5b4c564`, `src 2.js` | The internal ID `namaa` calls the public Nabra Saudi demo with speed 0.95 and selects its first result. The [demo implementation](https://huggingface.co/spaces/oddadmix/Nabra-Saudi-Demo/raw/main/app.py) currently defaults that result to [Nabra Saudi 82M](https://huggingface.co/oddadmix/Nabra-Saudi-82M), checkpoint `nabra_saudi_82m_v0.pth`, speaker `af_msa.pt`, Arabic dialect phonemization with automatic MSA diacritization disabled. Its second result uses the 7M student. The service can change independently of GitHub. The broken entry path on main prevents treating this as proof of the voice a particular visitor received. |
| Recovered browser/Mac integration | The same internal ID loads [Aziiizco’s 7M export](https://huggingface.co/Aziiizco/nabra-saudi-7m-sherpa-onnx/tree/560f90822b83124c8f4d21e690256ef8117206ff), revision `560f90822b83124c8f4d21e690256ef8117206ff`. ONNX FP32 `model.onnx` derives from `nabra_saudi_7m.pth`, with `voices.bin` containing the shared female `af_msa` style data. Browser Nabra 0.1.1-lesson.1 runs eSpeak and a patched ONNX interface at speed 0.95. The earlier MSA option requests `oddadmix/Nabra-7M-Distill-ONNX` on an unpinned revision. |
| Experimental lower-voice option | A linear interpolator multiplied pitch by 0.8909 and lengthened speech by 12.25%. It preserved the same identity. A separate earlier pitch study measured 215.9, 191.5 and 171.3 Hz median fundamental frequency on its original, −2 and −4 semitone files. Those three clips represent one speaker. |

Both Saudi Nabra checkpoints are mono 24 kHz models in the Kokoro / StyleTTS2 family. The [7M student](https://huggingface.co/oddadmix/Nabra-Saudi-7M) shares the 82M teacher's speaker. Neither path above establishes that the separately published NAMAA model was heard. The Nabra code and checkpoint cards state Apache 2.0. The old WebAssembly frontend includes eSpeak NG under GPL-3.0-or-later.

## Model selection and restrictions

| Candidate | Evidence and decision |
| --- | --- |
| [NAMAA Saudi TTS](https://huggingface.co/NAMAA-Space/NAMAA-Saudi-TTS/blob/main/README.md) | Priority candidate. MIT, Saudi conversational Arabic, Chatterbox Multilingual with `t3_mtl23ls_v2.safetensors`. The example permits CUDA, CPU or MPS and optional reference audio. The documentation does not establish a specific built-in female identity. No consented personal voice was used. No local benchmark. |
| [Resemble Chatterbox Multilingual](https://github.com/resemble-ai/chatterbox) | MIT, Arabic among the supported languages. The current V3 multilingual model is about 0.5B parameters. Speaker conditioning would require a verified preset or authorized reference. This and the original NAMAA design are related, so they count as one family. |
| [NAMAA Saudi TTS V2](https://huggingface.co/NAMAA-Space/NAMAA-Saudi-TTS-V2) | Najdi Arabic, Habibi/F5-TTS flow matching, about 335M parameters with a 24 kHz vocoder. The publisher requires 5–8 seconds of reference speech and describes CC BY-NC-SA 4.0 terms. No cleared reference or CPU performance evidence here. |
| [Nabra Saudi 82M](https://huggingface.co/oddadmix/Nabra-Saudi-82M) and [7M](https://huggingface.co/oddadmix/Nabra-Saudi-7M) | The 82M FP32 checkpoint is about 328 MB and the student about 30 MB. CPU inference is documented. The 7M export was exercised locally as the baseline. Their shared style pack cannot provide three different speakers. |
| [Jata-AI Jata-Talk-Mini](https://huggingface.co/Jata-AI/Jata-Talk-Mini) | Selected. CPU ONNX, 8.76M parameters, 38.4 MB, Saudi and MSA, tiny-voca family. Revision `f346ef1e12cb15e53949d0597e01227cb506e3ba`, step 82000, `Female` index 1. [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Credit Jata-AI. The adapter changes preprocessing and supplies its own pauses. Commercial use requires a different license. |
| [oddadmix tiny-voca-arabic-v2.1](https://huggingface.co/oddadmix/tiny-voca-arabic-v2.1/blob/main/README.md) | Selected. Independently trained 4.53M parameter MSA model, CPU ONNX, 21.4 MB. Revision `8562a4eabc31f6d01f3c65ac96df4ad9f6af254b`, step 200000, news `nf2` index 2 and story `sf1` index 4. Apache 2.0. Credit oddadmix and tiny-voca by Muhammed Nazeem. The combined pipeline uses Jata vowel prediction and therefore retains the noncommercial restriction. |

The selected implementations use 24 kHz mono output, native speed 1, zero pitch offset and pitch range 1. Neural weights have no per-minute API fee. Hosting, queue capacity, storage and transfer are independent requirements. Optional Tiny voices require their own pinned checkpoint and the Jata vowel model. A CPU test on a development computer or a CI runner does not furnish a production service.

## Measurements and listening

Both comparison runs used all four supplied paragraphs, 89 whitespace-separated words. The test ran locally with Python 3.11, NumPy 1.26.4 and ONNX Runtime 1.20.1 on CPU. The baseline used the previous browser phonemizer with the actual 7M ONNX checkpoint. Both use native speed, the same sentence and paragraph gap policy and no pitch processing. The Nabra comparison measures the integrated model, not a fresh response from the public 82M demo. The standalone and assembled Jata examples differ slightly because the renderer splits long phrases at additional natural boundaries.

| Measurement | Nabra 7M control | Jata direct | Jata slide narration |
| --- | ---: | ---: | ---: |
| Duration | 36.180 s | 48.331 s | 48.353 s |
| Words/minute, including pauses | 147.6 | 110.5 | 110.4 |
| Estimated voiced F0, 10th / median / 90th percentile | 179 / 209 / 261 Hz | 131 / 170 / 230 Hz | 132 / 171 / 234 Hz |
| Peak sample | −0.92 dBFS | −3.79 dBFS | −3.98 dBFS |
| RMS including silence | −18.93 dBFS | −22.05 dBFS | −22.12 dBFS |
| Full-scale samples | 0 | 0 | 0 |

Pitch estimates use a cumulative normalized difference search on 40 ms frames, 10 ms hops, an energy gate and an approximate 90–400 Hz search range. They describe the recordings and cannot establish gender, perceived age, correctness or comfort. Waveforms used for measurements remained at the declared 24 kHz. Listening copies were independently resampled for playback. On these samples the lower median pitch and more spacious phrasing came from a different model and speaker.

### Audio integrity

* The old browser WAV writer uses signed PCM16, little-endian, mono, with the supplied sample rate and two bytes per sample. I found no explicit faster playback in the inspected synthesis path. The old public path accepted the demo video's audio track, which remains unverified. The old local path encoded audio twice, ultimately as 48 kHz AAC. The optional pitch control was an intentional change.
* The earlier worker's real 0.675 s Nabra input and decoded 48 kHz AAC output, properly resampled to 24 kHz, both contained 16,200 samples. Correlation was 0.999615, median F0 was 218.9 Hz in each, and neither clipped. The result does not support a 16/24/48 kHz header mismatch for that particular sample.
* The new slide test assembled six PCM checkpoints and encoded AAC once. Source and decoded MP4 audio each contained 1,160,480 mono samples at 24 kHz. The PCM correlation was 0.999848 with 35.12 dB signal-to-error ratio. RMS changed by −0.02 dB, median estimated F0 remained 171 Hz and no samples reached full scale. Two-second waveform windows at the beginning, middle and end showed zero samples of lag. There were 1,209 video frames at 25 fps, ending 6.67 ms after the narration. These checks address timing and audio integrity, independently of mouth movement.
* A [remote CI run](https://github.com/python-begginer1401/lesson-studio/actions/runs/51066185171) downloaded and validated the assets, then synthesized a short public greeting with two different MSA speaker settings. The same model yielded 4.077 s for `nf2` and 4.951 s for `sf1`, both at 24 kHz. This verifies short inference with different trained identities. I did not listen to those two remote artifacts.

### Pronunciation and remaining risks

* The previous phonemizer emitted identical tokens for سار / صار, تِين / طِين and دَرَبَ / ضَرَبَ. The new phonemizer kept each pair distinct. A token distinction alone cannot prove the audible pronunciation.
* Stock Jata preprocessing removed typed marks and could split «يقرّب» mid-word. It also proposed «دَرَسْنَا» in place of «دَرْسِنَا» in the greeting. The new speech-only copy retains existing marks, predicts missing ones, and supplies fixed readings for common expressions. Text shown to the teacher and used by captions comes from the original. Validate ambiguous names and final case vowels separately. The hand-maintained readings cover phrases from the evaluation text, so results on it cannot be generalized to all lessons.
* Dates are read in entered order, without calendar conversion. Numeric combinations, abbreviations and contextual grammar still need review. The adapter rejects unsupported writing instead of silently dropping it. Mixed Latin text, some specialized Qur'anic signs, and English narration remain unsupported by these Arabic voices. Honorific ligatures use explicit readings. Standalone abbreviations are never expanded into a religious salutation by guesswork.
* Word intervals come from model token durations checked against the generated sample count. Changes in word count after number or dictionary expansion require coarser caption timing. There is no independent acoustic transcription test.
* Eight local checks passed for diacritic preservation, emphasis tokens, ligatures, numeric handling, speaker selection, rejected inputs, timing coverage and the WAV header. A 141-word unpunctuated speech test yielded all 141 intervals across internal model chunks. It exercised splitting only.

### Maintenance

Build with `python tiny_voice.py --install` using writable build directories specified by `JATA_MODEL_DIR` and `TINY_MODEL_DIR`. Lock the installed assets read-only before running the worker. Use `python tiny_voice.py --smoke-test samples` for MSA voices. For Jata, pipe UTF-8 Arabic into `python jata_voice.py --output check.wav`. Keep test and live data separate. Keep publisher credits and applicable licenses with any model distribution. Do not remove the noncommercial usage condition or change checkpoints without repeating the audio and speaker checks.
