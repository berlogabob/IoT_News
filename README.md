# IoT News — Daily Digest Podcast

Пошаговый дайджест новостей IoT и AI с проверяемыми JSON/Markdown/audio артефактами.
MVP source of truth: `instructions_V4.md`.

## Структура

```
scripts/
├── iot_digest_podcast.py      # Главный пайплайн
├── report_builder.py           # Сбор новостей из RSS
├── script_builder.py           # Canonical episode script + validation
├── podcast_generator.py        # Валидация + Qwen TTS
├── merge_podcast_audio.py      # Склейка MP3/WAV сегментов
└── archive_episode.py          # Локальный Markdown archive

config/                         # Конфигурации
data/runs/YYYY-MM-DD/version/    # Generated run artifacts; ignored by git
vault/Episodes/                  # Локальные episode notes
```

## Запуск

```bash
# Полный пайплайн (новости → подкаст)
python3 scripts/iot_digest_podcast.py \
  --date yesterday --version v1_qwen --backend qwen --approve-tts --offline-script

# Только сбор новостей
python3 scripts/iot_digest_podcast.py --date yesterday --version v1_qwen --to collect

# Возобновить с TTS после сбоя
python3 scripts/iot_digest_podcast.py \
  --date yesterday --version v1_qwen --from tts --to merge --backend qwen

# 1. Проверить скрипт без загрузки модели
python3 scripts/podcast_generator.py \
  --script data/runs/2026-06-22/p5_trial_01/editorial/episode_script.json \
  --validation-report data/runs/2026-06-22/p5_trial_01/editorial/validation_report.json \
  --config config/characters.yaml --dry-run

# 2. Локальный Qwen VoiceDesign
qwen3-tts-vd/.venv/bin/python scripts/podcast_generator.py \
  --script data/runs/2026-06-22/p5_trial_01/editorial/episode_script.json \
  --validation-report data/runs/2026-06-22/p5_trial_01/editorial/validation_report.json \
  --output data/runs/2026-06-22/p5_trial_01/audio/speech --backend qwen

# 2b. Qwen Base voice clone через подготовленные reference WAV
qwen3-tts-vd/.venv/bin/python scripts/podcast_generator.py \
  --script examples/tts_ab/host_consistency_script.json \
  --validation-report examples/tts_ab/host_consistency_validation.json \
  --output data/runs/tts_ab/qwen_clone_hosts_cpu --backend qwen_clone

# 3. WAV или MP3 сегменты → финальный MP3
python3 scripts/merge_podcast_audio.py \
  --input data/runs/2026-06-22/p5_trial_01/audio/speech \
  --output data/runs/2026-06-22/p5_trial_01/audio/episode.mp3

# 4. Архивировать завершённый run в vault/Episodes
python3 scripts/archive_episode.py \
  --run-dir data/runs/2026-06-22/p5_trial_01
```

`podcast_generator.py` принимает три контракта: JSON-массив строк из
`UXUI_Podcast`, JSON-массив реплик `{speaker, text}` и полный episode script с
`segments[].lines`. Параметры `--limit`, `--overwrite`, `--device`, `--dtype` и
`--model-id` позволяют контролировать стоимость и повторный запуск.

## Пайплайн

1. **report_builder.py collect** — RSS → `research/raw.json`
2. **report_builder.py report** — ranked JSON + readable report
3. **script_builder.py** — canonical `segments[].lines` script + validation report
4. **podcast_generator.py** — approved script → Qwen WAV segments + `audio_manifest.json`
5. **merge_podcast_audio.py** — WAV/MP3 segments → normalized MP3
6. **archive_episode.py** — completed run → `vault/Episodes/YYYY-MM-DD--version.md`

`iot_digest_podcast.py` is only a thin controller around those scripts. It writes
`run.json`, snapshots `config/*.yaml`, verifies outputs, and supports restart
with `--from` / `--to`.

## Зависимости

- Python 3.11+
- PyYAML
- jsonschema
- ffmpeg / ffprobe
- Qwen runtime из `qwen3-tts-vd/.venv`

## Ограничения

- Qwen VoiceDesign создаёт голос по описанию персонажа; тембр между репликами может немного меняться.
- Для стабильного голоса ведущих используйте `--backend qwen_clone`; он берёт WAV из `voice_ref`.
- Voice clone берёт готовые WAV из `qwen3-tts-vd/data/voice_refs/` по именам вида `host_maksim_ref.wav`, `host_anna_ref.wav`, `expert_ai_ref.wav`.
- `local-tech-podcast/` — legacy placeholder/reference folder, not runtime.
- RSS collector currently uses `--date` as run metadata/report label; it does not historical-filter feed entries.
