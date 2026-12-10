# Transcriber Pro

A fully local, offline desktop app that turns a recording into a transcript on your own computer. Nothing is uploaded, there is no subscription, and there is no monthly minute cap.

**Status: planning (research done).** This repository is the planning home. There is no application code yet, and there is no app to install.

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
- Optional plug-ins: Senko for faster speaker recognition, and NVIDIA Parakeet v3 as a second speech-to-text engine
- Accounts, billing, or an online service
- Shipping this as a product for the general public

Those items stay on the roadmap. They are not part of the first transcript.

## Milestone v0.1 — First transcript

Drop in one recording and get back a transcript with Speaker 1 / Speaker 2 that can be renamed, saved as a plain text file, fully offline. Quality is the default speed. Fast is available on the same page. On first launch, the app checks the computer and shows which modes will fit, with a time estimate.

**Done when:**

- One recording can be transcribed on the machine with no network call.
- The transcript labels speakers as Speaker 1, Speaker 2, and so on.
- Those labels can be renamed before saving.
- The user can pick Quality (the default) or Fast.
- The result saves as a plain text file in a folder the user chooses.
- On first launch, the app detects CPU cores, RAM, free memory, and whether there is a graphics card. It shows Quality and Fast with a realistic time estimate, and greys out any model that will not fit.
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
- **Speech-to-text.** faster-whisper, on the CPU, with no account. Quality uses large-v3-turbo and is the default. Fast uses small.en.
- **Speaker recognition.** pyannote (community-1) is the default. Senko is an optional faster plug-in.
- **v0.1 file.** A plain text file in a folder the user chooses. A styled Word file is v0.2.
- **First launch.** A capability check shows what this computer can run, with a time estimate.

**Still open:**

- **Real accuracy.** How the chosen models do on a 10-minute personal test clip. Use a personal recording. Keep the clip and its transcript out of this repo.
- **Word file styling.** How styled the v0.2 Word file should be. PDF and HTML stay later.
- **pyannote license.** Check the model license terms before sharing the app with anyone else. A free Hugging Face account is OK for the owner's own use. Sharing is a separate check.

## What is in this repo

| Path | Purpose |
| --- | --- |
| `README.md` | This page: goals, scope, and privacy rules |
| `docs/DECISIONS.md` | Decision log: what was chosen, why, and links back to the research and issues |
| `docs/research/` | Research notes. `stt-engines.md` compares speech-to-text and speaker-recognition options |
| `docs/ROADMAP.md` | Milestones v0.1 through v0.5 |
| `SECURITY.md` | Do not attach recordings or transcripts to issues |
| `LICENSE` | MIT license |
| `.gitignore` | Blocks recordings, transcripts, secrets, and local caches |
| `.github/` | Forms for new issues and pull requests |

## Status

Planning (research done). No application code yet. The next milestone is v0.1, First transcript. Decisions: [docs/DECISIONS.md](docs/DECISIONS.md). Milestones: [docs/ROADMAP.md](docs/ROADMAP.md).

---

Created by Matty (OtherMatty) - a Magic Wand project
