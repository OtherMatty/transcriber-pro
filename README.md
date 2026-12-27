# Transcriber Pro

A fully local, offline desktop app that turns a recording into a transcript on your own computer. Nothing is uploaded, there is no subscription, and there is no monthly minute cap.

**Status: command-line prototype.** One local file can become a text transcript on your computer. The browser page is not built yet, and there is no installer yet. Windows setup, written for a first install: [docs/SETUP-WINDOWS.md](docs/SETUP-WINDOWS.md).

## What it can do

- Transcribe English recordings on this computer, fully offline after the first model download. The default model is `small.en`. `--mode quality` can still run `large-v3-turbo` if you ask for it. That larger model is optional, and it is not recommended for English CPU runs.
- Separate speakers as Speaker 1, Speaker 2, and so on, when a Hugging Face token is set. `transcriber-pro rename` changes those labels in the saved text file.
- Keep a known-terms list of find-and-replace corrections, so a misheard name can be fixed in the saved text.
- Write the transcript next to the recording, or to a file or folder you choose with `--out`.
- Check this computer with `transcriber-pro capability`: CPU, memory, NVIDIA/CUDA for speech and speakers, and whether Fast and Quality will fit, with a rough time for a 5-minute recording.
- Run speech on the CPU or on an NVIDIA GPU. `--device auto` is the default. `--precision auto` is int8 on the CPU and float32 on the GPU. `--precision` can still pick int8, float16, or float32. Each machine can remember its choice in `config.txt`.
- Run again with `--offline` once the models are already on the computer.

## Why

1. A useful private transcription tool.
2. Learn Grok Build and GitHub hands-on.
3. A visible build record.

## Who it's for

Matty first, then his IT team, family, and friends. This is not a commercial product.

## Hardware

Must run on a 4-core laptop CPU with 8 to 16 GB of RAM and no graphics card. Windows comes first. An NVIDIA GPU is optional: when CUDA is available, `auto` uses it. See [docs/DECISIONS.md](docs/DECISIONS.md#hardware-floor).

## Must-haves

- High-quality speech-to-text that runs offline on the user's machine.
- Speaker recognition (telling speakers apart). Speakers show up as Speaker 1, Speaker 2, and so on, and those labels can be renamed.
- A speaker can be named once. On a later recording the app can suggest that name, and the user can override the suggestion.
- Each recording has Location, Description, and Date/Time fields.
- Output that is nicer than Markdown. The first proof of concept saves a plain text file. A styled Word file (`.docx`) is the next step. PDF and HTML come later.
- Summaries come later.
- Recordings never leave the machine as part of the app. No uploads and no online service.
- The user picks the save folder. That folder can be a synced cloud folder (for example OneDrive). The sync program may then upload the copy. Transcriber Pro itself still does not upload anything.

## Not now

Out of scope for v0.1, the first milestone:

- A styled Word file (`.docx`). That is the next milestone, v0.2.
- Remembering speaker names across recordings, and suggesting them later. Saved voice fingerprints, if we add them, stay on the machine and can be deleted.
- Location, Description, and Date/Time fields
- PDF and HTML export
- Summaries
- Optional plug-ins: Senko for faster speaker recognition, and NVIDIA Parakeet v3 as a second speech-to-text engine
- Accounts, billing, or an online service
- Shipping this as a product for the general public

Those items stay on the roadmap. They are not part of the first transcript.

## Milestone v0.1 — First transcript

Drop in one recording and get back a transcript with Speaker 1 / Speaker 2 that can be renamed, saved as a plain text file, fully offline. Fast (`small.en`) is the default. Quality (`large-v3-turbo`) is optional: `--mode quality`.

A command-line prototype covers English transcription, the Fast / Quality switch, the plain text file, speaker renaming, and a capability check. Speaker labels are written when a Hugging Face token is set. `transcriber-pro rename` changes those labels in the saved text file. The browser page is still open. See [docs/ROADMAP.md](docs/ROADMAP.md).

**Done when:**

- One recording can be transcribed on the machine with no network call.
- The transcript labels speakers as Speaker 1, Speaker 2, and so on.
- Those labels can be renamed before saving.
- Fast (`small.en`) is the default. Quality (`large-v3-turbo`) stays available as `--mode quality`.
- The result saves as a plain text file in a folder the user chooses.
- `transcriber-pro capability` shows CPU cores, RAM, free memory, whether an NVIDIA graphics card is present, whether CUDA is available for speech and for speakers, any `config.txt` device or precision override, and what `auto` will pick. Fast and Quality each get a verdict (OK, slow, or won't fit) and a rough time for a 5-minute recording. `transcribe` stops if the chosen mode will not fit, unless `--force` is set. The later GUI greys out a mode from these same verdicts.
- No recording or transcript is uploaded by the app.

**Next (v0.2):** a styled Word file (`.docx`), using the open-source python-docx library. See [docs/ROADMAP.md](docs/ROADMAP.md).

## Privacy rules

Recordings may contain personal information or health information (PII/PHI). They stay on the machine.

- Do not commit audio, video, transcripts, or exported files. `.gitignore` is set up to block them.
- Do not attach real recordings or transcripts to issues, pull requests, or discussions. This repository is public. Describe the problem in words: file type, length, and what went wrong.
- Do not commit `.env` files or private keys (`*.key`).
- Saving into a synced folder is the user's choice. The app does not send the file itself.

## Open questions

Decisions so far are in [docs/DECISIONS.md](docs/DECISIONS.md). The engine comparison is in [docs/research/stt-engines.md](docs/research/stt-engines.md).

**Decided:**

- **App shape.** v0.1 is a local browser-style page. It stays on this computer. Full desktop app conventions can wait.
- **Speech-to-text.** faster-whisper, with no account. English only. Fast uses small.en and is the default. Quality uses large-v3-turbo and is optional. The CPU is the floor. An NVIDIA GPU is used when CUDA is available.
- **English only.** The `--language` switch is gone. Voice-activity detection stays on.
- **Real accuracy.** On a calibrated real-world English boardroom check, `small.en` scored 12.1% WER and won on precision, reliability, and simplicity. See [docs/DECISIONS.md](docs/DECISIONS.md#english-small-en-default). A later 15-run precision study made GPU `auto` use `float32`. See [docs/DECISIONS.md](docs/DECISIONS.md#gpu-auto-float32) and [docs/benchmarks/2026-12-27-precision-study.md](docs/benchmarks/2026-12-27-precision-study.md).
- **Speaker recognition.** pyannote (community-1) is the default. Senko is an optional faster plug-in.
- **v0.1 file.** A plain text file in a folder the user chooses. A styled Word file is v0.2.
- **First launch.** `transcriber-pro capability` shows what this computer can run, with a verdict and a rough time.

**Still open:**

- **Word file styling.** How styled the v0.2 Word file should be. PDF and HTML stay later.
- **pyannote license.** Check the model license terms before sharing the app with anyone else. A free Hugging Face account is OK for the owner's own use. Sharing is a separate check.

## Command-line prototype

The browser page is still the plan. This prototype is a command you run on your own computer. Fast is the default. Quality is a switch. Transcription is English. Nothing is uploaded.

Windows, and you have not used a terminal before: follow [docs/SETUP-WINDOWS.md](docs/SETUP-WINDOWS.md) from step 1. Do not start with the commands below.

If Python 3.12 is already installed:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e .
transcriber-pro capability
transcriber-pro transcribe path/to/recording.m4a
transcriber-pro rename path/to/recording.txt --name "Speaker 1=Alex" --name "Speaker 2=Jordan"
```

On Windows PowerShell, turn the virtual environment on with `.\.venv\Scripts\Activate.ps1` instead of `source`. Leave off `--mode` to use Fast (`small.en`), which is the default. Add `--mode quality` only if you want the optional `large-v3-turbo` model. Leave off `--device` to use `auto`: an NVIDIA GPU when CTranslate2 can see CUDA, otherwise the CPU. `--device cpu` or `--device gpu` forces the choice. `--precision auto` is int8 on the CPU and float32 on the GPU. `--precision float16` is still available on the GPU if you want the faster setting. `--precision float32` is full precision on the CPU. Each machine can keep `device = auto` and `precision = auto` in its own `config.txt`. A command-line flag wins over that file. `capability` prints OK, slow, or won't fit for Fast and Quality, with a rough time for a 5-minute recording, and it says what `auto` will pick on this computer. If Quality will not fit, `transcribe` stops and suggests Fast. Add `--force` to run it anyway. A slow result prints a warning and continues. A second run can add `--offline` once the models are on the computer. After the text file exists, read it so you know which voice is Speaker 1, then run `rename`. Repeat `--name` for each speaker. The command updates that file. Add `--out` and a file path, or an existing folder, to write a copy instead. Names the transcriber usually gets wrong are kept as find-and-replace corrections on this computer. The commands are under [Known terms](#known-terms). The manual check is in [docs/MANUAL-TEST.md](docs/MANUAL-TEST.md).

## Known terms

The app often mishears a name or a short form. You can keep a list of corrections: the wrong spelling, then the right one. After the transcript is built, those replacements run on the spoken words. The speech engine is not given this list. The list is a text file in your Windows user folder, not in the project folder. Each person who logs in to the PC has their own file. Updating or reinstalling Transcriber Pro does not change it, and the app does not ship a copy that could overwrite yours.

On Windows the file is:

```text
C:\Users\YOURNAME\AppData\Roaming\TranscriberPro\terms.txt
```

That is `%APPDATA%\TranscriberPro\terms.txt`. Open PowerShell in the project folder. If this window is new, turn on the virtual environment first. Paste one line, press Enter, and wait for the answer before the next line.

```powershell
.\.venv\Scripts\Activate.ps1
transcriber-pro terms path
transcriber-pro terms list
transcriber-pro terms add Max ACMEX
transcriber-pro terms add "cue are ess tee gee" QRSTG
transcriber-pro terms list
notepad "$env:APPDATA\TranscriberPro\terms.txt"
```

`terms path` prints the file and creates it the first time. It does not change a file that is already there. `terms add` takes two words: the wrong spelling, then the right one. Put a phrase in quotes. `terms remove` takes the wrong spelling. A phrase does not need quotes on `remove`, but quotes are fine:

```powershell
transcriber-pro terms remove Max
transcriber-pro terms remove "cue are ess tee gee"
```

The next transcription uses the list on its own. You do not pass the file each time.

```powershell
transcriber-pro transcribe C:\Users\YOURNAME\Desktop\recording.m4a
```

A line the engine still gets wrong is replaced in the text file, and a note at the bottom says what changed. The change is the whole word only. Max becomes ACMEX. Maximum and climax stay as they are. Do not add an ordinary word unless you want that word changed everywhere it stands on its own.

You can edit the file in Notepad. Save it as UTF-8. Blank lines are fine. A line that starts with `#` is a note. Leave the `format: 1` line as it is.

```text
format: 1

Max -> ACMEX
cue are ess tee gee -> QRSTG
```

An older file may still have a line that is only a word, with no arrow. Those leftover lines are ignored. They do not stop the run. Add a `wrong -> right` line if you still want that spelling fixed.

A trial can use a different file, so your real list is left alone:

```powershell
transcriber-pro terms add Max ACMEX --terms-file C:\Users\YOURNAME\Desktop\trial-terms.txt
transcriber-pro transcribe C:\Users\YOURNAME\Desktop\recording.m4a --terms-file C:\Users\YOURNAME\Desktop\trial-terms.txt
```

The same switch is the environment variable `TRANSCRIBER_PRO_TERMS`. On Linux and macOS the file is `~/.config/transcriber-pro/terms.txt`, or under `$XDG_CONFIG_HOME` when that is set.

## Libraries

The app's own code is MIT, same as [LICENSE](LICENSE). These are the pieces it installs or downloads. Versions move. The licenses do not, unless a project changes them.

| Piece | License | What it is |
| --- | --- | --- |
| faster-whisper | MIT | Speech-to-text |
| CTranslate2 | MIT | Runs the speech model on the CPU, or on an NVIDIA GPU when CUDA is available |
| PyAV (`av`) | BSD-3-Clause | Reads the recording for speech-to-text. The wheel bundles its own ffmpeg libraries. PyAV 19 removed an argument the current faster-whisper release still passes. This app drops that argument so a normal install can open the file |
| huggingface_hub | Apache-2.0 | Downloads a model once |
| tokenizers | Apache-2.0 | Whisper tokenizer |
| onnxruntime | MIT | Voice-activity detection that skips silence |
| tqdm | MPL-2.0 AND MIT | Download progress |
| NumPy | BSD-3-Clause (the package also includes 0BSD, MIT, Zlib, and CC0-1.0 pieces) | Number arrays used by the speech engine |
| pyannote.audio, and the pyannote.core / database / metrics / pipeline libraries it uses | MIT | Speaker recognition |
| PyTorch | Apache-2.0, BSD-3-Clause, BSD-2-Clause, MIT, ISC, BSL-1.0, Zlib, and Apache-2.0 WITH LLVM-exception, as listed in the wheel | Math library speaker recognition needs. The CPU build is the default install. A CUDA build can use an NVIDIA GPU for speakers |
| torchaudio | BSD-2-Clause | Audio helpers used with PyTorch |
| torchcodec | BSD-3-Clause | Reads audio for speaker recognition. Needs ffmpeg on the computer |
| pyannoteai-sdk | MIT | Installed because pyannote.audio depends on it. This app does not call it and does not upload audio |
| Whisper weights `small.en` and `large-v3-turbo` | MIT | Speech models, downloaded on first use |
| pyannote `speaker-diarization-community-1` | CC-BY-4.0, gated | Speaker model, downloaded on first use after you accept the terms |

Sharing the app with other people is still a separate check, because of the gated speaker model. See [docs/DECISIONS.md](docs/DECISIONS.md#speaker-recognition).

## What is in this repo

| Path | Purpose |
| --- | --- |
| `README.md` | This page: what it can do, goals, scope, and privacy rules |
| `transcriber_pro/` | The app. Speech and speaker engines sit behind plug-in slots |
| `tests/` | Tests that do not download models |
| `docs/SETUP-WINDOWS.md` | First-time Windows setup, every step |
| `docs/MANUAL-TEST.md` | Short check after the app is installed |
| `docs/DECISIONS.md` | Decision log: what was chosen, why, and links back to the research and issues |
| `docs/benchmarks/` | Repeat-run precision study that set GPU `auto` to `float32` |
| `docs/research/` | Research notes. `stt-engines.md` compares speech-to-text and speaker-recognition options |
| `docs/ROADMAP.md` | Milestones v0.1 through v0.5 |
| `SECURITY.md` | Do not attach recordings or transcripts to issues |
| `LICENSE` | MIT license |
| `.gitignore` | Blocks recordings, transcripts, secrets, and local caches |
| `.github/` | Forms for new issues and pull requests, and the test workflow |

## Status

Command-line prototype for v0.1, First transcript. English transcription defaults to `small.en`. `--device auto` uses an NVIDIA GPU when CUDA is available. Speaker labels in a saved text file can be renamed with `transcriber-pro rename`. Names the transcriber gets wrong can be saved as corrections with `transcriber-pro terms`. The browser page is not built yet. Decisions: [docs/DECISIONS.md](docs/DECISIONS.md). Milestones: [docs/ROADMAP.md](docs/ROADMAP.md).

---

Created by Matty (OtherMatty) - a Magic Wand project
