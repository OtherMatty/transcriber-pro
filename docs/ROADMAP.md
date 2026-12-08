# Roadmap

Status: planning. Nothing here is built yet. Check an item off when it is done.

Versions ship in order. v0.2 waits until v0.1 is done, and the same for the later versions.

## v0.1 — First transcript

Drop in one recording. Get a transcript with Speaker 1 / Speaker 2 that can be renamed, saved as a Word file, fully offline.

- [ ] Pick a speech-to-text engine that runs on the machine, with no upload
- [ ] Pick a speaker-recognition package and check its license before anyone else uses the app
- [ ] Transcribe one recording to text with no network call
- [ ] Label speakers as Speaker 1, Speaker 2, and so on, and let the user rename them
- [ ] Save the transcript as a styled Word file (`.docx`) in a folder the user picks

**Done when:** one recording goes in, and a Word transcript comes out, with speakers that can be renamed, fully offline.

## v0.2 — Speaker naming + metadata fields

- [ ] Remember a speaker name after it is set once
- [ ] Suggest those names on a later recording
- [ ] Let the user override any suggestion
- [ ] Store Location, Description, and Date/Time on each recording
- [ ] Show those fields with the saved transcript

**Done when:** speakers can be named once, later recordings can suggest those names, the user can override a suggestion, and Location, Description, and Date/Time are saved with the recording.

## v0.3 — Nicer output

Styled Word, PDF, and HTML. The v0.1 Word file only has to be clear and readable. This version polishes it and adds the other formats.

- [ ] Tighten the Word styling (clear speakers, headings, and spacing)
- [ ] Export the same transcript as PDF
- [ ] Export the same transcript as HTML
- [ ] Write every export on the machine, in a folder the user picks

**Done when:** the same transcript can be saved as a polished Word file, a PDF, and an HTML file, all on the machine.

## v0.4 — Summaries

- [ ] Write a short summary of a transcript on the machine
- [ ] Put the summary with the saved transcript
- [ ] Let the user edit or remove the summary before saving

**Done when:** the app can add a short summary on the machine, and the user can edit or remove it before saving.
