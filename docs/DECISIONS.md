# Decision log

Newest entries are at the top. Each entry records the date, what was decided, why, and where to read more.

The comparison that fed the engine choices is in [docs/research/stt-engines.md](research/stt-engines.md). Speeds there are estimates scaled from published benchmarks. They have not been timed on the owner's machines yet.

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

**Decision:** Quality is the default selection in the app. It is a choice on the page, and Fast is available too. On the dev laptop, Quality for a 2-hour meeting is an overnight-scale job (estimate 4.5 to 6 hours). Fast is an estimate of 1.5 to 2 hours.

**Why:** Quality is the better transcript, so it starts selected. Fast is there for when overnight is too long. These hours are speech-to-text estimates scaled from published benchmarks, not timings from the owner's machines. Senko would add only a few minutes on top. pyannote, the speaker default below, adds about another 1.5 to 2 hours on this laptop for a 2-hour meeting. The [capability check](#capability-check) is what will show a realistic estimate on each computer.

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
