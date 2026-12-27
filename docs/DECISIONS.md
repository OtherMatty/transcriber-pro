# Decision log

Newest entries are at the top. Each entry records the date, what was decided, why, and where to read more.

The comparison that fed the engine choices is in [docs/research/stt-engines.md](research/stt-engines.md). Speeds there are estimates scaled from published benchmarks. One Fast run has since been timed on the owner's laptop. See [Capability verdicts on the command line](#capability-verdicts). A later English boardroom check made `small.en` the default. See [English only, and small.en is the default](#english-small-en-default). A public AMI-SDM check then set the speech defaults. See [AMI-SDM benchmark and the speech defaults](#ami-sdm-defaults). A 15-run precision study then set GPU `auto` to `float32`. See [GPU auto precision is float32](#gpu-auto-float32) and [docs/benchmarks/2026-12-27-precision-study.md](benchmarks/2026-12-27-precision-study.md).

<a id="gpu-auto-float32"></a>

## 2026-12-27 — GPU auto precision is float32

**Decision:** `--precision auto` on a GPU now uses `float32`. CPU `auto` stays `int8`. Explicit `--precision float16` still works for anyone who wants the faster GPU setting. If a GPU cannot run `float32`, `auto` tries `float16`, then `int8_float16`.

**Why:** A 15-run interleaved study on two Windows laptops found GPU `float16` non-deterministic and dropping passages on a real-world recording. GPU `float32` was deterministic, with zero drops, on both that recording and the public AMI clip. The tradeoff is about 1.6–1.8 times slower than `float16` on the GPU, still about 1 minute for a 15m 44s recording. The standing negative-tradeoff rule is that no change may trade away accuracy. GPU `auto` therefore uses `float32`.

Meeting-A is a real-world 15m 44s multi-speaker meeting, recorded with a commercially available recorder mounted on an iPhone. The public clip is AMI Meeting Corpus `EN2002a`, first 4 minutes, 790 official reference words. On Laptop G, GPU `float32` was the only setting that was deterministic and drop-free on both clips. CPU `int8` was deterministic on the 4-core laptop. On the 16-core laptop it wrote two Meeting-A outputs. A lower WER hid a 14-word drop on 12 of 15 Laptop G CPU `int8` runs, so drop counting sits beside WER.

The owner judged the speech engine at MVP. The project moves on to features and the GUI. Speaker-label (diarization) accuracy has not yet been measured: every study run used `--no-speakers`. That is an open item.

**More:** Full method, hardware, tables, findings, limitations, and the PowerShell loop are in [docs/benchmarks/2026-12-27-precision-study.md](benchmarks/2026-12-27-precision-study.md). The speech defaults this study held fixed are [AMI-SDM benchmark and the speech defaults](#ami-sdm-defaults). GPU detection is [GPU speech needs the CUDA 12 runtime library, not only the driver](#cuda-runtime-check). The earlier GPU `auto` = `float16` choice is superseded here; see [Known terms are replacements only, and each machine can use its GPU](#terms-and-gpu).

<a id="cuda-runtime-check"></a>

## 2026-12-27 — GPU speech needs the CUDA 12 runtime library, not only the driver

**Decision:** `auto` and `capability` treat speech CUDA as available only when CTranslate2 can see an NVIDIA GPU and the CUDA 12 runtime library can actually be loaded (`cublas64_12.dll` on Windows, `libcublas.so.12` on Linux). `get_cuda_device_count()` alone is not enough. On Windows, before that check and before the speech model loads, the app registers `nvidia\cublas\bin`, `nvidia\cudnn\bin`, and `torch\lib` from the active environment's site-packages when those folders exist, so pip-installed CUDA libraries work without a system CUDA Toolkit. If a GPU is present but the runtime library is missing, `capability` says so, `auto` uses the CPU with `int8`, and `--device gpu` stops with a plain error.

**Why:** A Windows laptop with an NVIDIA GPU, CPU-only PyTorch, and no system CUDA Toolkit reported Speech CUDA as yes, then failed at the start of transcription because `cublas64_12.dll` could not be loaded. Checking the runtime library keeps `auto` from starting a GPU run that cannot finish.

**More:** [Known terms are replacements only, and each machine can use its GPU](#terms-and-gpu). GPU setup notes are in [docs/SETUP-WINDOWS.md](SETUP-WINDOWS.md).

<a id="ami-sdm-defaults"></a>

## 2026-12-26 — AMI-SDM benchmark and the speech defaults

**Decision:** Keep `small.en` as the default English model, and change the faster-whisper transcription defaults to a gentler voice-activity filter plus Whisper's previous-text conditioning:

- `vad_filter=True`
- `vad_parameters`: `threshold=0.25`, `min_speech_duration_ms=200`, `min_silence_duration_ms=500`, `speech_pad_ms=400`
- `condition_on_previous_text=True`
- `word_timestamps=True`
- `beam_size=5`

The earlier choice to turn previous-text conditioning off, and the stricter VAD threshold of `0.5`, are superseded here. The repetition filter that drops a stuck 1- to 3-word phrase stays in place.

**Standard public benchmark:** AMI Meeting Corpus (`CC BY 4.0`), meeting `EN2002a`, single distant tabletop microphone (`Array1-01` / AMI-SDM), first 4 minutes (`00:00:00–00:04:00`), 4 speakers, 790 official reference words. AMI-SDM is a hard distant-mic, overlapping-speech stress test with accented speakers. OpenAI's published Whisper `small.en` baseline on this kind of distant-mic audio is **38.0% WER** (greedy) to **42.5% WER** (beam search). Private recordings were not the ruler for this decision.

**Exact A/B numbers** (`faster-whisper 1.2.1`, `small.en`, CPU `int8`, `beam_size=5`):

- Prior defaults on Windows (`vad_filter=True`, threshold `0.5`, `condition_on_previous_text=False`, `word_timestamps=True`): **48.73% WER** (`422 ok / 90 sub / 278 del / 17 ins`, 8 dropped passages of 10+ words, cut off around `03:50`).
- Prior defaults on Linux x86_64: **49.49% WER** (`412 ok / 87 sub / 291 del / 13 ins`, 9 dropped passages, cut off around `03:50`).
- VAD off, previous text off: **44.43% WER** (`458 ok / 92 sub / 240 del / 19 ins`, 6 drops).
- VAD off, previous text on: **42.78% WER** (`471 ok / 96 sub / 223 del / 19 ins`, 6 drops).
- Gentler VAD (`0.25`, `speech_pad_ms=400`), previous text off: **49.11% WER** (`416 ok / 84 sub / 290 del / 14 ins`, 7 drops).
- **Selected default** — gentler VAD (`threshold=0.25`, `min_speech_duration_ms=200`, `min_silence_duration_ms=500`, `speech_pad_ms=400`), previous text on (`condition_on_previous_text=True`), `word_timestamps=True`: **39.11% WER** (`496 ok / 80 sub / 214 del / 15 ins`, 5 drops, recovered ending to `03:58`, +84 correct words vs prior defaults, zero repetition loops).
- Same as the selected default with `word_timestamps=False`: **42.03% WER** (worse, and introduced a repeated phrase).

**Challenges in determining the root cause:**

- Early testing relied on a subjective, hand-edited private transcript as the ruler, which made it difficult to distinguish genuine engine regressions from editing style differences or audio difficulty.
- Earlier `terms.txt` `hotwords` injection was distorting Whisper decoding (dropping passages and leaking prompt terms at the end of audio) and had to be isolated and removed first.
- Precision (`int8` vs `float32`) and `ctranslate2` minor versions (`4.9.3` vs `4.9.4`) had to be systematically ruled out, and minor cross-OS/thread-count wording differences had to be accounted for.
- Moving to a standard, unbiased public benchmark (AMI-SDM) finally proved that our own strict VAD threshold (`0.5`) combined with `condition_on_previous_text=False` was costing about 10 percentage points of WER.

**Why we are moving forward:** **39.11% WER** lands right at OpenAI's published `small.en` baseline (**38.0%–42.5%**) on this standard distant-mic metric.

**May need to revisit:** This was validated on one 4-minute public clip. `condition_on_previous_text=True` was originally turned off to guard against repetition loops on long noisy or silent recordings, so we should revisit if repetition loops appear on longer real-world recordings, or when we evaluate larger or newer models (such as `large-v3-turbo` on GPU).

**Standing negative-tradeoff rule:** Within `small.en`, we are now at the model's published ceiling, so further parameter tweaking alone risks negative tradeoffs. Disabling `word_timestamps` degraded WER to 42.03% and caused repeats. Disabling `condition_on_previous_text` cost about 10 points. Per the project standard of precision, reliability, and simplicity, never trading accuracy for speed, any future change that regresses accuracy on this standard benchmark is a negative tradeoff and will not be accepted. Meaningful accuracy gains beyond `small.en`'s ceiling will come from swapping in larger or newer models later.

**More:** [English only, and small.en is the default](#english-small-en-default). The earlier CPU runtime note is [CPU runtime settings for the first engine](#cpu-runtime). Hotwords were removed in [Known terms are replacements only, and each machine can use its GPU](#terms-and-gpu). A later 15-run precision study kept these VAD and decoding defaults and changed GPU `auto` from `float16` to `float32`. See [GPU auto precision is float32](#gpu-auto-float32) and [docs/benchmarks/2026-12-27-precision-study.md](benchmarks/2026-12-27-precision-study.md).

<a id="terms-and-gpu"></a>

## 2026-12-26 — Known terms are replacements only, and each machine can use its GPU

**Decision:** `terms.txt` is a list of post-run find-and-replace rules, `wrong -> right`. The speech engine is not given this list. faster-whisper is no longer passed `hotwords`, and no other `terms.txt` prompt or hint is sent to `model.transcribe(...)`. The starter file, the `terms` commands, and the docs no longer have a listen-for section. An older file may still have a line that is only a word, with no arrow. Those leftover lines are ignored and do not stop the run. Corrections still match a whole word or a whole phrase, and the note at the bottom of the transcript still lists each change.

`transcribe` accepts `--device auto|gpu|cpu` (default `auto`) and `--precision auto|float16|int8|float32` (default `auto`). The same optional lines can live in that machine's `config.txt`, for example `device = auto` and `precision = auto`. A command-line flag wins over the file. `auto` uses CUDA for speech when CTranslate2 can see a GPU. At the time of this entry, GPU `auto` used `float16`, falling back to `int8_float16` if needed. That GPU precision is superseded: GPU `auto` now uses `float32`. See [GPU auto precision is float32](#gpu-auto-float32). `--device gpu` on a machine without CUDA stops with a plain error. On the CPU, `auto` stays `int8`, and `float32` is full-precision CPU decoding. Speaker recognition uses CUDA when PyTorch can see a GPU. If speech can use the GPU but PyTorch is the CPU build, speakers stay on the CPU and the run prints one short line. `transcriber-pro capability` reports CPU cores, CUDA for speech (CTranslate2) and speakers (PyTorch), any `config.txt` override, and what `auto` will pick.

**Why:** Feeding the terms list to faster-whisper as hotwords, while each window started fresh, dropped multi-sentence passages on real room audio and wrote the hint list at the end of the transcript. A replacement after the run fixes the spelling without steering the model. The owner runs this app on more than one Windows machine, including CPU-only laptops and laptops with an NVIDIA GPU. `int8` also varies a little across CPU generations, so each machine needs to remember CPU or GPU, and int8 or float32, without a second settings file.

**More:** [Known terms](../README.md#known-terms). The earlier listen-for layout is in [Known terms stay in the user folder](#known-terms). That hotwords path is superseded here. CPU-only runtime is in [CPU runtime settings for the first engine](#cpu-runtime). GPU use is added here. The hardware floor is unchanged: the app still has to run on a CPU laptop with no graphics card.

<a id="english-small-en-default"></a>

## 2026-12-24 — English only, and small.en is the default

**Decision:** Transcriber Pro is English-only. The `--language` switch is gone, and so is the multi-language help text. Every run passes English to the speech engine. Voice-activity detection stays on by default. There is no `--no-vad` switch.

`small.en` (faster-whisper, English) is the default. `transcribe <file>` with no `--mode` uses Fast (`small.en`). `--mode fast` is the same choice. `--mode quality` still runs `large-v3-turbo` as an optional secondary model. It is not recommended for English-only CPU runs. The speech and speaker plug-in slots stay as they are, so a later model or engine can be added or swapped without a rebuild. This change adds no new dependency.

A 6-way calibrated real-world English boardroom check, scored as word error rate:

- `small.en` (Fast): **12.1% WER** (20 insertions). Winner on precision, reliability, and simplicity. About 484 MB download.
- `large-v3-turbo`: **16.0% WER**
- `distil-large-v3.5` (VAD on): **18.5% WER**
- `medium.en`: **21.0% WER** (228 deletions, worst drop rate)
- `distil-large-v3.5` (`--no-vad`): **21.1% WER**
- `parakeet-tdt-0.6b-v3` int8: **24.2% WER** (22.3% without fillers)

Test pull requests [#21](https://github.com/OtherMatty/transcriber-pro/pull/21) (`distil-large-v3.5`), [#22](https://github.com/OtherMatty/transcriber-pro/pull/22) (`parakeet-tdt-0.6b-v3`), and [#23](https://github.com/OtherMatty/transcriber-pro/pull/23) (`medium.en`) were evaluated and superseded without merging. The plug-in architecture keeps those models, and later ones, swappable.

**Why:** On this English boardroom audio, the smaller English model was more accurate than the larger models that were tried, and it is the smaller download and the shorter wait on a CPU laptop. Keeping voice-activity detection on beat turning it off. Dropping the language switch matches an English-only app.

**More:** [Swappable engines](#plug-in-slots). The earlier command-line default is in [Quality is the default](#default-mode). That default is superseded here. A future packaged app is a separate decision, [A future package ships with the Fast model](#packaged-fast-model). The command line now defaults to Fast as well.

<a id="known-terms"></a>

## 2026-12-16 — Known terms stay in the user folder

**Decision:** A known-terms list is a plain text file, one per Windows user, at `%APPDATA%\TranscriberPro\terms.txt`. That is the same roaming user folder as `config.txt`, under the user's profile, not the install folder and not this repo. On Linux and macOS it is `$XDG_CONFIG_HOME/transcriber-pro/terms.txt`, or `~/.config/transcriber-pro/terms.txt`. `TRANSCRIBER_PRO_TERMS` or `--terms-file` points at a different file. Tests use that, so they never touch the real user folder. A later packaged app still uses this AppData path. The terms file is not part of the package and is not placed next to the program.

The app creates the file only when it is missing (`terms path` and `terms add`). It does not ship a terms file, and it never replaces an existing file with a starter. Reinstalling or updating the code does not overwrite or delete the list. The layout version is the line `format: 1`. A higher number is refused and the file is left untouched, so a later version can migrate it instead of breaking it. Blank lines and lines that start with `#` are ignored. A word on its own is one to listen for. A line `wrong -> right` is a correction. The commands are `transcriber-pro terms path`, `terms list`, `terms add ACMEX`, `terms add Max ACMEX`, and `terms remove Max`. The arrow stays in the file. In PowerShell, `>` would redirect output, so the command takes two words instead of an arrow.

Listening uses faster-whisper's `hotwords` argument, not `initial_prompt`. This app already turns off carrying the previous sentence forward, and in that mode faster-whisper puts hotwords on every window. `initial_prompt` reaches only the first window, and passing both stacks them, so only hotwords are sent. The hint is the spelling we want: the plain words, and the right-hand side of each correction. Mishearings are not hints. The hint stops at the first 40 words or 200 characters, whichever comes first, and it never slices a word. faster-whisper would otherwise cut the list at about 223 tokens, in the middle of a word. A long hint list can also make the model write a term that was not said. Every correction still runs after the lines are built. The match is a whole word or a whole phrase, case does not matter when finding it, and the replacement is the spelling in the file. Longer phrases are tried first. One pass, so a replacement is not corrected again. The header, the recording's file name, and the speaker labels are not part of the pass. The transcript uses the right spelling, and a short "Known terms" note at the bottom lists each change. That note is the stand-in for a later on-screen suggestion.

The list is a local text file and a text replace. Nothing about it uses the network.

**Why:** Names and short forms are the words the model gets wrong, and the list is personal. It has to survive an update, stay off this public repo, and be editable in Notepad. A correction that is not a whole word would change ordinary words such as Maximum or climax. The note at the bottom means a change is not silent while there is no page yet.

**More:** [Issue #17](https://github.com/OtherMatty/transcriber-pro/issues/17). The commands and the file layout are in [README.md](../README.md#known-terms). A packaged app's model choice is a separate decision, [A future package ships with the Fast model](#packaged-fast-model).

<a id="packaged-fast-model"></a>

## 2026-12-16 — A future package ships with the Fast model

**Decision:** A future packaged app ships with the small Fast model (`small.en`) included. Quality (`large-v3-turbo`), and any other model that is not in the package, downloads the first time the user needs it. That includes the speaker model when it is not bundled. Matty is fine with that first download. In that packaged app, the default mode is the highest-quality model that is installed. A fresh install ships only Fast, so it starts on Fast. Once a higher-quality model is downloaded, that becomes the default. If more than one model is installed, the user can change the default. The app stays a Python package for now. The command-line default is now Fast (`small.en`). See [English only, and small.en is the default](#english-small-en-default).

**Why:** Fast is about 484 MB. Quality is about 1.6 GB, so the package stays smaller with Fast inside and Quality fetched later. The best model already on the computer is the one that starts selected, so a fresh install can run without waiting for a download. After Quality is on the machine, it is the default again.

**More:** The measured sizes are in [docs/SETUP-WINDOWS.md](SETUP-WINDOWS.md). Today's command-line default is in [English only, and small.en is the default](#english-small-en-default). The current install is in [Python 3.12.10 and how the app is installed](#python-packaging).

<a id="rename-speakers"></a>

## 2026-12-16 — Rename speakers on the command line

**Decision:** `transcriber-pro rename <transcript.txt> --name "Speaker 1=Alex"` rewrites a saved transcript. Repeat `--name` for each speaker. The file is updated in place, or written to the file or folder given with `--out`. Speaker 1 stays whoever spoke first. The command changes that label on the Speakers line and on each line for that speaker. It does not run the models and does not use the network. A page for typing the names is still later.

**Why:** There is no page yet. On the first laptop test the labels were renamed with find-and-replace in the text file. The saved file shows the label, not the engine id, so the command renames that label where it is used as a speaker. Spoken words that happen to contain the old label are left as they are. The user reads the file first, because that is how they tell who Speaker 1 is.

**More:** [Issue #6](https://github.com/OtherMatty/transcriber-pro/issues/6). The earlier entry is [How a line gets its speaker](#speaker-line-matching).

<a id="capability-merged"></a>

## 2026-12-15 — Capability check merged

**Decision:** Matty merged [pull request #16](https://github.com/OtherMatty/transcriber-pro/pull/16) on December 15, 2026 (merge commit a8947b7). That closed [issue #11](https://github.com/OtherMatty/transcriber-pro/issues/11). The command-line capability check is in.

**Why:** The check is how v0.1 tells the user what this computer can run. Merging it finishes that issue. The page that greys out a mode is still later. It will use these same verdicts.

**More:** [Capability verdicts on the command line](#capability-verdicts).

<a id="capability-verdicts"></a>

## 2026-12-14 — Capability verdicts on the command line

**Decision:** `transcriber-pro capability` prints a verdict for Quality and for Fast: OK, slow, or won't fit, plus a rough time for a 5-minute recording. `transcribe` checks that verdict before it loads a model. A mode that will not fit stops, with a plain reason and a suggestion to try Fast. `--force` overrides the stop. A slow verdict prints one warning and continues. Greying out buttons waits for the GUI, which will use these same verdicts. Approved by Matty.

**Why:** v0.1 does not have a page yet. A guard on the command is the check that can exist now. The time is a straight scale from one measured Fast run: 2:46 for a 5:44 recording on the 8-logical, 4-core, 32 GB laptop, no NVIDIA graphics card, including speaker recognition. Quality was not timed. It is shown as roughly 3 to 5 times Fast, and the report says that is an estimate. An NVIDIA card does not change the time, because this version stays on the CPU.

**More:** [Issue #11](https://github.com/OtherMatty/transcriber-pro/issues/11). The constants are in `transcriber_pro/capability.py`.

<a id="windows-retest"></a>

## 2026-12-14 — Retest passed, and the prototype is in

**Decision:** The command-line prototype for issue #5 is complete. Matty merged [pull request #14](https://github.com/OtherMatty/transcriber-pro/pull/14) (merge commit b46d1f6). Quality stayed the recommended default at the time. The later English default is [English only, and small.en is the default](#english-small-en-default).

**Why:** The four fixes were retested the same day on the owner's Windows 11 laptop, New-Sky, against a 5 minute 44 second recording with two speakers. Quality and Fast both ran. The m4a did not crash speaker recognition. The repeated phrase at the end of the speech did not come back. Every line had a speaker label. Fast started a new line when the speaker changed. Quality was clearly the more accurate transcript.

**More:** The earlier entry, [First Windows laptop test, and four fixes](#first-windows-test), is the first run and the fixes. Renaming speakers, the page, and the full capability check are still open. See [docs/ROADMAP.md](ROADMAP.md).

<a id="first-windows-test"></a>

## 2026-12-14 — First Windows laptop test, and four fixes

**Decision:** Quality stayed the recommended default at the time. The later English default is [English only, and small.en is the default](#english-small-en-default). The first test on the owner's Windows 11 laptop passed: install, help, the capability command, Fast, and Quality. Four problems from that test are fixed. An m4a is decoded to 16 kHz mono in memory before speaker recognition, instead of handing the file path to pyannote. Both modes turn off carrying the previous sentence forward, keep voice-activity detection on, and drop a segment that is the same 1- to 3-word phrase repeated more than four times. A word that overlaps no speaker turn gets the nearest speaker. Words are timed, and a speaker change starts a new line. A settings file that is only a token starting with `hf_` is accepted. The recommended line is still `hf_token=hf_...`.

**Why:** The laptop is the machine this app is for. Quality looked like the better transcript on that first run, so it stayed the default the user saw at the time. The m4a failure was a short read inside pyannote (477888 samples instead of 480000 for a 10 second chunk). A finished 16 kHz buffer does not have that gap. The repeated phrase was written after the real speech had ended. A short "Yep." landed in a gap and had no label. Fast's long segments hid a speaker change in the middle of a line. The token file was easy to save as the bare token, with no `hf_token=` in front.

**More:** [docs/SETUP-WINDOWS.md](SETUP-WINDOWS.md). Naming speakers in the app is still later. On this test the owner renamed Speaker 1 and Speaker 2 with a find-and-replace in the text file. That idea is in [docs/ROADMAP.md](ROADMAP.md).

<a id="build-order"></a>

## 2026-12-13 — Build order for the first code

**Decision:** Build the frame first, then prove one file end to end on Fast, then make sure Quality works. Quality was the default the user saw at the time. Fast was the switch. The later English default is [English only, and small.en is the default](#english-small-en-default). The frame is two plug-in slots (speech-to-text, then speaker recognition), and the model size is a setting. The capability check from issue #11 is a hook in this prototype: the app can read CPU count, memory, and whether an NVIDIA graphics card is present, and the transcribe path calls `check_mode_fits` so a later version can estimate time and grey out a mode. This prototype does not estimate time and does not block a mode. Senko and NVIDIA Parakeet are named as later plug-ins and are not built.

**Why:** The owner's method is the one he used on cars: get it running and safe before adding power, on a chassis that can take the later torque. Fast (small.en, CPU, int8) is the safe first proof, on a short clip. Quality (large-v3-turbo) was the setting he wanted selected at the time, so it was wired and remained the default then. large-v3 stays out.

**More:** [Issue #5](https://github.com/OtherMatty/transcriber-pro/issues/5). The slots were already decided in [Swappable engines](#plug-in-slots). The check that is not built yet is [issue #11](https://github.com/OtherMatty/transcriber-pro/issues/11). Setup and the manual check are in [docs/SETUP-WINDOWS.md](SETUP-WINDOWS.md) and [docs/MANUAL-TEST.md](MANUAL-TEST.md).

<a id="speaker-line-matching"></a>

## 2026-12-13 — How a line gets its speaker

**Decision:** Speech-to-text runs first. That model is released from memory. Then speaker recognition runs. Each transcript segment is labeled with the speaker turn that overlaps it the most. Ties keep the earlier turn. The turns come from pyannote's exclusive timeline, which has one speaker at a time. Word-by-word timestamps are not used yet. Speaker 1 is whoever speaks first, then Speaker 2, and so on. Each label keeps the engine's own id behind it, so a later rename changes the words in the file and leaves the id alone.

**Why:** The research already said to run the steps one after the other, so a small computer does not hold both models at once, and to match timestamps to the "who spoke when" timeline. Exclusive turns were built for lining up with a transcript. Segment labels are enough for this prototype. If a segment lumps two people together, word timestamps can be a later change. Numbering by first appearance matches how a person reads a meeting. Renaming is a later issue. The id is what makes that rename possible without losing track of the voice.

**More:** [Architecture for the speed/quality toggle](research/stt-engines.md#architecture). The text file shows the label only, not the engine id.

<a id="cpu-runtime"></a>

## 2026-12-13 — CPU runtime settings for the first engine

**Decision:** faster-whisper runs on the CPU with int8, beam size 5, and voice-activity detection on, so silence is skipped. The thread count is the number of logical processors (8 on the dev laptop). One recording at a time. This prototype always uses the CPU, even if an NVIDIA card is present later. Intel UHD 620 is not used.

**Why:** CPU and int8 were already chosen. Beam size 5 is the setting behind the published speed estimates. Skipping silence makes a meeting with pauses finish sooner. Using every logical processor matches the 8-thread shape of the dev laptop. A graphics card is not part of this prototype. The dev laptop does not have one the models can use.

**More:** [Speech-to-text engine](#speech-to-text) and [Processing time](research/stt-engines.md#processing-time).

<a id="no-phone-home"></a>

## 2026-12-13 — Speaker labels, and no phone-home

**Decision:** Speaker recognition runs only when a Hugging Face token is available, unless the user passes `--no-speakers`. If there is no token, the app transcribes the words, skips speakers, and prints where to read the setup steps. If the user passes `--speakers` and there is no token, the app stops before the long job. If the words succeed and speaker recognition then fails, the words are still saved. pyannote's telemetry is turned off before that library is imported (`PYANNOTE_METRICS_ENABLED=0`). It is on by default in the library and would send anonymous usage metrics to pyannote. Hugging Face's download telemetry is turned off too. The app never calls the pyannoteAI cloud client, even though installing pyannote.audio also installs that client. A second run can be forced offline with `--offline`.

**Why:** The token and the model terms are a one-time step the owner accepted for his own use. A missing token should not block the transcript. A long speech job should not be thrown away because the speaker step failed. Telemetry and the cloud client would send information off the machine. Recordings may contain personal or health information. The app does not do that.

**More:** [Speaker recognition](#speaker-recognition). pyannote documents the telemetry switch in its readme. The model license is still CC-BY-4.0 and gated. Sharing the app with anyone else is still a separate check.

<a id="cli-prototype"></a>

## 2026-12-13 — Command line first

**Decision:** This prototype is a command, `transcriber-pro transcribe <file>`. Quality was the default at the time. Fast was `--mode fast`. The later English default is [English only, and small.en is the default](#english-small-en-default). The text file is written next to the recording, or to the file or folder given with `--out`. The file records the recording's name, not the full folder path. The local browser-style page is still the plan for v0.1. It is not in this change.

**Why:** The page needs the engines to work first. A command is enough to prove one file becomes a transcript, and the same engine slots can sit behind the page later. Leaving the full folder path out of the text file means a copy of the transcript does not include the user folder name. Issue #9 is unchanged: the page is still the shape of v0.1.

**More:** [App shape for v0.1](#app-shape). [Issue #9](https://github.com/OtherMatty/transcriber-pro/issues/9). [Issue #12](https://github.com/OtherMatty/transcriber-pro/issues/12) is the text file. [Issue #5](https://github.com/OtherMatty/transcriber-pro/issues/5) is this prototype.

<a id="config-location"></a>

## 2026-12-13 — Where settings and models live

**Decision:** The Hugging Face token lives outside the repo. On Windows it is `%APPDATA%\TranscriberPro\config.txt` (one line, `hf_token=...`). On Linux and macOS it is `~/.config/transcriber-pro/config.txt`, or `$XDG_CONFIG_HOME/transcriber-pro/config.txt` when that variable is set. A real `HF_TOKEN` or `HUGGING_FACE_HUB_TOKEN` environment variable wins over the file. A placeholder such as `hf_paste_your_token_here` is ignored. Models download to `%LOCALAPPDATA%\TranscriberPro\models` on Windows, and to `~/.cache/transcriber-pro/models` on Linux and macOS (or under `$XDG_CACHE_HOME`). `TRANSCRIBER_PRO_CACHE` can point somewhere else. Nothing in those folders is committed.

**Why:** A token in the repo would be public. A known folder means a person can find the models and can tell that a second run did not download them again. The environment variable is the usual Hugging Face name, so a token that is already set still works. The app uses its own model folder, not a shared cache from some other program, so the setup guide can point at one place.

**More:** [docs/SETUP-WINDOWS.md](SETUP-WINDOWS.md). Privacy rules in [README.md](../README.md#privacy-rules).

<a id="python-packaging"></a>

## 2026-12-13 — Python 3.12.10 and how the app is installed

**Decision:** The app is a Python package installed with pip into a virtual environment. The Windows guide uses Python 3.12.10, the last 3.12 release that still has a Windows installer (`python-3.12.10-amd64.exe` from python.org). The package accepts Python 3.11 and 3.12 only. The command is `transcriber-pro`. On Windows, install the CPU build of PyTorch before the rest of the app, from the CPU wheel index, so this laptop does not download an NVIDIA build it cannot use.

**Why:** pyannote.audio 4.1 needs Python 3.11 or newer. The PyTorch wheels that speaker recognition needs are known on 3.12. Newer Python releases (3.13 and above, including whatever the python.org homepage button offers) can fail to find a matching wheel. 3.12.10 is the installer a person can click. Later 3.12 releases are source-only and have no Windows installer. A virtual environment keeps this app's libraries off the rest of the computer. The CPU wheel index avoids a multi-gigabyte NVIDIA download on a machine with Intel UHD 620 only.

The current faster-whisper release on PyPI (1.2.1) passes `metadata_errors` to PyAV, and PyAV 19 removed that argument. A fresh install would fail on the first recording. The app drops that argument when PyAV is 19 or newer, in this process only. It does not fork faster-whisper. When a faster-whisper release includes the upstream fix, the workaround can go.

**More:** [docs/SETUP-WINDOWS.md](SETUP-WINDOWS.md). Speech-to-text still needs no account. Speaker recognition adds PyTorch, which is BSD-licensed.

<a id="test-machines"></a>

## 2026-12-09 — Where we build and test

**Decision:** Build and test on the owner's personal Windows laptop first. That laptop is a 4-core Intel Core i7-8665U with 32 GB of RAM and integrated graphics only (no graphics card the models can use). Windows comes first. Later targets are a newer work laptop (January 2027) and possibly a 2-core work virtual desktop, for short clips.

**Why:** The personal laptop is the machine available now, and it matches the kind of computer the app has to work on. The work virtual desktop has only 2 cores, so it is a worst-case check for short clips, not the place to run a long meeting on the Quality setting. Work meetings wait for the newer laptop.

**More:** [Hardware this is planned for](research/stt-engines.md#hardware) in the research note.

<a id="hardware-floor"></a>

## 2026-12-09 — Hardware floor

**Decision:** The app must run on a 4-core laptop CPU with 8 to 16 GB of RAM and no graphics card.

**Why:** Transcription has to be useful on an ordinary laptop. A model that needs a graphics card, or that needs more memory than this floor, is not a fit for v0.1. The dev laptop has 32 GB, which is more comfortable than the floor. The floor is the machine we still have to support.

**More:** [Hardware this is planned for](research/stt-engines.md#hardware) and the memory notes in [section 5](research/stt-engines.md#processing-time).

<a id="plug-in-slots"></a>

## 2026-12-09 — Swappable engines ("Lego" slots)

**Decision:** Speech-to-text and speaker recognition each sit behind a plug-in slot. A model or engine can change without a rebuild. Speed versus quality is a setting that picks the model size.

**Why:** The first pair of engines does not have to be the last pair. Parakeet, Senko, or another speaker model can be added later as a new plug-in. The Fast and Quality choices are two model names passed to the same speech-to-text engine, so that toggle is a setting.

**More:** [Architecture for the speed/quality toggle](research/stt-engines.md#architecture).

<a id="speech-to-text"></a>

## 2026-12-09 — Speech-to-text engine

**Decision:** Use faster-whisper. It is MIT-licensed, runs on the CPU with int8 compression, and needs no account. Quality uses Whisper large-v3-turbo. Fast uses Whisper small.en. Skip Whisper large-v3: it is slower, uses about three times the memory, and one published test saw it write words that were not spoken. NVIDIA Parakeet v3, through sherpa-onnx, is a candidate second engine later.

**Why:** faster-whisper runs offline on the hardware floor, and the two speeds share one library. large-v3 costs a lot of time and memory for a small accuracy gain. Parakeet scored better on meeting audio in published tests and is faster, but it is a second engine. It waits until the first engine works. Then it can be tried on a personal recording.

**More:** [Issue #3](https://github.com/OtherMatty/transcriber-pro/issues/3) and the [speech-to-text comparison](research/stt-engines.md#speech-to-text).

<a id="default-mode"></a>

## 2026-12-09 — Quality is the default

**Decision:** Quality was the default selection in the app. It is a choice on the page, and Fast is available too. On the dev laptop, Quality for a 2-hour meeting is an overnight-scale job (estimate 4.5 to 6 hours). Fast is an estimate of 1.5 to 2 hours. This default is superseded. The command line now defaults to Fast (`small.en`). See [English only, and small.en is the default](#english-small-en-default).

**Why:** Quality was treated as the better transcript, so it started selected. Fast was there for when overnight is too long. These hours are speech-to-text estimates scaled from published benchmarks, not timings from the owner's machines. Senko would add only a few minutes on top. pyannote, the speaker default below, adds about another 1.5 to 2 hours on this laptop for a 2-hour meeting. The [capability check](#capability-check) is what will show a realistic estimate on each computer.

**More:** [Processing time](research/stt-engines.md#processing-time).

<a id="speaker-recognition"></a>

## 2026-12-09 — Speaker recognition

**Decision:** pyannote (community-1) is the default. It is slower on a CPU (about 49 minutes per hour of audio) and it is gated: a free Hugging Face account and a one-time license acceptance. The owner is OK with that for his own use. Senko is an optional fast plug-in. Senko is MIT-licensed, takes about 2.6 minutes per hour, needs no account, and returns a voice fingerprint for each speaker. NVIDIA Nemotron 3 Diarization is another candidate. Check the pyannote model license terms before sharing the app with anyone else.

**Why:** The research first suggested Senko, because it is faster, needs no account, and scored well in one comparison. pyannote is the default instead because it is the most popular option and the best documented. The extra time and the Hugging Face step are accepted. The plug-in slot keeps Senko available, and leaves room for Nemotron, if pyannote mislabels speakers or is too slow. Sharing the app is a separate step from using it: read the pyannote license (CC-BY-4.0, gated) before anyone else gets a copy.

**More:** [Issue #4](https://github.com/OtherMatty/transcriber-pro/issues/4) and the [speaker-recognition comparison](research/stt-engines.md#speaker-recognition).

<a id="app-shape"></a>

## 2026-12-09 — App shape for v0.1

**Decision:** v0.1 is a local browser-style page: Apple-like and intuitive, needing little instruction. Full desktop app conventions come later, if the app grows.

**Why:** A page that runs only on this computer is enough to prove a recording can become a transcript. It stays offline. Menus, installers, and other desktop-app conventions can wait until there is something worth wrapping.

**More:** [Issue #9](https://github.com/OtherMatty/transcriber-pro/issues/9).

<a id="plain-text-output"></a>

## 2026-12-09 — v0.1 saves a plain text file

**Decision:** v0.1 saves a plain text file, in a folder the user chooses. A styled Word file (`.docx`) is the next step, using the open-source [python-docx](https://github.com/python-openxml/python-docx) library. PDF and HTML come after that.

**Why:** A text file is the smallest proof that the transcript works. Word styling is real work, and it should not block the first transcript. The user still picks the folder. That folder may be a synced cloud folder. Transcriber Pro itself still does not upload anything.

**More:** [Issue #12](https://github.com/OtherMatty/transcriber-pro/issues/12) is the text file. [Issue #7](https://github.com/OtherMatty/transcriber-pro/issues/7) is the Word file, and it is no longer part of v0.1. The order is in [docs/ROADMAP.md](ROADMAP.md).

<a id="capability-check"></a>

## 2026-12-09 — Capability check on first launch

**Decision:** v0.1 includes a capability check. On first launch, detect CPU cores, RAM, free memory, and whether there is a graphics card. Show the modes that are available, with a realistic time estimate for this machine. Grey out any model that will not fit. Refine the estimates from real runs over time.

**Why:** Quality and Fast take very different amounts of time, and the time depends on the computer. The check tells the truth before a long job starts, and it hides a model that will not fit in free memory. Published estimates are the starting point. After a real run on this machine, the estimate can get closer.

**More:** [Issue #11](https://github.com/OtherMatty/transcriber-pro/issues/11).

<a id="voice-fingerprints"></a>

## 2026-12-09 — Voice fingerprints stay local

**Decision:** Saved voice fingerprints, used later to suggest a speaker's name, are personal data. Keep them on the machine, and make them deletable.

**Why:** A fingerprint is a measurement of someone's voice. It is for the later "suggest a name" feature, not for v0.1. It stays on the computer, the user can delete it, and it never goes into this public repository.

**More:** [Speaker recognition](#speaker-recognition) above, and the privacy rules in [README.md](../README.md#privacy-rules).

<a id="branding"></a>

## 2026-12-08 — Branding

**Decision:** Public repos use the plain words Magic Wand, with no trademark symbol after the name.

**Why:** This was settled before the engine research. The credit line stays exactly: Created by Matty (OtherMatty) - a Magic Wand project.

**More:** The credit line at the bottom of [README.md](../README.md).
