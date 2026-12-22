# Transcriber Pro

A fully local, offline desktop app that turns a recording into a transcript on your own computer. Nothing is uploaded, there is no subscription, and there is no monthly minute cap.

**Status: command-line prototype.** One local file can become a text transcript on your computer. The browser page is not built yet, and there is no installer yet. Windows setup, written for a first install: [docs/SETUP-WINDOWS.md](docs/SETUP-WINDOWS.md).

## What it can do

- `transcriber-pro transcribe` turns one local audio or video file into a text file. English only.
- Quality is the default. It uses NVIDIA Parakeet TDT 0.6B v3 (int8). Fast is `--mode fast` and uses faster-whisper `small.en`.
- `--out` writes the text to a file or an existing folder. Without it, the text sits next to the recording.
- `--offline` uses models already on this computer and does not use the network.
- `--speakers` requires speaker labels. `--no-speakers` writes words only.
- `--force` runs a mode even if `capability` says it will not fit.
- `transcriber-pro rename` changes Speaker 1, Speaker 2, and so on in a saved text file.
- `transcriber-pro terms` keeps a personal list of names and mishearings.
- `transcriber-pro capability` says whether Quality and Fast will run on this computer, with a rough time for a 5-minute recording.

## Why

1. A useful private transcription tool.
2. Learn Grok Build and GitHub hands-on.
3. A visible build record.

## Who it's for

Matty first, then his IT team, family, and friends. This is not a commercial product.

## Hardware

Must run on a 4-core laptop CPU with 8 to 16 GB of RAM and no graphics card. Windows comes first. See [docs/DECISIONS.md](docs/DECISIONS.md#hardware-floor).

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
- Optional plug-in: Senko for faster speaker recognition
- Accounts, billing, or an online service
- Shipping this as a product for the general public

Those items stay on the roadmap. They are not part of the first transcript.

## Milestone v0.1 — First transcript

Drop in one recording and get back a transcript with Speaker 1 / Speaker 2 that can be renamed, saved as a plain text file, fully offline. Quality is the default speed. Fast is `--mode fast`.

A command-line prototype covers transcription, the Quality / Fast switch, the plain text file, speaker renaming, and a capability check. Speaker labels are written when a Hugging Face token is set. `transcriber-pro rename` changes those labels in the saved text file. The browser page is still open. See [docs/ROADMAP.md](docs/ROADMAP.md).

**Done when:**

- One recording can be transcribed on the machine with no network call.
- The transcript labels speakers as Speaker 1, Speaker 2, and so on.
- Those labels can be renamed before saving.
- The user can pick Quality (the default) or Fast.
- The result saves as a plain text file in a folder the user chooses.
- `transcriber-pro capability` shows CPU cores, RAM, free memory, and whether an NVIDIA graphics card is present. Quality and Fast each get a verdict (OK, slow, or won't fit) and a rough time for a 5-minute recording. `transcribe` stops if the chosen mode will not fit, unless `--force` is set. The later GUI greys out a mode from these same verdicts.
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
- **Speech-to-text.** English only. Quality uses NVIDIA Parakeet TDT 0.6B v3 (int8, through sherpa-onnx) and is the default. Fast uses faster-whisper small.en. Both run on the CPU, with no account.
- **Speaker recognition.** pyannote (community-1) is the default. Senko is an optional faster plug-in.
- **v0.1 file.** A plain text file in a folder the user chooses. A styled Word file is v0.2.
- **First launch.** `transcriber-pro capability` shows what this computer can run, with a verdict and a rough time.

**Still open:**

- **Real accuracy.** How the chosen models do on a 10-minute personal test clip. Use a personal recording. Keep the clip and its transcript out of this repo.
- **Word file styling.** How styled the v0.2 Word file should be. PDF and HTML stay later.
- **pyannote license.** Check the model license terms before sharing the app with anyone else. A free Hugging Face account is OK for the owner's own use. Sharing is a separate check.

## Command-line prototype

The browser page is still the plan. This prototype is a command you run on your own computer. Quality is the default. Fast is a switch. Nothing is uploaded.

Windows, and you have not used a terminal before: follow [docs/SETUP-WINDOWS.md](docs/SETUP-WINDOWS.md) from step 1. Do not start with the commands below.

If Python 3.12 is already installed:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch torchaudio torchcodec --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e .
transcriber-pro capability
transcriber-pro transcribe path/to/recording.m4a --mode fast
transcriber-pro rename path/to/recording.txt --name "Speaker 1=Alex" --name "Speaker 2=Jordan"
```

On Windows PowerShell, turn the virtual environment on with `.\.venv\Scripts\Activate.ps1` instead of `source`. Leave off `--mode fast` to use Quality, which is the default. Both modes are English. `capability` prints OK, slow, or won't fit for Quality and Fast, with a rough time for a 5-minute recording. If the chosen mode will not fit, `transcribe` stops and suggests Fast. Add `--force` to run it anyway. A slow result prints a warning and continues. A second run can add `--offline` once the models are on the computer. After the text file exists, read it so you know which voice is Speaker 1, then run `rename`. Repeat `--name` for each speaker. The command updates that file. Add `--out` and a file path, or an existing folder, to write a copy instead. Words and names the transcriber usually gets wrong are kept in a list on this computer. The commands are under [Known terms](#known-terms). The manual check is in [docs/MANUAL-TEST.md](docs/MANUAL-TEST.md).

## Known terms

The app often mishears a name or a short form. You can keep a list of the ones you care about. The list is a text file in your Windows user folder, not in the project folder. Each person who logs in to the PC has their own file. Updating or reinstalling Transcriber Pro does not change it, and the app does not ship a copy that could overwrite yours.

On Windows the file is:

```text
C:\Users\YOURNAME\AppData\Roaming\TranscriberPro\terms.txt
```

That is `%APPDATA%\TranscriberPro\terms.txt`. Open PowerShell in the project folder. If this window is new, turn on the virtual environment first. Paste one line, press Enter, and wait for the answer before the next line.

```powershell
.\.venv\Scripts\Activate.ps1
transcriber-pro terms path
transcriber-pro terms list
transcriber-pro terms add ACMEX
transcriber-pro terms add QRSTG
transcriber-pro terms add Max ACMEX
transcriber-pro terms add "cue are ess tee gee" QRSTG
transcriber-pro terms list
notepad "$env:APPDATA\TranscriberPro\terms.txt"
```

`terms path` prints the file and creates it the first time. It does not change a file that is already there. `terms add` with one word tells the speech engine to listen for that word. `terms add` with two words fixes a mishearing: the wrong spelling, then the right one. Put a phrase in quotes. `terms remove` takes the word you added, or the wrong spelling. A phrase does not need quotes on `remove`, but quotes are fine:

```powershell
transcriber-pro terms remove Max
transcriber-pro terms remove "cue are ess tee gee"
transcriber-pro terms remove ACMEX
```

The next transcription uses the list on its own. You do not pass the file each time.

```powershell
transcriber-pro transcribe C:\Users\YOURNAME\Desktop\recording.m4a
```

A line the engine still gets wrong is replaced in the text file, and a note at the bottom says what changed. The change is the whole word only. Max becomes ACMEX. Maximum and climax stay as they are. Do not add an ordinary word unless you want that word changed everywhere it stands on its own.

You can edit the file in Notepad. Save it as UTF-8. Blank lines are fine. A line that starts with `#` is a note. Leave the `format: 1` line as it is.

```text
# Words to listen for
format: 1

ACMEX
QRSTG
Max -> ACMEX
cue are ess tee gee -> QRSTG
```

A trial can use a different file, so your real list is left alone:

```powershell
transcriber-pro terms add ACMEX --terms-file C:\Users\YOURNAME\Desktop\trial-terms.txt
transcriber-pro transcribe C:\Users\YOURNAME\Desktop\recording.m4a --terms-file C:\Users\YOURNAME\Desktop\trial-terms.txt
```

The same switch is the environment variable `TRANSCRIBER_PRO_TERMS`. On Linux and macOS the file is `~/.config/transcriber-pro/terms.txt`, or under `$XDG_CONFIG_HOME` when that is set.

## Libraries

The app's own code is MIT, same as [LICENSE](LICENSE). These are the pieces it installs or downloads. Versions move. The licenses do not, unless a project changes them.

| Piece | License | What it is |
| --- | --- | --- |
| faster-whisper | MIT | Speech-to-text for Fast |
| CTranslate2 | MIT | Runs the Fast speech model on the CPU |
| sherpa-onnx | Apache-2.0 | Runs the Quality speech model on the CPU. PyPI has a Windows wheel for Python 3.12 (`cp312`, `win_amd64`), so a normal install does not need C++ build tools |
| PyAV (`av`) | BSD-3-Clause | Reads the recording for speech-to-text. The wheel bundles its own ffmpeg libraries. PyAV 19 removed an argument the current faster-whisper release still passes. This app drops that argument so a normal install can open the file |
| huggingface_hub | Apache-2.0 | Downloads a model once |
| tokenizers | Apache-2.0 | Whisper tokenizer |
| onnxruntime | MIT | Voice-activity detection that skips silence |
| tqdm | MPL-2.0 AND MIT | Download progress |
| NumPy | BSD-3-Clause (the package also includes 0BSD, MIT, Zlib, and CC0-1.0 pieces) | Number arrays used by the speech engine |
| pyannote.audio, and the pyannote.core / database / metrics / pipeline libraries it uses | MIT | Speaker recognition |
| PyTorch (CPU build) | Apache-2.0, BSD-3-Clause, BSD-2-Clause, MIT, ISC, BSL-1.0, Zlib, and Apache-2.0 WITH LLVM-exception, as listed in the wheel | Math library speaker recognition needs. Install the CPU build. This laptop has no NVIDIA card |
| torchaudio | BSD-2-Clause | Audio helpers used with PyTorch |
| torchcodec | BSD-3-Clause | Reads audio for speaker recognition. Needs ffmpeg on the computer |
| pyannoteai-sdk | MIT | Installed because pyannote.audio depends on it. This app does not call it and does not upload audio |
| Whisper weights `small.en` | MIT | Fast speech model, downloaded on first use |
| NVIDIA Parakeet TDT 0.6B v3, int8 ONNX export (`encoder.int8.onnx`, `decoder.int8.onnx`, `joiner.int8.onnx`, `tokens.txt`) | CC-BY-4.0 | Quality speech model, downloaded on first use from the public repo `csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8`. The four required files are 671,607,391 bytes |
| pyannote `speaker-diarization-community-1` | CC-BY-4.0, gated | Speaker model, downloaded on first use after you accept the terms |

Sharing the app with other people is still a separate check, because of the gated speaker model. See [docs/DECISIONS.md](docs/DECISIONS.md#speaker-recognition).

## What is in this repo

| Path | Purpose |
| --- | --- |
| `README.md` | This page: goals, scope, and privacy rules |
| `transcriber_pro/` | The app. Speech and speaker engines sit behind plug-in slots |
| `tests/` | Tests that do not download models |
| `docs/SETUP-WINDOWS.md` | First-time Windows setup, every step |
| `docs/MANUAL-TEST.md` | Short check after the app is installed |
| `docs/DECISIONS.md` | Decision log: what was chosen, why, and links back to the research and issues |
| `docs/research/` | Research notes. `stt-engines.md` compares speech-to-text and speaker-recognition options |
| `docs/ROADMAP.md` | Milestones v0.1 through v0.5 |
| `SECURITY.md` | Do not attach recordings or transcripts to issues |
| `LICENSE` | MIT license |
| `.gitignore` | Blocks recordings, transcripts, secrets, and local caches |
| `.github/` | Forms for new issues and pull requests, and the test workflow |

## Status

Command-line prototype for v0.1, First transcript. Speaker labels in a saved text file can be renamed with `transcriber-pro rename`. Words and names the transcriber gets wrong can be saved with `transcriber-pro terms`. The browser page is not built yet. Decisions: [docs/DECISIONS.md](docs/DECISIONS.md). Milestones: [docs/ROADMAP.md](docs/ROADMAP.md).

---

Created by Matty (OtherMatty) - a Magic Wand project
