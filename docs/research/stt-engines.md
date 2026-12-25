# Transcriber Pro: speech-to-text and speaker-recognition research

Prepared Dec 9, 2026, for [issue #3](https://github.com/OtherMatty/transcriber-pro/issues/3) (speech-to-text engine) and [issue #4](https://github.com/OtherMatty/transcriber-pro/issues/4) (speaker-recognition package and license). Research only: nothing was installed, and nothing was timed on the owner's machines.

**Estimates.** The speeds below are scaled from published benchmarks on other computers. They are not timings from the owner's machines. Treat the hours and minutes as estimates until a real clip is timed.

**Speaker default changed.** This research recommended Senko for speaker recognition. A decision on the same day changed the default to pyannote (community-1), because it is the most popular and the best documented. Senko stays an optional fast plug-in. See [Speaker recognition](../DECISIONS.md#speaker-recognition) in the decision log. The tables below are the research. They are not rewritten to hide the earlier recommendation.

**Speech default changed.** This research picked Quality (`large-v3-turbo`) as the default. A later English boardroom check made Fast (`small.en`) the default, and made the app English-only. Quality stays optional. See [English only, and small.en is the default](../DECISIONS.md#english-small-en-default). The tables below are still the December 9 research.

Machine names are left out of this public repo. "Dev laptop" means the personal Windows laptop used for the first build. "Work virtual desktop" means a possible 2-core work desktop for short clips.

<a id="hardware"></a>

## Hardware this is planned for

- **Dev laptop:** personal Windows laptop, Intel Core i7-8665U (4 cores / 8 threads, 15 W), 32 GB RAM, integrated graphics only (no NVIDIA graphics card). PassMark multithread score 6,127. This is also the first build machine. See [Where we build and test](../DECISIONS.md#test-machines).
- **Worst case:** work virtual desktop, 2 Xeon Ice Lake cores, 16 GB RAM (about 4 GB free), no graphics card.
- **Later:** a newer work laptop in January 2027.

The hardware floor for the app is lower than the dev laptop's 32 GB: a 4-core laptop CPU, 8 to 16 GB of RAM, and no graphics card. See [Hardware floor](../DECISIONS.md#hardware-floor).

---

<a id="recommendation"></a>

## 1. Recommendation

**Speech-to-text: faster-whisper** (MIT, Python, runs on the CPU with int8 compression). Use **Whisper small.en for "Fast"** and **Whisper large-v3-turbo for "Quality"**. The two are the same Whisper family and load through the same line of code with a different model name, so the toggle is a setting, not a rebuild. All of these model files are MIT and none need a Hugging Face account.

This part was accepted on December 9. The later default is Fast (`small.en`). See [Speech-to-text engine](../DECISIONS.md#speech-to-text) and [English only, and small.en is the default](../DECISIONS.md#english-small-en-default).

**Speaker recognition (diarization), as this research first recommended: Senko** (MIT). It was the best mix of accuracy and CPU speed in the comparisons found here. Its models ship inside the pip package (no Hugging Face sign-up, no gated download), and it returns a "voice fingerprint" (speaker centroid) for each speaker. That fingerprint is what the later "suggest a name for this speaker" feature needs. Keep the diarization step behind a small plug-in interface so NVIDIA Nemotron 3 Diarization or pyannote community-1 can be swapped in later if Senko mislabels speakers.

**What was decided instead:** pyannote (community-1) is the default plug-in. Senko is the optional fast plug-in. The same slot can take Nemotron later. See [Speaker recognition](../DECISIONS.md#speaker-recognition).

**Expected time for a 2-hour meeting on the dev laptop (estimates, see [section 5](#processing-time)):**

- Fast (small.en) plus Senko: **about 1.5 to 2 hours**
- Quality (large-v3-turbo) plus Senko: **about 4.5 to 6 hours** (an overnight job)
- pyannote instead of Senko, which is the chosen default, adds roughly **1.5 to 2 hours** of speaker time on this laptop, on top of the speech-to-text hours
- The 2-core work virtual desktop: usable for short clips on Fast, not practical for 2-hour meetings on Quality

---

<a id="speech-to-text"></a>

## 2. Speech-to-text comparison

Accuracy is word error rate (WER, lower is better). "AMI" is a public set of recorded meetings, so it is the closest match to this use. The leaderboard RTFx column is measured on GPUs and is ignored here. CPU speed is shown as "x realtime": 2x means 1 hour of audio takes 30 minutes.

| Engine / model | English WER (avg) | AMI meeting WER | CPU speed, published | RAM (peak) | Windows / Python | License / account | Maintenance |
|---|---|---|---|---|---|---|---|
| **faster-whisper, small.en** | 8.6% | 17.9% | 3.3x realtime (i7-10700 VM, 8 threads, int8) | ~1.3 GB | Easy: pip, bundles audio decoding (PyAV) | MIT / none | Last push Nov 25, 2026 |
| faster-whisper, medium.en | 8.1% | 16.7% | 1.3x realtime (same test) | ~2.6-3.0 GB | Easy | MIT / none | same |
| **faster-whisper, large-v3-turbo** | 7.8% | 16.1% | 1.1x realtime (same test); 4.2x on a 4-vCPU Xeon with newer instructions | ~2.2-2.8 GB | Easy | MIT / none | same |
| faster-whisper, large-v3 | 7.4% | 16.0% | 0.7x realtime (same test); wrote words nobody said in one test | ~7.4-7.8 GB | Easy | MIT / none | same |
| distil-large-v3.5 (runs in faster-whisper) | 7.0-7.2% | 14.6% | Similar to turbo to ~1.5x faster (sources differ) | ~2.1 GB | Easy | MIT / none | active |
| whisper.cpp (same Whisper models) | same as Whisper | same | On one older 4-core laptop, turbo was ~7x slower than realtime; faster-whisper was ~3x faster than whisper.cpp there | large ~3.9 GB | Medium: standalone .exe, C++ | MIT / none | Very active (Dec 8, 2026) |
| WhisperX (faster-whisper + word alignment + pyannote) | same as Whisper | same | Same STT speed; adds an alignment model and pyannote | Higher (PyTorch) | Medium-hard: PyTorch + gated pyannote model | BSD-2 / HF token for diarization | Active (Nov 21, 2026) |
| sherpa-onnx + NVIDIA Parakeet TDT 0.6B v3 (int8) | 6.3% | **11.4%** | 15.5x realtime (4-vCPU Xeon, newer instructions) | ~1.2-3 GB | Easy: pip | Apache-2.0 code, CC-BY-4.0 model / none | Very active |
| sherpa-onnx + other ONNX models (Whisper, Moonshine, SenseVoice) | varies | varies | SenseVoice 35x, Moonshine base 28x (same Xeon) | 0.5 GB | Easy | Apache-2.0 / none | Very active |
| Vosk (vosk-model-en-us-0.22) | 5.7% LibriSpeech clean, 6.05% TED (older Kaldi model) | n/a | Fast, built for small devices | model 1.8 GB on disk | Easy | Apache-2.0 / none | Active (Dec 2, 2026) |
| Moonshine (Medium Streaming) | 6.65% | 10.7% | Built for live/short speech; long-file use unverified | small | Easy | MIT for English models / none | Active (Nov 10, 2026) |

**How to read this**

- On meeting audio (AMI), NVIDIA Parakeet v3 and Moonshine beat Whisper by about 5 points of WER. That is a real gap, but those models do not share Whisper's family of sizes, so using one means adding a second engine.
- Whisper large-v3 is not worth it on a CPU: it is slower than turbo, uses about 3x the RAM, and one independent test saw it insert text that was not spoken.
- whisper.cpp uses the same models as faster-whisper but was slower on CPU in the published laptop test, and it is a separate program rather than a Python library.

<a id="speaker-recognition"></a>

## 3. Speaker-recognition (diarization) comparison

DER / WDER: share of time (DER) or words (WDER) given to the wrong speaker. Lower is better. The two big comparisons disagree on pyannote vs Nemotron because they use different test sets and scoring, so both are shown.

| Option | Accuracy, published | CPU speed, 4 cores | Speaker fingerprints for later name suggestions? | License / account | Windows install | Maintenance |
|---|---|---|---|---|---|---|
| **Senko** (MIT) | memozero WDER: 5.6% avg; AMI meetings 7.5% / 5.6%. Own README: AMI-IHM DER 26.5% | 2.6 min per hour of audio | **Yes**: returns speaker_centroids + speaker_similarity() | MIT (bundles pyannote segmentation-3.0 under MIT, CAM++ under Apache-2.0) / **none** | pip has a Windows wheel (81 MB) + PyTorch | Small project (316 stars), last push Aug 27, 2026 |
| NVIDIA Nemotron 3 Diarization (ONNX) | memozero WDER: 2.9% avg; AMI 6.3% / 2.2%. TypeWhisper AMI DER 27.7% | 1.6 min per hour of audio | Not documented (end-to-end model; would need a separate embedding model) | OpenMDW-1.1, free to use and share / none (ONNX export not gated) | ONNX Runtime, newer/less proven | Released Sep 23, 2026 |
| pyannote speaker-diarization-community-1 | TypeWhisper AMI DER **19.9%** (best there). memozero WDER 8.4% avg | **48.8 min per hour of audio** | **Yes**: output.speaker_embeddings | CC-BY-4.0, **gated**: accept conditions + HF token once | pip + PyTorch (heavy) | Active (Dec 3, 2026) |
| pyannote 3.1 | Worse than community-1 in both comparisons | 48.7 min per hour | Yes (same codebase) | MIT, gated / HF token | same | same |
| sherpa-onnx diarization (pyannote segmentation + speaker embeddings) | Poor in both tests: memozero WDER 35.2%; TypeWhisper AMI DER 78.1% (0 of 16 correct speaker counts, default settings) | 4.1 min per hour | Yes (its speaker-recognition models) | Apache-2.0 code; segmentation model is MIT | Easy | Very active |
| NVIDIA Sortformer 4spk v2.1 | memozero WDER 5.8% avg | 2.8 min per hour | Not documented | NVIDIA Open Model License; **max 4 speakers** | NeMo/PyTorch | active |
| SpeechBrain | No comparable recent CPU benchmark found | unverified | Yes (embedding models) | Apache-2.0 | PyTorch | Active |

**Why the research suggested Senko over pyannote:** on a 4-core CPU, pyannote community-1 took about 49 minutes per hour of audio, so a 2-hour meeting would spend about 1.6 hours just on speakers, before transcription. Senko took 2.6 minutes per hour and scored better in the memozero test. Senko also avoids the Hugging Face sign-up. The trade-off is that Senko is a small project.

The [decision log](../DECISIONS.md#speaker-recognition) still picks pyannote as the default, and accepts that extra time, because pyannote is the most popular and the best documented. Senko remains the optional fast plug-in.

---

<a id="architecture"></a>

## 4. Architecture for the speed/quality toggle

- One Python backend, one "transcriber" plug-in slot and one "diarization" plug-in slot.
- The toggle picks the model name passed to faster-whisper: small.en (Fast) or large-v3-turbo (Quality). Fast is the default selection. Quality is optional. No rebuild.
- Later, a "Fast+" option could plug in Parakeet v3 through sherpa-onnx if meeting accuracy matters more. It is a new plug-in, not a rewrite.
- Diarization runs after transcription. Word or segment timestamps from faster-whisper are matched to the diarization plug-in's "who spoke when" timeline, to label each line Speaker 1, Speaker 2, and so on. The default plug-in is pyannote (community-1). Senko is the optional fast plug-in.
- Run the steps one after the other, not at the same time, to keep memory low on the work virtual desktop.

See [Swappable engines](../DECISIONS.md#plug-in-slots).

<a id="processing-time"></a>

## 5. Estimated processing time for a 2-hour meeting

**How the estimate was made:** Big Iron measured faster-whisper (int8, beam 5) on an 8-thread i7-10700 VM (PassMark 15,963). The dev laptop's i7-8665U scores 6,127, about 2.6x lower. A 15 W laptop also slows down under long loads, so the range used here is 2.6x to 3.5x slower. The work virtual desktop has 2 Ice Lake cores, so the estimate assumes roughly half of the dev laptop's speed (unverified).

| Step | Dev laptop (4 cores) | Work virtual desktop (2 cores) |
|---|---|---|
| Fast: small.en | ~1.5 to 2 h | ~3 to 4 h |
| Quality: large-v3-turbo | ~4.5 to 6 h | ~9 to 12 h |
| Speakers: Senko | ~5 to 10 min (estimate) | ~10 to 20 min (estimate) |
| Speakers: pyannote community-1 | ~1.5 to 2 h (estimate) | ~3 to 4 h (estimate) |

The chosen default is Quality plus pyannote. On the dev laptop, add the Quality row and the pyannote row.

**Memory:** small.en ~1.3 GB and turbo ~2.6-2.8 GB fit in the work virtual desktop's ~4 GB free. large-v3 (~7.4 GB) does not. Senko needs PyTorch loaded too; its memory use is unverified. pyannote loads PyTorch as well.

**Is the 2-core work virtual desktop viable?** For short clips on Fast, yes. For 2-hour meetings on Quality, no in practice. Plan work meetings for the January 2027 laptop, and use the work virtual desktop as a worst-case test.

<a id="risks"></a>

## 6. Key risks and decisions

These were the open points at the end of the research. Choices made on Dec 9, 2026 are marked **Decided** and written up in the [decision log](../DECISIONS.md).

1. **Quality setting is slow on the dev laptop.** A 2-hour meeting could take 4.5 to 6 hours of speech-to-text. Fine overnight, slow during the day. **Decided on December 9:** Quality is the default. Fast is available. **Later:** Fast (`small.en`) is the default. See [English only, and small.en is the default](../DECISIONS.md#english-small-en-default).
2. **Parakeet is more accurate on meetings and faster.** It is a second engine. **Decided:** Start with faster-whisper only. Parakeet can be tested later, as a plug-in, on a personal recording.
3. **Senko is a small project.** If maintenance stops, the plug-in slot is how we switch. **Decided:** pyannote (community-1) is the default. Senko is the optional fast plug-in. Nemotron stays a candidate.
4. **Hugging Face sign-up.** faster-whisper does not need one. Senko does not need one. pyannote does: a free account, and accepting the model license once. **Decided:** That is OK for the owner's own use. Check the pyannote license terms before sharing the app.
5. **Accuracy on your audio is unknown.** Published tests use public datasets. The real check is a 10-minute clip of a personal meeting, run on both settings. Keep the clip and its transcript out of this public repo. **Later:** a calibrated real-world English boardroom check chose `small.en`. See [English only, and small.en is the default](../DECISIONS.md#english-small-en-default).
6. **Output format.** **Decided:** plain text for the v0.1 proof of concept. Styled Word (`.docx`) is the next step. PDF and HTML later.
7. **Voice fingerprints are personal data.** Saving a fingerprint to suggest a name later means storing a measurement of someone's voice on the machine. **Decided:** Keep it local and deletable.

<a id="sources"></a>

## 7. Sources

- Open ASR Leaderboard data (WER incl. AMI, Earnings22): https://raw.githubusercontent.com/huggingface/open_asr_leaderboard/16743c6dabc69abcb8fd5bf529a95e3c6c16ac3c/scripts/data/en_shortform.csv
- Big Iron, Qwen3-ASR vs Whisper on a homelab CPU (faster-whisper int8 speed and RAM, i7-10700): https://www.bigiron.cc/guides/qwen3-asr-vs-whisper-on-a-homelab-measured
- OpenCaptions speech model benchmarks (4-vCPU Xeon, speed, RAM, Parakeet): https://docs.opencaptions.app/project/speech-model-benchmarks
- faster-whisper README (CPU benchmark, small model, i7-12700K): https://github.com/SYSTRAN/faster-whisper
- faster-whisper turbo benchmark issue #1030: https://github.com/SYSTRAN/faster-whisper/issues/1030
- whisper.cpp README (memory by model): https://github.com/ggml-org/whisper.cpp
- Older 4-core laptop test, whisper.cpp vs faster-whisper: https://www.logeshwaran.org/2026/10/run-whisper-locally.html
- distil-large-v3.5 model card: https://huggingface.co/distil-whisper/distil-large-v3.5
- sherpa-onnx Parakeet models: https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/nemo-transducer-models.html
- sherpa-onnx speaker diarization: https://k2-fsa.github.io/sherpa/onnx/speaker-diarization/models.html
- WhisperX README (pyannote community-1, HF token, CPU flag): https://github.com/m-bain/whisperX
- Vosk models: https://alphacephei.com/vosk/models
- Moonshine vs Whisper: https://moonshine-voice.readthedocs.io/en/latest/moonshine-vs-whisper/
- pyannote community-1 model card (license CC-BY-4.0, gated, benchmark vs 3.1): https://huggingface.co/pyannote/speaker-diarization-community-1
- pyannote output with speaker_embeddings: https://github.com/pyannote/pyannote-audio/blob/develop/src/pyannote/audio/pipelines/speaker_diarization.py
- Senko README, docs (speaker_centroids), Windows install, third-party licenses: https://github.com/narcotic-sh/senko
- memozero, six diarization models compared (Nov 28, 2026; CPU 4-core timings): https://memozero.io/en/blog/speaker-diarization-models-comparison/
- TypeWhisper diarization benchmark (AMI table mic, Windows): https://typewhisper.github.io/typewhisper-benchmark/?view=diarization
- NVIDIA Nemotron 3 Diarization: https://huggingface.co/nvidia/Nemotron-3-Diarization ; ONNX export: https://huggingface.co/onnx-community/Nemotron-3-Diarization-ONNX ; OpenMDW-1.1 license: https://openmdw.ai/license/1.1/
- PassMark: i7-8665U https://www.cpubenchmark.net/cpu.php?cpu=Intel+Core+i7-8665U+%40+1.90GHz&id=3434 ; i7-10700 https://www.cpubenchmark.net/cpu.php?cpu=Intel+Core+i7-10700+%40+2.90GHz&id=3747
