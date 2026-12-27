# Roadmap

Status: a command-line prototype can transcribe one English file with `small.en` by default, rename Speaker 1 and Speaker 2 in the saved text file, and say whether Fast and Quality will run on this computer. The browser page is not built yet. Check an item off when it is done.

Versions ship in order. v0.2 waits until v0.1 is done, and the same for the later versions.

What was chosen, and why, is in [docs/DECISIONS.md](DECISIONS.md). The engine comparison is in [docs/research/stt-engines.md](research/stt-engines.md).

Styled Word export has moved out of v0.1. It is the next step, v0.2. Speaker naming, nicer output, and summaries each moved down by one version.

## v0.1 — First transcript

Drop in one recording. Get a transcript with Speaker 1 / Speaker 2 that can be renamed, saved as a plain text file, fully offline.

**Fast** is the default (Whisper `small.en`, English). **Quality** uses Whisper `large-v3-turbo` and is optional: `--mode quality`. Both run through faster-whisper. `--device auto` uses an NVIDIA GPU when CUDA is available, and otherwise the CPU. Transcription is English only. Speakers use pyannote (community-1). The command line picks the mode with `--mode`. A page with a toggle is later.

`transcriber-pro capability` prints a verdict for each mode (OK, slow, or won't fit) and a rough time for a 5-minute recording. `transcribe` stops when a mode will not fit, unless `--force` is set. A slow verdict prints a warning and continues. The later GUI greys out a mode from these same verdicts.

- [x] Pick a speech-to-text engine that runs on the machine, with no upload. Chosen: faster-whisper. See the [decision log](DECISIONS.md#speech-to-text).
- [x] Pick a speaker-recognition package. Chosen: pyannote (community-1). See the [decision log](DECISIONS.md#speaker-recognition).
- [ ] Check the pyannote model license before anyone else uses the app
- [x] Transcribe one recording to text with no network call (command-line prototype, [issue #5](https://github.com/OtherMatty/transcriber-pro/issues/5))
- [x] Label speakers as Speaker 1, Speaker 2, and so on, and let the user rename them. The command writes Speaker 1, Speaker 2 when a token is set. `transcriber-pro rename` changes those labels in the saved text file. See [issue #6](https://github.com/OtherMatty/transcriber-pro/issues/6).
- [x] Offer Fast (default, `small.en`) and optional Quality (`large-v3-turbo`) as a setting, with no rebuild to switch
- [x] On the command line, detect CPU cores, RAM, free memory, and whether there is an NVIDIA graphics card. Show Fast and Quality with a verdict and a rough time for a 5-minute recording. Stop a mode that will not fit unless `--force` is set. The GUI will grey out from the same verdicts. See [issue #11](https://github.com/OtherMatty/transcriber-pro/issues/11).
- [x] Save the transcript as a plain text file in a folder the user picks (`--out`, or next to the recording). See [issue #12](https://github.com/OtherMatty/transcriber-pro/issues/12).

**Done when:** one recording goes in, and a plain text transcript comes out, with speakers that can be renamed, fully offline. `transcriber-pro capability` shows which modes this computer can run, and about how long a 5-minute recording will take. `transcribe` will not start a mode that will not fit.

## v0.2 — Styled Word file

The next step after the plain text proof of concept. The library is open-source python-docx. [Issue #7](https://github.com/OtherMatty/transcriber-pro/issues/7) tracks this export.

- [ ] Save the same transcript as a styled Word file (`.docx`)
- [ ] Keep the file clear and readable: speakers, headings, and spacing
- [ ] Write the file on the machine, in a folder the user picks
- [ ] Settle how styled that first Word file should be (still an open question)

**Done when:** the transcript can be saved as a styled Word file on the machine, in a folder the user chooses.

## v0.3 — Speaker naming + metadata fields

Name suggestions can use a saved voice fingerprint. Fingerprints stay on the machine, and the user can delete them.

- [ ] Remember a speaker name after it is set once
- [ ] Suggest those names on a later recording
- [ ] Let the user override any suggestion
- [ ] Let the user delete a saved voice fingerprint
- [ ] Store Location, Description, and Date/Time on each recording
- [ ] Show those fields with the saved transcript

**Done when:** speakers can be named once, later recordings can suggest those names, the user can override a suggestion or delete a saved fingerprint, and Location, Description, and Date/Time are saved with the recording.

## v0.4 — Nicer output

PDF and HTML, and a polish pass on the Word file. The v0.2 Word file only has to be clear and readable. This version polishes it and adds the other formats.

- [ ] Tighten the Word styling (clear speakers, headings, and spacing)
- [ ] Export the same transcript as PDF
- [ ] Export the same transcript as HTML
- [ ] Write every export on the machine, in a folder the user picks

**Done when:** the same transcript can be saved as a polished Word file, a PDF, and an HTML file, all on the machine.

## v0.5 — Summaries

- [ ] Write a short summary of a transcript on the machine
- [ ] Put the summary with the saved transcript
- [ ] Let the user edit or remove the summary before saving

**Done when:** the app can add a short summary on the machine, and the user can edit or remove it before saving.

## Future ideas

The command line is the prototype. These wait until that backend is dialed in.

- [ ] A lightweight GUI, built after the backend is dialed in. Whimsical, and still professional. The look is a retro old operating system, or a game console. It stays on this computer.
- [ ] Let the user name speakers on the page. `transcriber-pro rename` already changes Speaker 1 and Speaker 2 in a saved text file. On the first Windows laptop test those labels were renamed with a manual find-and-replace.
- [ ] At a speaker change, the first word of the new speaker's sentence sometimes stays on the previous speaker's line. Two shapes from the retest: "I" left behind, then "think I have...", and "And" left behind, then "she was...". Likely a small tweak to how a word is matched to the speaker turn at the boundary.

## Later

Not a numbered version yet. These use the plug-in slots, so they can be added without a rebuild.

- [ ] Optional fast speaker plug-in: Senko (MIT, no account, returns voice fingerprints)
- [ ] Candidate second speech-to-text engine: NVIDIA Parakeet v3 through sherpa-onnx
- [ ] Another speaker candidate, if we need it: NVIDIA Nemotron 3 Diarization
