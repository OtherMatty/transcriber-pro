# Transcriber Pro

A fully local, offline desktop app that turns a recording into a transcript on your own computer. Nothing is uploaded, there is no subscription, and there is no monthly minute cap.

**Status: planning.** This repository is the planning home. There is no application code yet, and there is no app to install.

## Why

1. A useful private transcription tool.
2. Learn Grok Build and GitHub hands-on.
3. A visible build record.

## Who it's for

Matty first, then his IT team, family, and friends. This is not a commercial product.

## Must-haves

- High-quality speech-to-text that runs offline on the user's machine.
- Speaker recognition (telling speakers apart). Speakers show up as Speaker 1, Speaker 2, and so on, and those labels can be renamed.
- A speaker can be named once. On a later recording the app can suggest that name, and the user can override the suggestion.
- Each recording has Location, Description, and Date/Time fields.
- Output that is nicer than Markdown. A styled Word file (`.docx`) comes first. PDF and HTML come later.
- Summaries come later.
- Recordings never leave the machine as part of the app. No uploads and no online service.
- The user picks the save folder. That folder can be a synced cloud folder (for example OneDrive). The sync program may then upload the copy. Transcriber Pro itself still does not upload anything.

## Not now

Out of scope for v0.1, the first milestone:

- Remembering speaker names across recordings, and suggesting them later
- Location, Description, and Date/Time fields
- PDF and HTML export
- Summaries
- Accounts, billing, or an online service
- Shipping this as a product for the general public

Those items stay on the roadmap. They are not part of the first transcript.

## Milestone v0.1 — First transcript

Drop in one recording and get back a transcript with Speaker 1 / Speaker 2 that can be renamed, saved as a Word file, fully offline.

**Done when:**

- One recording can be transcribed on the machine with no network call.
- The transcript labels speakers as Speaker 1, Speaker 2, and so on.
- Those labels can be renamed before saving.
- The result saves as a Word file (`.docx`) in a folder the user chooses.
- No recording or transcript is uploaded by the app.

## Privacy rules

Recordings may contain personal information or health information (PII/PHI). They stay on the machine.

- Do not commit audio, video, transcripts, or exported files. `.gitignore` is set up to block them.
- Do not attach real recordings or transcripts to issues, pull requests, or discussions. This repository is public. Describe the problem in words: file type, length, and what went wrong.
- Do not commit `.env` files or private keys (`*.key`).
- Saving into a synced folder is the user's choice. The app does not send the file itself.

## Open questions

Not decided yet:

- **App shape.** A desktop app, or a simple web page that runs only on this computer? Either way it stays offline.
- **Speech-to-text.** A likely stack is Python with faster-whisper or WhisperX. Still to be chosen.
- **Speaker recognition.** A likely package is pyannote, used with the speech-to-text engine above. pyannote models are gated: you must accept a license before download. That license must be checked before the app is shared with anyone else.
- **First Word file.** How styled the v0.1 Word file should be, before PDF and HTML in a later version.

## What is in this repo

| Path | Purpose |
| --- | --- |
| `README.md` | This page: goals, scope, and privacy rules |
| `docs/ROADMAP.md` | Milestones v0.1 through v0.4 |
| `SECURITY.md` | Do not attach recordings or transcripts to issues |
| `LICENSE` | MIT license |
| `.gitignore` | Blocks recordings, transcripts, secrets, and local caches |
| `.github/` | Forms for new issues and pull requests |

## Status

Planning. No application code yet. The next milestone is v0.1, First transcript. See [docs/ROADMAP.md](docs/ROADMAP.md).

---

Created by Matty (OtherMatty) - a Magic Wand(R) project
