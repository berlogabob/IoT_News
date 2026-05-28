# IoT News — Daily Digest Podcast

Автоматический дайджест новостей IoT и AI с генерацией подкаста.

## Структура

```
scripts/
├── iot_digest_podcast.py      # Главный пайплайн
├── report_builder.py           # Сбор новостей из RSS
├── podcast_generator.py        # Синтез речи (Edge TTS)
└── merge_podcast_audio.py      # Склейка MP3 сегментов

config/                         # Конфигурации
output/                         # Временные файлы (артефакты)
```

## Запуск

```bash
# Полный пайплайн (новости → подкаст → Telegram)
python3 scripts/iot_digest_podcast.py

# Только сбор новостей
python3 scripts/report_builder.py

# Только синтез диалога
python3 scripts/podcast_generator.py --script dialogue.json --output output/
```

## Пайплайн

1. **report_builder.py** — собирает RSS из IoT/AI источников → `report.md`
2. **iot_digest_podcast.py** — читает отчёт, генерирует диалог (LLM или fallback)
3. **podcast_generator.py** — синтезирует речь через Edge TTS (DmitryNeural + SvetlanaNeural)
4. **merge_podcast_audio.py** — склеивает сегменты в один MP3
5. Отправка в Telegram

## Зависимости

- Python 3.11+
- edge-tts
- anthropic (опционально, для LLM диалога)

## Ограничения

- Edge TTS не поддерживает SSML — текст передаётся как plain text
- Edge TTS не поддерживает кириллицу в англо-параметрах — только латиница в SSML тегах
- Только 2 русских голоса: DmitryNeural, SvetlanaNeural
