# IoT News Working Plan

Source: [instructions_V4.md](instructions_V4.md). [ROADMAP.md](ROADMAP.md) is the short working summary.

**Current task:** `complete`

## P0 - Audio Baseline

- [x] `P0.1` Validate list, dialogue, and `segments[].lines` JSON contracts.
- [x] `P0.2` Support Qwen VoiceDesign synthesis.
- [x] `P0.3` Add resumable segments and `audio_manifest.json`.
- [x] `P0.4` Merge WAV/MP3 and normalize Qwen output to MP3.

Gate: Qwen generates real audio segments, and WAV input produces a valid normalized MP3.

## P1 - Collection and Reporting

- [x] `P1.1` Add `config/sources.yaml` with feed URL, category, limits, and timeout.
- [x] `P1.2` Make `report_builder.py collect --date --config --output` write deterministic `raw.json`. Depends on: `P1.1`.
- [x] `P1.3` Fix title deduplication and remove the unused duplicate collector after migration. Depends on: `P1.2`.
- [x] `P1.4` Add `report` mode producing `ranked.json` and `report.md` from saved input. Depends on: `P1.2`.
- [x] `P1.5` Add offline fixtures covering empty feeds, duplicates, stubs, missing links, and source attribution. Depends on: `P1.3`, `P1.4`.

Gate: repeated runs over the same fixture produce identical, non-empty JSON without duplicate titles.

## P2 - Canonical Episode Script

- [x] `P2.1` Define one root schema using `segments[].lines`; require line ID, speaker, text, pause, and source IDs. Depends on: `P1.4`.
- [x] `P2.2` Add `config/pipeline.yaml` for local LLM endpoint, model, hosts, guest selection, limits, and language. Depends on: `P2.1`.
- [x] `P2.3` Implement `script_builder.py --input ranked.json --output episode_script.json --config pipeline.yaml`. Depends on: `P2.1`, `P2.2`.
- [x] `P2.4` Use the local OpenAI-compatible endpoint by default and deterministic templates when unavailable. Depends on: `P2.3`.
- [x] `P2.5` Write `validation_report.json`; block TTS until validation passes and manual approval is recorded. Depends on: `P2.3`.
- [x] `P2.6` Test malformed responses, unknown speakers, unsupported claims, oversized lines, and fallback generation. Depends on: `P2.4`, `P2.5`.

Gate: one fixture produces a schema-valid Russian episode script with source-linked claims and exactly two hosts plus one guest.

## P3 - TTS Quality Gate

- [x] `P3.1` Create one approved ten-line A/B script using both hosts and one expert. Depends on: `P2.6`.
- [x] `P3.2` Render Qwen version from the approved A/B script. Depends on: `P3.1`.
- [x] `P3.3` Record runtime and failures; user selected Qwen for now. Depends on: `P3.2`.
- [x] `P3.4` Select Qwen as the default backend and approved character settings. Depends on: `P3.3`.
- [x] `P3.5` Skip new voice recording; use prepared samples in `qwen3-tts-vd/data/voice_refs_batch_02/` if Base cloning is needed later.

Gate: Qwen generates all ten lines and a normalized MP3 without manual repair.

## P4 - Restartable Controller

- [x] `P4.1` Convert `iot_digest_podcast.py` into a thin controller with `--date`, `--version`, `--from`, `--to`, `--backend`, and `--approve-tts`. Depends on: `P3.4`.
- [x] `P4.2` Store each run under `data/runs/YYYY-MM-DD/<version>/`. Depends on: `P4.1`.
- [x] `P4.3` Write `run.json` using output verification rather than empty checkpoint files. Depends on: `P4.2`.
- [x] `P4.4` Snapshot active configuration and model identifiers into each version. Depends on: `P4.2`.
- [x] `P4.5` Test stage restart, failed-stage recovery, invalid ranges, and completed-version overwrite protection. Depends on: `P4.3`, `P4.4`.

Gate: a failed audio stage can resume without recollecting or regenerating the script.

## P5 - Stability Runs

- [x] `P5.1` Complete and review trial episode one. Depends on: `P4.5`.
- [x] `P5.2` Complete and review trial episode two from a different news day. Depends on: `P5.1`.
- [x] `P5.3` Complete and review trial episode three without manual artifact repair. Depends on: `P5.2`.

Gate: three consecutive runs pass collection, script validation, TTS, mastering, and human review.

P5 note: runs used different run dates and all stages passed; current RSS collector does not historical-filter feed entries, so content diversity depends on live feed changes.

## P6 - Archive

- [x] `P6.1` Generate versioned episode metadata, source list, and readable archive Markdown. Depends on: `P5.3`.
- [x] `P6.2` Write `vault/Episodes/YYYY-MM-DD--<version>.md` from run artifacts. Depends on: `P6.1`.
- [x] `P6.3` Test missing artifacts, repeated archive generation, and source visibility. Depends on: `P6.2`.

Gate: an approved episode can be archived locally with metadata and visible sources.

## P7 - Completion

- [x] `P7.1` Update README commands and mark `local-tech-podcast` placeholders as non-runtime legacy. Depends on: `P6.3`.
- [x] `P7.2` Run compilation, Ruff, unit tests, dry-run validation, and one real selected-backend smoke test. Depends on: `P7.1`.
- [x] `P7.3` Confirm generated runs remain untracked while configs, schemas, fixtures, and task state are tracked. Depends on: `P7.2`.

Gate: all milestone gates pass and the documented full-run command produces a reviewed episode and preserved artifacts.

## P8 - News Memory and Share Archive

- [x] `P8.1` Add SQLite news memory with exact-repeat and same-topic follow-up classification. Depends on: `P7.3`.
- [x] `P8.2` Add canonical `editorial/episode_content.json` between ranked news and dialogue. Depends on: `P8.1`.
- [x] `P8.3` Wire script phase so exact repeats are skipped, follow-ups are kept, and repeat-only runs stop before TTS. Depends on: `P8.2`.
- [x] `P8.4` Extract direct RSS image metadata into cover inputs without page scraping. Depends on: `P8.2`.
- [x] `P8.5` Extend archive output with Obsidian notes, copied MP3, JSON data, annotation JSON, Telegram Markdown, and podcast HTML. Depends on: `P8.2`.
- [x] `P8.6` Mark articles covered in SQLite only after archive writes succeed. Depends on: `P8.5`.
- [x] `P8.7` Test memory classification, no-news stop, archive writes, annotation rendering, and live collect-to-script smoke. Depends on: `P8.6`.

Gate: an archived episode is remembered, repeat-only input exits without TTS, and a live collection produces `episode_content.json` plus a publishable script.

P8 note: `p5_trial_01` was archived into the vault and marked in `data/news_memory.sqlite`; `memory_live_smoke` skipped those five articles and selected five new items.

## P9 - Episode Cover

- [x] `P9.1` Generate a local episode cover from `episode_content.json` cover inputs, using source images when present and the placeholder when absent. Depends on: `P8.7`.
- [x] `P9.2` Store the generated cover in `archive/` and `vault/Assets/covers/`, then point `episode_annotation.json` to it. Depends on: `P9.1`.
- [x] `P9.3` Add one smoke test that cover generation works with and without source images. Depends on: `P9.2`.

Gate: every archived episode has a stable local cover path usable by Telegram and podcast metadata.

P9 note: `p5_trial_01` now has `archive/cover.svg` and `vault/Assets/covers/2026-06-22--p5_trial_01.svg`; its annotation points to the vault cover.

## Tracking Rules

- Check an item only after its gate or acceptance check passes.
- Update `Current task` whenever work moves to another item.
- Append `BLOCKED: reason` without checking blocked work.
- Do not start a milestone before its preceding gate passes.
- Preserve unrelated existing worktree changes.

## Defaults and Boundaries

- `TASKS.md` is the only task registry; `ROADMAP.md` remains strategic context.
- Local OpenAI-compatible LLM with deterministic fallback is the editorial default.
- Qwen is the selected backend for now.
- No new voice recording workflow; prepared sample folders are the only voice-reference input.
- Generated run artifacts are not committed; configs, schemas, fixtures, and task state are committed.
- MVP excludes paid TTS APIs, public distribution, Telegram automation, queues, microservices, and sound design.
