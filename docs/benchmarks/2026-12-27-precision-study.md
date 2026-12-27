# Precision study, 27 December 2026

This note records the repeat-run check that changed GPU `--precision auto` from `float16` to `float32`. The decision is in [docs/DECISIONS.md](../DECISIONS.md#gpu-auto-float32). The earlier public AMI-SDM check that set the speech defaults is [AMI-SDM benchmark and the speech defaults](../DECISIONS.md#ami-sdm-defaults).

The private recording, its audio, and every transcript stay off this public repository. Meeting-A is described only in the anonymized form below. No company, workplace, participant, product, recorder brand, or transcript text from that recording is included.

## Question

On the owner's two Windows laptops, which `--device` and `--precision` pair is accurate, drop-free, and repeatable for Fast (`small.en`)?

The project rule is precision, reliability, and simplicity, and never trading accuracy for speed. A faster setting that drops passages, or that writes a different transcript on each run, is a negative tradeoff.

## Recordings

**AMI EN2002a.** Public AMI Meeting Corpus (`CC BY 4.0`), meeting `EN2002a`, single distant tabletop microphone (AMI-SDM), first 4 minutes (`00:00:00–00:04:00`), 4 speakers, 69 turns, 790 official reference words. This is the same public clip as the 26 December speech-default check. AMI-SDM is a hard distant-mic, overlapping-speech stress test with accented speakers. OpenAI's published Whisper `small.en` baseline on this kind of distant-mic audio is **38.0% WER** (greedy) to **42.5% WER** (beam search).

**Meeting-A.** A real-world 15m 44s multi-speaker meeting, recorded with a commercially available recorder mounted on an iPhone. The reference is a 2,167-word human-edited transcript. That reference was hand-edited starting from model output, so it may carry some bias or leftover errors. It is a potentially flawed ruler. AMI remains the unbiased public check. Meeting-A is the longer real-world check, scored with that limitation stated.

## Machines

Both laptops ran on AC power, with display and sleep timeouts disabled.

**Laptop G.** HP ZBook 8 G1i 16, Intel Core Ultra 7 255H, 32 GB RAM, NVIDIA RTX 500 Ada 4 GB, Windows 11 Pro. This is the 16-core laptop with an NVIDIA GPU.

**Laptop N.** HP EliteBook 850 G6, Intel i7-8665U, 32 GB RAM, no NVIDIA GPU, Windows. This is the 4-core laptop already named in [docs/SETUP-WINDOWS.md](../SETUP-WINDOWS.md). CPU only.

## Shared run settings

Every run used:

- model `small.en` (Fast)
- the current VAD and decoding settings in `transcriber_pro/settings.py` (the 26 December AMI-SDM defaults: gentler VAD, previous-text conditioning on, word timestamps on, `beam_size=5`)
- `--no-speakers`
- Known-terms post-run replacement active

Speaker-label (diarization) accuracy was not measured. All study runs used `--no-speakers`. That remains an open item.

Command shape:

```text
transcriber-pro transcribe <file> --no-speakers --device <gpu|cpu> --precision <p> --out <file>
```

## Method

Each setting was run **15 times** on each clip it could run.

On Laptop G the three settings were GPU `float32`, GPU `float16`, and CPU `int8`. On Laptop N the only setting was CPU `int8`.

Runs were **interleaved**. Each round rotated the settings, so one setting was not always first and another always last. Heat and background activity then could not favor one setting. Fifteen rounds gave 15 runs per setting per clip.

A PowerShell loop of that shape is:

```powershell
# Interleaved rounds. Rotate the setting order each round.
# 15 runs per setting per clip. Keep audio and transcripts off the public repo.
$clip = "C:\path\to\clip.m4a"
$outDir = "C:\path\to\private-out"
$settings = @(
    @{ Name = "gpu-float32"; Device = "gpu"; Precision = "float32" },
    @{ Name = "gpu-float16"; Device = "gpu"; Precision = "float16" },
    @{ Name = "cpu-int8";    Device = "cpu"; Precision = "int8" }
)
# Laptop N has no NVIDIA GPU: use only the cpu-int8 row.

for ($round = 1; $round -le 15; $round++) {
    $shift = ($round - 1) % $settings.Count
    for ($i = 0; $i -lt $settings.Count; $i++) {
        $s = $settings[($i + $shift) % $settings.Count]
        $out = Join-Path $outDir ("{0}-r{1:d2}.txt" -f $s.Name, $round)
        transcriber-pro transcribe $clip --no-speakers --device $s.Device --precision $s.Precision --out $out
    }
}
```

Score each saved transcript against the reference after the same normalization as the existing AMI benchmark log. Word error rate is `(substitutions + deletions + insertions) / reference words`. A **drop** is 10 or more consecutive reference words deleted. Distinct outputs counts how many of the 15 transcripts differed as text.

## Results: Meeting-A (2,167 reference words)

| Setting | Avg WER | Median | Best | Worst | SD | Runs with a 10+ word drop | Distinct outputs (of 15) | Avg time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Laptop N CPU int8 | 15.78 | 15.78 | 15.78 | 15.78 | 0.00 | 0 | 1 | 6m 43s |
| Laptop G CPU int8 | 15.93 | 15.64 | 15.64 | 17.07 | 0.59 | 12 | 2 | 3m 52s |
| Laptop G GPU float32 | 18.46 | 18.46 | 18.46 | 18.46 | 0.00 | 0 | 1 | 1m 07s |
| Laptop G GPU float16 | 19.13 | — | 17.54 | 20.81 | — | 8 | 15 | 42s |

Counts for the two deterministic, drop-free Meeting-A settings:

- Laptop N CPU int8: `C1950 / S129 / D88 / I125`
- Laptop G GPU float32: `C1905 / S143 / D119 / I138`. All 15 runs end at `00:15:43`. No hallucination loops beyond genuine speech repeats.

**Laptop G CPU int8.** 12 runs scored 15.64% WER, and all 12 dropped one 14-word passage near `10:52`. The other 3 runs scored 17.07% and kept that passage. A lower WER hid a real omission. Drop counting has to sit beside WER.

**Laptop G GPU float16.** All 15 outputs differed from each other. 8 of 15 had drops, mostly in the last few minutes. An earlier single run dropped 5 passages between `13:11` and `15:39`. GPU float32 recovered all of them.

GPU float32 on Meeting-A took about 1m 07s, against 42s for float16. That is about 1.6 times slower, and still about one minute for a 15m 44s recording.

## Results: AMI EN2002a, first 4 minutes (790 reference words)

| Setting | Avg WER | Distinct outputs | Avg time | Counts |
| --- | --- | --- | --- | --- |
| Laptop G CPU int8 | 42.33 (best 42.28, worst 42.53) | 2 | 1m 04s | — |
| Laptop G GPU float32 | 42.41 | 1 | 18s | `C484 / S96 / D210 / I29` |
| Laptop G GPU float16 | 43.67 | 1 | 10s | `C471 / S91 / D228 / I26` |
| Laptop N CPU int8 | 43.92 | 1 | 1m 46s | `C474 / S86 / D230 / I31` |

On this short public clip, GPU float16 happened to write one distinct output across 15 runs. It still scored worse than GPU float32 (43.67% against 42.41%) and deleted more words (228 against 210). GPU float32 took 18s against 10s, about 1.8 times slower.

All four settings miss the same 4 or 5 fast cross-talk spots, around `2:18`, `3:05`, `3:43`, and `3:48`, plus `0:12` for GPU float16 and for Laptop N. Those misses are a model limit on this clip.

The 26 December selected-default AMI score was **39.11% WER** on one CPU int8 run. This 15-run check on Laptop G CPU int8 averaged **42.33%**. The later figure is the repeat-run average on Laptop G with Known-terms replacement active. The earlier one-run number stays as recorded. Both sit in or next to OpenAI's published `small.en` AMI-SDM band of 38.0%–42.5%.

## Findings

1. **GPU float32 is the only Laptop G setting that is deterministic and drop-free on both clips.** That is the new GPU default for `--precision auto`.
2. **GPU float16 is faster and less reliable.** On Meeting-A it wrote 15 different transcripts, dropped passages in 8 of 15 runs, and recovered none of the late-meeting drops that float32 kept. Explicit `--precision float16` stays available for anyone who wants the speed.
3. **CPU int8 on the 4-core laptop was deterministic.** Laptop N wrote one Meeting-A transcript in 15 runs, with no 10+ word drop.
4. **CPU int8 on the 16-core laptop wrote two Meeting-A outputs.** Laptop G CPU int8 was non-deterministic: 12 of 15 runs dropped a 14-word passage while scoring a *better* WER. That matches public reports that faster-whisper int8 drops get worse with more threads:
   - https://dev.to/prime619/faster-whisper-int8-dropped-up-to-60-s-of-speech-float32-didnt-4nba
   - https://github.com/openai/whisper/discussions/937
   - https://github.com/SYSTRAN/faster-whisper/issues/1372
5. **A lower WER can hide a drop.** Meeting-A Laptop G CPU int8 is the example: 15.64% with a 14-word omission, against 17.07% when that passage stayed. Score drops as well as WER.
6. **The speed cost of GPU float32 is accepted.** About 1.6–1.8 times slower than GPU float16, still about 1 minute for Meeting-A. The negative-tradeoff rule keeps accuracy first, so GPU `auto` uses float32.

## What changed in the app

`--precision auto` on a GPU now picks `float32`. CPU `auto` stays `int8`. `--precision float16` still runs float16 on the GPU. If a GPU cannot run float32, `auto` tries `float16`, then `int8_float16`.

## Limitations

- Meeting-A's 2,167-word reference was hand-edited starting from model output. It may carry some bias or errors. Treat Meeting-A WER as a real-world check with a potentially flawed ruler. AMI is the public, official reference.
- All runs used `--no-speakers`. Speaker-label accuracy was not measured.
- Two clips, two laptops, one model (`small.en`), one set of VAD and decoding settings.
- The AMI 15-run averages sit beside the 26 December one-run 39.11% selected-default score. They answer which precision is stable. The earlier one-run number stays as recorded.
- Meeting-A audio, reference, and transcripts are private and are not in this repository.

## Open follow-ups

These are listed here. They are not part of this change.

- Investigate the roughly 2.5-point WER gap between GPU float32 (18.46%) and CPU int8 (about 15.8–15.9%) on Meeting-A.
- Investigate Laptop G CPU int8 non-determinism, for example thread count, or CPU `float32`.
- Measure speaker-label (diarization) accuracy. This study did not.

## How to read this with the decision log

- Decision: [GPU auto precision is float32](../DECISIONS.md#gpu-auto-float32)
- Speech defaults this study held fixed: [AMI-SDM benchmark and the speech defaults](../DECISIONS.md#ami-sdm-defaults)
- Standing rule: never trade accuracy for speed, in that same AMI-SDM entry
