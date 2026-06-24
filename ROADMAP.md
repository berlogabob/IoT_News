# IoT News Improvement Roadmap

Source of truth: `instructions_V4.md`. This file is only the short working map.

Принцип: каждый этап читает один сохранённый артефакт, пишет следующий и может
быть повторён отдельно. Скрытого состояния между этапами нет.

## 0. Базовая линия — готово

| Управление | Значение |
|---|---|
| Input | текущие RSS, `config/characters.yaml`, JSON-скрипт |
| Command | `podcast_generator.py --dry-run` |
| Output | проверенный план синтеза |
| Config | backend, speaker aliases, model, device, dtype, max line length |
| Gate | неизвестный speaker, пустой текст и слишком длинная реплика останавливают запуск |

## 1. Сбор новостей — стабилизировать

| Управление | Значение |
|---|---|
| Input | `config/sources.yaml`, дата |
| Command | `report_builder.py` |
| Output | `runs/<date>/raw.json` |
| Config | URL, лимит статей, timeout |
| Gate | JSON не пустой; у каждой записи есть title, source и link |

Сделать: перенести хардкод источников из `report_builder.py` в один YAML и
исправить дедупликацию в `src/news_collector.py`. Не добавлять базу данных до
появления реальной истории запусков.

## 2. Отбор и отчёт — сделать детерминированным

| Управление | Значение |
|---|---|
| Input | `runs/<date>/raw.json` |
| Command | `report_builder.py --input ... --output ...` |
| Output | `runs/<date>/report.md` и `ranked.json` |
| Config | topic weights, число AI/IoT новостей, минимальная длина summary |
| Gate | нет дублей; каждая опубликованная новость содержит исходную ссылку |

Сделать: отделить сбор от построения отчёта. Существующий ручной `ENRICH`
оставить только как временный fallback и удалить после появления надёжного
извлечения текста.

## 3. Сценарий — единый контракт

| Управление | Значение |
|---|---|
| Input | `report.md` или `ranked.json` |
| Command | отдельный `script` stage |
| Output | `episode_script.json` |
| Config | hosts, guest, число реплик, язык, max chars |
| Gate | валидные speakers; ссылки claims → source IDs; ручное подтверждение перед TTS |

Сделать: выбрать один формат `segments[].lines` и конвертировать старые
`host_a/host_b` при чтении. Не поддерживать параллельно несколько внутренних
схем после миграции.

## 4. TTS — реализовано

| Управление | Значение |
|---|---|
| Input | любой поддерживаемый JSON script + `config/characters.yaml` |
| Command | `podcast_generator.py --backend qwen` |
| Output | numbered MP3/WAV segments + `audio_manifest.json` |
| Config | provider, model ID, device, dtype, voice descriptions, line limit |
| Gate | dry-run проходит; каждый manifest item имеет существующий audio path |

Готово: UXUI-подход Qwen VoiceDesign, dry-run, `--limit`, resume/overwrite и
manifest. Qwen остаётся выбранным backend; OmniVoice можно скачать и проверить позже.

## 5. Сборка и mastering — реализовано минимально

| Управление | Значение |
|---|---|
| Input | каталог MP3 или WAV сегментов |
| Command | `merge_podcast_audio.py --input ... --output ...` |
| Output | `episode.mp3` |
| Config | пока фиксировано: -16 LUFS, -1 dB peak, 128k |
| Gate | ffmpeg exit 0; output существует и не пустой |

Следующее улучшение: вынести loudness/bitrate в CLI только если понадобится
второй профиль экспорта. Музыку, intro sting и сложный sound design не добавлять
до готового стабильного речевого выпуска.

## 6. Запускаемый stage controller — следующий приоритет

| Управление | Значение |
|---|---|
| Input | `--date`, `--from`, `--to`, `--run-dir` |
| Command | один тонкий CLI, вызывающий существующие скрипты |
| Output | `run.json` со status и путями артефактов |
| Config | только пути команд и stage timeouts |
| Gate | stage считается готовым по проверке output, а не по пустому checkpoint |

Сделать: заменить hardcoded `/tmp` в `iot_digest_podcast.py`. Не переносить
placeholder-архитектуру из `local-tech-podcast`: там много команд без реализации.

## 7. Локальный архив — после стабильного audio gate

| Управление | Значение |
|---|---|
| Input | `episode.mp3`, report, script, manifest |
| Command | `archive` |
| Output | versioned run folder + `vault/Episodes/YYYY-MM-DD--<version>.md` |
| Config | vault path |
| Gate | archive note contains metadata, sources and final audio path |

Публикация и Telegram — вне MVP по `instructions_V4.md`.

## Порядок выполнения

1. Закончить этапы 1–3 и получить стабильный `episode_script.json`.
2. Провести Qwen A/B smoke на одном 10-репличном script.
3. Выбрать голоса; если нужен Base cloning, использовать только готовые samples.
4. Реализовать stage controller без новых framework-зависимостей.
5. После трёх успешных запусков подключить локальный архив.
