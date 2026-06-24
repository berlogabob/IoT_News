# Technical Specification MVP: Local Daily Russian Tech Podcast Pipeline

**Document:** `instructions_V4.md`  
**Status:** implementation specification for MVP  
**Target:** local-first daily podcast generation pipeline  
**Primary language of episodes:** Russian  
**Runtime:** Python 3.11+ managed with `uv`  
**Architecture:** modular monolith with independent restartable pipeline stages  
**Primary TTS baseline:** Qwen3-TTS  
**Experimental lightweight TTS adapter:** MOSS-TTS-Nano-100M  
**Publication:** out of scope for MVP

---

## 1. Purpose

Implement a local pipeline that creates a daily Russian-language podcast episode from technology news published during the previous calendar day.

The podcast is intended for technically literate listeners interested in:

- IoT and embedded systems;
- edge computing and on-device inference;
- AI, ML and local models;
- decentralized networks and distributed infrastructure;
- smart agriculture and sustainability;
- technology-related research, business and social implications.

Each episode must feel like a consistent recurring show rather than an audio digest. It must contain two permanent hosts and one invited expert selected according to the main topic of the episode.

---

## 2. MVP Outcome

A successful daily run produces:

```text
data/runs/YYYY-MM-DD/<version>/audio/episode.mp3
```

where `YYYY-MM-DD` is the date of the covered news, and `<version>` records the concrete script/model/post-processing variant.

The same run must also preserve:

```text
research/sources.json
research/articles/*.json
research/ranked_news.json
research/claims.json
editorial/episode_plan.json
editorial/episode_script.json
editorial/validation_report.json
audio/audio_manifest.json
audio/episode.mp3
archive/episode_metadata.json
vault/Episodes/YYYY-MM-DD--<version>.md
```

The pipeline must be inspectable, restartable and able to regenerate only the failed or edited stage.

---

## 3. MVP Scope

### 3.1 In scope

The MVP must:

1. collect candidate technology news for the previous day from configured sources;
2. save source metadata and URLs;
3. extract article text where possible and record extraction failures explicitly;
4. deduplicate and rank news by relevance, novelty and discussion value;
5. summarize selected articles in Russian;
6. extract important factual claims and produce safe spoken wording;
7. select one main story and three short items;
8. select exactly one expert guest by topic;
9. generate a structured episode plan;
10. generate a structured dialogue script in JSON;
11. validate the script before any speech synthesis;
12. synthesize each spoken line as a separate audio file;
13. assemble lines into one continuous episode;
14. normalize and export a final MP3;
15. write a readable archive note with sources and metadata;
16. support A/B comparison of TTS providers using the same script and voice references.

### 3.2 Out of scope

The MVP must not include:

- automatic Spotify, Apple Podcasts or other public distribution;
- production generation on GitHub-hosted Actions runners;
- multiple repositories or microservices;
- message queues or distributed orchestration;
- paid LLM or TTS APIs;
- real-time broadcasting;
- background music under speech;
- complex sound design;
- multiple guests in one episode;
- impersonation of real people or public figures;
- fully autonomous public release without human review;
- full investigative fact-checking of every article.

---

## 4. Architecture Decision: Modular Monolith with Pipeline Stages

### 4.1 Mandatory architecture

The MVP must be implemented as a **modular monolith**:

- one Git repository;
- one Python package;
- one CLI entry point;
- isolated functional modules;
- independent restartable pipeline stages;
- JSON contracts between stages;
- versioned episode-run directories on disk.

### 4.2 Forbidden MVP architecture

Do not implement the MVP as:

- separate repositories for collector, script generator, TTS or audio processing;
- microservices;
- Docker services connected through HTTP solely for internal stage separation;
- Kafka, RabbitMQ, Celery or any queue-based orchestration;
- a single monolithic script that cannot resume from saved artifacts.

### 4.3 Functional domains

The internal architecture must be divided into three main domains and shared infrastructure:

```text
Research Pipeline
  collect → extract → deduplicate/rank → summarize → verify claims

Editorial Pipeline
  choose story/guest → create plan → write script → validate script

Audio Pipeline
  synthesize speech → assemble lines → master/export audio

Archive Layer
  metadata → readable notes → topic/guest history
```

### 4.4 Contract-first separation

Modules must depend on stored data contracts, not on concrete model implementations.

Examples:

- replacing `Qwen3-TTS-12Hz-1.7B-Base` with `MOSS-TTS-Nano-100M` must not change `episode_script.json` or `audio_manifest.json` schemas;
- replacing the local LLM server must not change research, audio or archive file formats;
- adding a new source adapter must not require changes in editorial or audio stages.

---

## 5. Repository Structure

```text
project/
├── instructions_V4.md
├── README.md
├── pyproject.toml
├── .gitignore
├── src/
│   └── podcast/
│       ├── __init__.py
│       ├── cli.py
│       ├── pipeline.py
│       ├── research/
│       │   ├── __init__.py
│       │   ├── collector.py
│       │   ├── extractor.py
│       │   ├── deduplicator.py
│       │   ├── ranker.py
│       │   ├── summarizer.py
│       │   └── verifier.py
│       ├── editorial/
│       │   ├── __init__.py
│       │   ├── planner.py
│       │   ├── script_writer.py
│       │   ├── script_validator.py
│       │   └── characters.py
│       ├── audio/
│       │   ├── __init__.py
│       │   ├── interfaces.py
│       │   ├── voice_library.py
│       │   ├── tts_qwen.py
│       │   ├── tts_moss.py
│       │   ├── assembler.py
│       │   ├── mastering.py
│       │   └── exporter.py
│       ├── archive/
│       │   ├── __init__.py
│       │   ├── episode_note.py
│       │   └── topic_tracker.py
│       ├── schemas/
│       │   ├── models.py
│       │   └── validation.py
│       └── infrastructure/
│           ├── config.py
│           ├── filesystem.py
│           ├── llm_client.py
│           ├── logging.py
│           └── run_context.py
├── config/
│   ├── pipeline.yaml
│   ├── sources.yaml
│   ├── topics.yaml
│   ├── characters.yaml
│   └── audio.yaml
├── prompts/
│   ├── summarize_news.md
│   ├── extract_claims.md
│   ├── rank_news.md
│   ├── create_episode_plan.md
│   ├── create_episode_script.md
│   └── validate_episode_script.md
├── schemas/
│   ├── sources.schema.json
│   ├── article.schema.json
│   ├── ranked_news.schema.json
│   ├── claims.schema.json
│   ├── episode_plan.schema.json
│   ├── episode_script.schema.json
│   ├── validation_report.schema.json
│   └── audio_manifest.schema.json
├── data/
│   ├── voice_refs/
│   │   ├── host_maksim/
│   │   ├── host_anna/
│   │   ├── expert_ai/
│   │   ├── expert_science/
│   │   ├── expert_design/
│   │   ├── expert_engineering/
│   │   ├── expert_economics/
│   │   ├── expert_psychology/
│   │   ├── expert_history/
│   │   └── expert_ecology/
│   └── runs/
│       └── YYYY-MM-DD/
│           ├── v1_qwen/
│           └── v2_moss/
├── vault/
│   ├── Episodes/
│   ├── Topics/
│   ├── Sources/
│   └── Guests/
└── tests/
    ├── test_schemas.py
    ├── test_research_pipeline.py
    ├── test_script_validation.py
    ├── test_tts_interface.py
    └── test_audio_manifest.py
```

---

## 6. Data Storage Rules

### 6.1 Working files versus readable archive

Temporary and machine-produced working files must be stored under `data/runs/`.

The readable Obsidian-compatible archive under `vault/` must contain only curated notes and long-lived knowledge:

| Data type | Location |
|---|---|
| fetched URLs and extraction results | `data/runs/.../research/` |
| summaries and claims | `data/runs/.../research/` |
| plan, script and validation | `data/runs/.../editorial/` |
| speech lines and final audio | `data/runs/.../audio/` |
| approved voice references | `data/voice_refs/` |
| readable episode summary | `vault/Episodes/` |
| recurring topic tracking | `vault/Topics/` |
| source notes | `vault/Sources/` |
| guest appearance history | `vault/Guests/` |

Do not use the readable vault as a dump directory for temporary extraction or TTS artifacts.

### 6.2 Versioned episode runs

A completed episode version must not be overwritten silently.

```text
data/runs/2026-05-28/
├── v1_qwen/
├── v2_moss/
└── v3_edited_script_qwen/
```

Create a new version when changing any of the following:

- episode script after audio generation;
- TTS provider or model;
- approved voice reference;
- mastering configuration;
- major prompt/configuration affecting final output.

Each version must preserve a configuration snapshot and model identifiers.

### 6.3 Per-version directory layout

```text
data/runs/YYYY-MM-DD/<version>/
├── run.json
├── config_snapshot/
│   ├── pipeline.yaml
│   ├── sources.yaml
│   ├── topics.yaml
│   ├── characters.yaml
│   └── audio.yaml
├── research/
│   ├── sources.json
│   ├── articles/
│   ├── ranked_news.json
│   ├── summaries/
│   └── claims.json
├── editorial/
│   ├── episode_plan.json
│   ├── episode_script.json
│   └── validation_report.json
├── audio/
│   ├── speech/
│   ├── audio_manifest.json
│   ├── raw_episode.wav
│   ├── normalized_episode.wav
│   └── episode.mp3
└── archive/
    ├── episode_metadata.json
    ├── episode.md
    └── sources.md
```

---

## 7. Runtime and Dependencies

### 7.1 Python environment

Use Python 3.11+ managed by `uv`.

```bash
uv init
uv python install 3.11
uv venv
uv sync
brew install ffmpeg
```

Recommended baseline dependencies:

```toml
[project]
name = "local-tech-podcast"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "pydantic>=2.7",
  "typer>=0.12",
  "rich>=13.7",
  "pyyaml>=6.0",
  "httpx>=0.27",
  "feedparser>=6.0",
  "trafilatura>=1.8",
  "beautifulsoup4>=4.12",
  "python-dateutil>=2.9",
  "jsonschema>=4.22",
  "soundfile>=0.12",
  "pydub>=0.25",
  "pytest>=8.0"
]
```

TTS-specific dependencies must be isolated in optional dependency groups, because Qwen and MOSS can require different runtime stacks.

```toml
[project.optional-dependencies]
tts-qwen = []
tts-moss = []
```

The implementation must fill these groups after selecting the confirmed local installation path for the target machine.

### 7.2 Local LLM interface

All editorial LLM calls must pass through one adapter:

```text
src/podcast/infrastructure/llm_client.py
```

The default integration is an OpenAI-compatible local HTTP endpoint.

```yaml
llm:
  provider: openai_compatible
  base_url: "http://127.0.0.1:11434/v1"
  api_key: "local"
  model: "CHANGE_ME_LOCAL_MODEL"
  timeout_sec: 240
  temperature:
    summarize: 0.2
    claims: 0.1
    ranking: 0.2
    planning: 0.4
    script: 0.65
    validation: 0.1
```

The pipeline must allow replacement of Ollama, MLX/Hermes, LM Studio, vLLM or another local server without changing JSON contracts.

---

## 8. TTS Strategy and Replaceable Provider Interface

### 8.1 Baseline model strategy

The primary implementation path is Qwen3-TTS:

| Task | Model |
|---|---|
| one-time creation of ten fictional voices | `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` |
| baseline final daily synthesis from approved references | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` |
| optional faster draft synthesis | `Qwen/Qwen3-TTS-12Hz-0.6B-Base` |

The project requires custom stable Russian-speaking characters. Preset `CustomVoice` voices must not be the primary character strategy.

### 8.2 Experimental lightweight adapter

MOSS-TTS-Nano-100M must be supported as an optional experiment for daily speech generation:

| Task | Model / role |
|---|---|
| lightweight cloned-voice synthesis benchmark | `OpenMOSS-Team/MOSS-TTS-Nano-100M` |
| use case | draft generation or production candidate after A/B validation |
| limitation | it is not the default character voice-design workflow |

MOSS must use the same approved voice references and the same `episode_script.json` as the Qwen baseline. It can become the default daily generator only after audible Russian-language tests confirm sufficient pronunciation, voice stability and line-to-line consistency.

### 8.3 Provider interface

Both providers must implement the same internal protocol:

```python
from pathlib import Path
from typing import Protocol

class TTSProvider(Protocol):
    provider_id: str
    model_id: str

    def synthesize_line(
        self,
        *,
        text: str,
        speaker_id: str,
        reference_audio: Path,
        reference_text: str,
        output_path: Path,
        language: str = "Russian",
    ) -> "SynthesisResult": ...
```

Input contract:

- validated line from `episode_script.json`;
- approved `reference.wav` and `reference.txt` for the selected character;
- provider configuration snapshot.

Output contract:

- one WAV file per line;
- one item in `audio_manifest.json`;
- reproducible model/provider metadata.

### 8.4 TTS selection in configuration

```yaml
tts:
  provider: qwen
  language: Russian
  voice_refs_dir: data/voice_refs
  providers:
    qwen:
      final_model: "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
      draft_model: "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
      voice_design_model: "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
    moss:
      model: "OpenMOSS-Team/MOSS-TTS-Nano-100M"
      status: experimental
```

### 8.5 A/B test command requirement

The CLI must allow rendering the same script with different providers into separate versions:

```bash
uv run podcast tts --date 2026-05-28 --version v1_qwen --provider qwen
uv run podcast tts --date 2026-05-28 --version v2_moss --provider moss
uv run podcast compare-tts --date 2026-05-28 --versions v1_qwen v2_moss
```

Comparison metadata should record:

- provider and model ID;
- generation time;
- peak memory if available;
- failed/regenerated lines;
- manual listener assessment fields for pronunciation, naturalness, speaker similarity and artifacts.

---

## 9. Character and Voice Library

### 9.1 Character rules

The show has ten recurring fictional synthetic characters. A normal episode uses exactly three:

- `host_maksim`;
- `host_anna`;
- one topic-matched expert.

No random guest selection is permitted. Guest selection is deterministic from the main topic, with optional manual override.

### 9.2 Character catalog

| ID | Display name | Role | Primary expertise |
|---|---|---|---|
| `host_maksim` | Максим | permanent host | general moderation |
| `host_anna` | Анна | permanent host | questions and practical context |
| `expert_ai` | Алексей | guest | AI, local models, inference |
| `expert_science` | Ирина | guest | research, papers, evidence |
| `expert_design` | Марина | guest | design, culture, interfaces |
| `expert_engineering` | Сергей | guest | IoT, edge, hardware, embedded |
| `expert_economics` | Дмитрий | guest | economics, markets, infrastructure |
| `expert_psychology` | Елена | guest | adoption, behavior, trust |
| `expert_history` | Виктор | guest | society, regulation, history |
| `expert_ecology` | Ольга | guest | sustainability, smart agriculture |

### 9.3 `config/characters.yaml`

```yaml
characters:
  host_maksim:
    display_name: "Максим"
    role: host
    gender: male
    age: 35
    default_language: Russian
    voice_ref_dir: data/voice_refs/host_maksim
    voice_description: >
      Мужчина около тридцати пяти лет. Тёплый баритональный голос средней глубины,
      спокойная уверенная подача, очень хорошая русская дикция. Речь естественная,
      разговорная, без театральности. Темп средний, голос комфортный для длительного прослушивания.
    reference_text: >
      Здравствуйте. Сегодня мы попробуем спокойно разобраться в теме,
      вокруг которой обычно слишком много громких заявлений и слишком мало ясных объяснений.

  host_anna:
    display_name: "Анна"
    role: host
    gender: female
    age: 32
    default_language: Russian
    voice_ref_dir: data/voice_refs/host_anna
    voice_description: >
      Женщина около тридцати двух лет. Чистый естественный голос среднего регистра,
      мягкий, но уверенный. Чёткая русская дикция, живая интеллектуальная интонация,
      лёгкая доброжелательность. Темп немного быстрее среднего.
    reference_text: >
      Мне кажется, здесь особенно важно отделить то, что уже действительно работает,
      от обещаний, которые пока существуют только на уровне красивых презентаций.

  expert_ai:
    display_name: "Алексей"
    role: guest
    topics: [ai, edge]
    gender: male
    age: 29
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_ai
    voice_description: >
      Мужчина около двадцати девяти лет. Современный ясный голос среднего регистра,
      быстрый, но разборчивый темп. Аналитичная и увлечённая подача, без высокомерия.
    reference_text: >
      Когда мы говорим о современных моделях, важно различать демонстрационный эффект
      и способность технологии стабильно решать задачу в реальной работе.

  expert_science:
    display_name: "Ирина"
    role: guest
    topics: [science, ai]
    gender: female
    age: 40
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_science
    voice_description: >
      Женщина около сорока лет. Спокойный чистый голос немного пониженного регистра,
      точная академическая дикция. Манера речи сдержанная и вдумчивая.
    reference_text: >
      В научной работе хороший результат начинается не с красивого вывода,
      а с правильно поставленного вопроса и честного отношения к данным.

  expert_design:
    display_name: "Марина"
    role: guest
    topics: [design_culture]
    gender: female
    age: 37
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_design
    voice_description: >
      Женщина около тридцати семи лет. Выразительный тёплый голос среднего регистра,
      речь образная и наблюдательная, эмоционально живая, но профессиональная.
    reference_text: >
      Дизайн никогда не существует отдельно от поведения людей. Даже маленький
      визуальный выбор способен изменить восприятие всего продукта.

  expert_engineering:
    display_name: "Сергей"
    role: guest
    topics: [iot, edge, smart_agriculture]
    gender: male
    age: 48
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_engineering
    voice_description: >
      Мужчина около сорока восьми лет. Низкий практичный голос с лёгкой шероховатостью,
      спокойная приземлённая подача. Говорит размеренно и конкретно.
    reference_text: >
      На бумаге такое решение выглядит просто, но в реальном устройстве сразу возникают
      вопросы питания, охлаждения, надёжности и обслуживания.

  expert_economics:
    display_name: "Дмитрий"
    role: guest
    topics: [economics, decentralized_networks]
    gender: male
    age: 42
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_economics
    voice_description: >
      Мужчина около сорока двух лет. Ровный профессиональный голос среднего-низкого регистра,
      уверенная организованная речь, хороший контроль темпа и пауз.
    reference_text: >
      Проблема не в том, что технология дорогая сегодня. Вопрос в том, снизится ли её
      стоимость настолько, чтобы она стала устойчивой бизнес-моделью.

  expert_psychology:
    display_name: "Елена"
    role: guest
    topics: [psychology]
    gender: female
    age: 45
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_psychology
    voice_description: >
      Женщина около сорока пяти лет. Мягкий спокойный голос среднего регистра,
      тёплая внимательная интонация. Речь неторопливая, ясная и профессиональная.
    reference_text: >
      Люди редко сопротивляются переменам просто из упрямства. Чаще они пытаются
      сохранить ощущение контроля в ситуации, которую пока плохо понимают.

  expert_history:
    display_name: "Виктор"
    role: guest
    topics: [history_society, regulation]
    gender: male
    age: 60
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_history
    voice_description: >
      Мужчина около шестидесяти лет. Глубокий зрелый голос, немного суховатый тембр,
      размеренная речь и чёткие паузы. Подача спокойная и авторитетная.
    reference_text: >
      Мы часто считаем современные конфликты совершенно новыми, хотя их логика становится
      понятнее, если посмотреть на похожие процессы в прошлом.

  expert_ecology:
    display_name: "Ольга"
    role: guest
    topics: [smart_agriculture, sustainability]
    gender: female
    age: 28
    default_language: Russian
    voice_ref_dir: data/voice_refs/expert_ecology
    voice_description: >
      Женщина около двадцати восьми лет. Светлый энергичный голос, уверенная подача,
      темп немного выше среднего. Говорит о практических решениях без драматизации.
    reference_text: >
      Устойчивость начинается не с идеальных решений, а с понятных действий,
      которые можно повторять каждый день и масштабировать.
```

### 9.4 One-time voice creation workflow

1. Generate three to five candidate voices per character with the Qwen VoiceDesign model.
2. Listen manually and select one approved candidate per character.
3. Store the selected reference and exact spoken text:

```text
data/voice_refs/<speaker_id>/
├── reference.wav
├── reference.txt
├── voice_metadata.json
├── notes.md
└── candidates/
```

4. Use approved voice references for both Qwen Base and MOSS A/B synthesis tests.
5. Never overwrite an approved host voice automatically.

---

## 10. News Sources and Topic Mapping

### 10.1 `config/sources.yaml`

```yaml
sources:
  - id: arxiv
    type: arxiv
    enabled: true
    query_topics: [ai, edge, iot, smart_agriculture]

  - id: rss_blogs
    type: rss
    enabled: true
    feeds: []

  - id: reddit
    type: reddit
    enabled: false
    reason: "Enable only after a stable collection method is configured."

  - id: x
    type: x
    enabled: false
    reason: "Requires explicit access/setup; not required for MVP."

  - id: polymarket
    type: web_or_api
    enabled: false
    reason: "Potential trend signal; not a reliable primary news source for MVP."
```

The first working implementation should enable only sources that can be collected reliably and reproducibly.

### 10.2 `config/topics.yaml`

```yaml
topics:
  ai:
    label: "AI and local models"
    keywords: [AI, artificial intelligence, LLM, local model, inference, agent]
    guest: expert_ai

  science:
    label: "Research and evidence"
    keywords: [paper, preprint, benchmark, dataset, evaluation]
    guest: expert_science

  edge:
    label: "Edge computing"
    keywords: [edge, edge AI, on-device, embedded inference]
    guest: expert_engineering

  iot:
    label: "IoT and embedded systems"
    keywords: [IoT, ESP32, embedded, sensor, firmware, microcontroller]
    guest: expert_engineering

  smart_agriculture:
    label: "Smart agriculture and sustainability"
    keywords: [smart agriculture, precision agriculture, irrigation, soil sensor, sustainability]
    guest: expert_ecology

  decentralized_networks:
    label: "Decentralized networks"
    keywords: [decentralized, mesh network, peer-to-peer, DePIN, distributed infrastructure]
    guest: expert_economics

  design_culture:
    label: "Design and culture"
    keywords: [UX, interface, design, creative tools, culture]
    guest: expert_design

  psychology:
    label: "Adoption and behaviour"
    keywords: [adoption, behavior, trust, workplace, education]
    guest: expert_psychology

  history_society:
    label: "Society and regulation"
    keywords: [regulation, policy, public impact, society, history]
    guest: expert_history
```

---

## 11. Pipeline Configuration

### 11.1 `config/pipeline.yaml`

```yaml
project:
  language: ru
  timezone: Europe/Lisbon
  run_root: data/runs
  vault_root: vault

episode:
  target_duration_min: 20
  target_duration_max: 30
  short_news_count: 3
  main_story_count: 1
  guest_count: 1
  hosts: [host_maksim, host_anna]

pipeline:
  save_every_stage: true
  require_manual_review_before_tts: true
  stop_before_tts_if_validation_fails: true
  version_runs: true

llm:
  provider: openai_compatible
  base_url: "http://127.0.0.1:11434/v1"
  model: "CHANGE_ME_LOCAL_MODEL"
  timeout_sec: 240

tts:
  provider: qwen
  voice_refs_dir: data/voice_refs
  language: Russian
  providers:
    qwen:
      voice_design_model: "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
      final_model: "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
      draft_model: "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
    moss:
      model: "OpenMOSS-Team/MOSS-TTS-Nano-100M"
      status: experimental
```

### 11.2 `config/audio.yaml`

```yaml
audio:
  sample_rate: 44100
  channels: mono
  export_format: mp3
  bitrate: 128k
  loudness_lufs: -16
  true_peak_db: -1.0
  loudness_range: 11
  add_intro_sting: false
  add_outro_sting: false
  background_music: false
```

---

## 12. JSON Schemas and Data Contracts

All machine-readable files must validate against JSON Schema and equivalent Pydantic models. The schemas below are minimum required contracts; the implementation may add optional fields but must not remove required fields.

### 12.1 `schemas/sources.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "sources.schema.json",
  "type": "object",
  "required": ["news_date", "items"],
  "properties": {
    "news_date": {"type": "string", "format": "date"},
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["source_id", "source_type", "title", "url", "published_at", "collection_status"],
        "properties": {
          "source_id": {"type": "string"},
          "source_type": {"type": "string"},
          "title": {"type": "string", "minLength": 1},
          "url": {"type": "string", "format": "uri"},
          "published_at": {"type": ["string", "null"], "format": "date-time"},
          "discovered_at": {"type": "string", "format": "date-time"},
          "authors": {"type": "array", "items": {"type": "string"}},
          "raw_snippet": {"type": ["string", "null"]},
          "topic_candidates": {"type": "array", "items": {"type": "string"}},
          "collection_status": {"enum": ["collected", "failed", "skipped"]},
          "error": {"type": ["string", "null"]}
        }
      }
    }
  }
}
```

### 12.2 `schemas/article.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "article.schema.json",
  "type": "object",
  "required": ["source_id", "url", "title", "extraction"],
  "properties": {
    "source_id": {"type": "string"},
    "url": {"type": "string", "format": "uri"},
    "title": {"type": "string"},
    "published_at": {"type": ["string", "null"], "format": "date-time"},
    "extraction": {
      "type": "object",
      "required": ["status", "method", "text", "word_count", "error"],
      "properties": {
        "status": {"enum": ["success", "failed", "partial"]},
        "method": {"type": "string"},
        "text": {"type": ["string", "null"]},
        "word_count": {"type": "integer", "minimum": 0},
        "language": {"type": ["string", "null"]},
        "error": {"type": ["string", "null"]}
      }
    },
    "metadata": {"type": "object"}
  }
}
```

### 12.3 `schemas/claims.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "claims.schema.json",
  "type": "object",
  "required": ["news_date", "claims"],
  "properties": {
    "news_date": {"type": "string", "format": "date"},
    "claims": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "claim_id", "source_id", "claim_text", "claim_type", "source_url",
          "source_backed", "corroborated", "verification_status", "safe_script_wording"
        ],
        "properties": {
          "claim_id": {"type": "string"},
          "source_id": {"type": "string"},
          "claim_text": {"type": "string"},
          "claim_type": {
            "enum": ["numeric", "product_release", "research_result", "investment", "regulation", "security", "opinion", "interpretation"]
          },
          "source_url": {"type": "string", "format": "uri"},
          "source_backed": {"type": "boolean"},
          "corroborated": {"type": "boolean"},
          "verification_status": {"enum": ["source_backed", "source_backed_only", "corroborated", "unclear", "reject"]},
          "safe_script_wording": {"type": "string"},
          "notes": {"type": ["string", "null"]}
        }
      }
    }
  }
}
```

### 12.4 `schemas/episode_plan.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "episode_plan.schema.json",
  "type": "object",
  "required": ["episode_id", "news_date", "title", "hosts", "guest", "main_topic", "main_story", "short_news", "episode_structure"],
  "properties": {
    "episode_id": {"type": "string"},
    "news_date": {"type": "string", "format": "date"},
    "title": {"type": "string"},
    "target_duration_min": {"type": "integer", "minimum": 20, "maximum": 30},
    "hosts": {
      "type": "array",
      "prefixItems": [{"const": "host_maksim"}, {"const": "host_anna"}],
      "minItems": 2,
      "maxItems": 2
    },
    "guest": {"type": "string"},
    "main_topic": {"type": "string"},
    "main_story": {
      "type": "object",
      "required": ["source_id", "title", "url", "reason_for_selection"]
    },
    "short_news": {"type": "array", "maxItems": 3},
    "episode_structure": {"type": "array", "minItems": 5}
  }
}
```

### 12.5 `schemas/episode_script.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "episode_script.schema.json",
  "type": "object",
  "required": ["episode_id", "language", "title", "hosts", "guest", "estimated_duration_sec", "segments", "sources"],
  "properties": {
    "episode_id": {"type": "string"},
    "language": {"const": "ru"},
    "title": {"type": "string"},
    "hosts": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "string"}},
    "guest": {"type": "string"},
    "estimated_duration_sec": {"type": "integer", "minimum": 1200, "maximum": 1800},
    "segments": {
      "type": "array",
      "minItems": 5,
      "items": {
        "type": "object",
        "required": ["segment_id", "segment_type", "title", "lines"],
        "properties": {
          "segment_id": {"type": "string"},
          "segment_type": {"enum": ["intro", "short_news", "main_story_intro", "guest_discussion", "trend_watch", "watch_next", "outro"]},
          "title": {"type": "string"},
          "lines": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["line_id", "speaker", "text", "emotion", "pace", "pause_after_ms", "source_ids"],
              "properties": {
                "line_id": {"type": "string"},
                "speaker": {"type": "string"},
                "text": {"type": "string", "minLength": 1, "maxLength": 320},
                "emotion": {"enum": ["neutral", "calm", "curious", "concerned", "confident", "skeptical", "warm", "summary"]},
                "pace": {"enum": ["slow", "medium", "fast"]},
                "pause_after_ms": {"type": "integer", "minimum": 0, "maximum": 3000},
                "source_ids": {"type": "array", "items": {"type": "string"}}
              }
            }
          }
        }
      }
    },
    "sources": {"type": "array"}
  }
}
```

### 12.6 `schemas/validation_report.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "validation_report.schema.json",
  "type": "object",
  "required": ["episode_id", "status", "checks", "warnings", "errors"],
  "properties": {
    "episode_id": {"type": "string"},
    "status": {"enum": ["pass", "fail"]},
    "checks": {
      "type": "object",
      "required": ["valid_json", "valid_speakers", "only_one_guest", "all_claims_have_safe_wording", "line_length_ok", "duration_in_target_range"],
      "additionalProperties": {"type": "boolean"}
    },
    "warnings": {"type": "array", "items": {"type": "string"}},
    "errors": {"type": "array", "items": {"type": "string"}}
  }
}
```

### 12.7 `schemas/audio_manifest.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "audio_manifest.schema.json",
  "type": "object",
  "required": ["episode_id", "version", "tts_provider", "tts_model", "items"],
  "properties": {
    "episode_id": {"type": "string"},
    "version": {"type": "string"},
    "tts_provider": {"enum": ["qwen", "moss"]},
    "tts_model": {"type": "string"},
    "generation_started_at": {"type": "string", "format": "date-time"},
    "generation_finished_at": {"type": ["string", "null"], "format": "date-time"},
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["line_id", "speaker", "text", "wav_path", "generation_status", "retry_count"],
        "properties": {
          "line_id": {"type": "string"},
          "speaker": {"type": "string"},
          "text": {"type": "string"},
          "wav_path": {"type": "string"},
          "duration_sec": {"type": ["number", "null"], "minimum": 0},
          "generation_status": {"enum": ["pending", "success", "failed", "skipped"]},
          "retry_count": {"type": "integer", "minimum": 0},
          "error": {"type": ["string", "null"]}
        }
      }
    }
  }
}
```

---

## 13. Episode Format and Editorial Rules

### 13.1 Standard episode structure

| Segment | Target duration | Speakers |
|---|---:|---|
| Intro | 30–45 sec | hosts |
| Three short news items | 4–5 min | hosts |
| Main story setup | about 2 min | hosts |
| Guest discussion | 8–12 min | hosts + guest |
| Trend watch | 3–4 min | hosts |
| What to watch next | 1–2 min | hosts |
| Outro and source reminder | 30–45 sec | hosts |

### 13.2 Speaker balance

```yaml
hosts_total: 60-75%
guest_total: 25-40%
host_maksim_target: 35%
host_anna_target: 35%
guest_target: 30%
```

### 13.3 Guest-selection rule

- the pipeline must select the guest from `topics.yaml` using the main topic;
- the planner may accept a manual override;
- the script may not contain any other guest voice;
- the guest appears primarily in `guest_discussion` and optionally one short intro/outro line.

### 13.4 Language and style

The script must:

- be written in natural spoken Russian;
- remain intelligible to a listener with basic technical knowledge;
- keep technical terms in English when this is more natural (`edge`, `inference`, `benchmark`, `dataset`, `open weights`, `self-hosted`);
- avoid corporate press-release phrasing;
- avoid fake excitement and filler dialogue;
- avoid long unbroken monologues;
- use lines of approximately 80–220 characters where possible, never more than 320 characters.

### 13.5 Factual wording policy

The podcast may discuss unconfirmed news, but it must say what is known and what is claimed.

| Unsafe spoken wording | Required safe wording |
|---|---|
| “Модель снижает расход энергии на 40%.” | “Авторы заявляют о снижении расхода энергии на 40%.” |
| “Это доказывает...” | “Это указывает на...” |
| “Технология решит проблему.” | “Технология может помочь решить эту проблему.” |
| “Рынок изменится.” | “Если тенденция сохранится, рынок может измениться.” |

Any claim with status `unclear` or `reject` must not be spoken as factual information.

---

## 14. CLI Contract

### 14.1 Full run

```bash
uv run podcast run --date yesterday --version v1_qwen --provider qwen
```

### 14.2 Individual stages

```bash
uv run podcast init --date yesterday --version v1_qwen
uv run podcast collect --date yesterday --version v1_qwen
uv run podcast extract --date yesterday --version v1_qwen
uv run podcast rank --date yesterday --version v1_qwen
uv run podcast summarize --date yesterday --version v1_qwen
uv run podcast verify --date yesterday --version v1_qwen
uv run podcast plan --date yesterday --version v1_qwen
uv run podcast script --date yesterday --version v1_qwen
uv run podcast validate-script --date yesterday --version v1_qwen
uv run podcast tts --date yesterday --version v1_qwen --provider qwen
uv run podcast assemble --date yesterday --version v1_qwen
uv run podcast master --date yesterday --version v1_qwen
uv run podcast archive --date yesterday --version v1_qwen
```

### 14.3 Debug and regeneration commands

```bash
uv run podcast status --date yesterday --version v1_qwen
uv run podcast list-runs
uv run podcast inspect-script --date yesterday --version v1_qwen
uv run podcast regenerate-line --date yesterday --version v1_qwen --line-id line_0042 --provider qwen
uv run podcast rebuild-audio --date yesterday --version v1_qwen
uv run podcast compare-tts --date yesterday --versions v1_qwen v2_moss
```

All stage commands must support:

```text
--force
--skip-existing
--only-id
```

where technically meaningful.

---

## 15. Detailed Pipeline Stages

### Stage 0: Initialize versioned run

**Command**

```bash
uv run podcast init --date yesterday --version v1_qwen
```

**Responsibilities**

- resolve yesterday using `Europe/Lisbon` timezone;
- create versioned run directory;
- write `run.json`;
- copy configuration files into `config_snapshot/`;
- reject accidental overwrite unless `--force` is explicitly supplied.

**Acceptance criteria**

- all stage directories exist;
- run metadata contains news date, version and initial configuration hash;
- existing complete versions are not silently replaced.

---

### Stage 1: Collect candidate sources

**Command**

```bash
uv run podcast collect --date yesterday --version v1_qwen
```

**Output**

```text
research/sources.json
```

**Rules**

- collect only configured and enabled source adapters;
- keep publication time where available;
- record target date mismatch rather than silently dropping questionable records;
- store URL and source type for every item;
- record adapter errors explicitly.

**Acceptance criteria**

- every collected item validates against `sources.schema.json`;
- a normal daily run should target at least 20 candidates, but may proceed with fewer after warning;
- unavailable sources do not terminate the full run.

---

### Stage 2: Extract article content

**Command**

```bash
uv run podcast extract --date yesterday --version v1_qwen
```

**Output**

```text
research/articles/*.json
```

**Extraction order**

1. use structured source content when supplied by the adapter;
2. use RSS full content when available;
3. use `trafilatura` for public web pages;
4. use BeautifulSoup fallback;
5. mark the record as `failed` or `partial` if content cannot be reliably extracted.

**Acceptance criteria**

- extraction is attempted for every source item;
- every output validates against `article.schema.json`;
- errors and paywall/blocked cases are visible;
- no silent source loss.

---

### Stage 3: Deduplicate and rank

**Command**

```bash
uv run podcast rank --date yesterday --version v1_qwen
```

**Output**

```text
research/ranked_news.json
```

**Ranking factors**

- relevance to configured topics;
- novelty relative to other items in the same run;
- technical significance;
- practical impact;
- quality of source;
- suitability for spoken discussion.

**Acceptance criteria**

- duplicates are grouped or suppressed while retaining source references;
- one or more main-story candidates are marked;
- selection reasons are stored.

---

### Stage 4: Summarize selected news

**Command**

```bash
uv run podcast summarize --date yesterday --version v1_qwen
```

**Output**

```text
research/summaries/*.json
```

**Rules**

- summarize in Russian;
- preserve original links;
- explain why the story matters;
- expose uncertainties and source limitations;
- propose a podcast discussion angle.

**Acceptance criteria**

- each selected story has a usable Russian summary;
- risky factual claims are flagged for Stage 5.

---

### Stage 5: Extract and validate claims

**Command**

```bash
uv run podcast verify --date yesterday --version v1_qwen
```

**Output**

```text
research/claims.json
```

**Verification scope for MVP**

The system must explicitly process:

- numerical claims;
- model/product release statements;
- research results;
- investment amounts;
- regulatory or security statements;
- strong performance comparisons.

`source_backed = true` means the claim is present in the extracted source.  
`corroborated = true` means an independent second source supports it.

**Acceptance criteria**

- every important claim that may enter the script has `safe_script_wording`;
- rejected or unclear statements cannot be directly used as facts in the script.

---

### Stage 6: Plan episode and choose guest

**Command**

```bash
uv run podcast plan --date yesterday --version v1_qwen
```

**Output**

```text
editorial/episode_plan.json
```

**Rules**

- select one main story;
- select no more than three short news items;
- select exactly one topic-matched expert;
- allocate segment durations targeting 20–30 minutes;
- state why the main story and guest were selected.

**Acceptance criteria**

- exactly two hosts are listed;
- exactly one guest is listed;
- guest matches `topics.yaml` unless a manual override is recorded.

---

### Stage 7: Generate episode script

**Command**

```bash
uv run podcast script --date yesterday --version v1_qwen
```

**Output**

```text
editorial/episode_script.json
```

**Rules**

- output valid JSON only;
- use two permanent hosts and the selected guest only;
- use natural Russian speech;
- make lines TTS-friendly;
- reference source IDs where factual discussion occurs;
- use safe factual wording from `claims.json`;
- maintain the standard episode structure.

**Acceptance criteria**

- script validates against `episode_script.schema.json`;
- the predicted duration lies between 20 and 30 minutes;
- speaker proportion remains within allowed ranges.

---

### Stage 8: Validate script before synthesis

**Command**

```bash
uv run podcast validate-script --date yesterday --version v1_qwen
```

**Output**

```text
editorial/validation_report.json
```

**Blocking checks**

- valid JSON Schema;
- valid speaker IDs;
- only one guest;
- no empty spoken text;
- line length maximum respected;
- claims have safe wording and source IDs;
- duration target respected;
- no unsupported absolute claim is present.

**Acceptance criteria**

- `status` must be `pass` before TTS can run;
- failed validation stops synthesis.

---

### Stage 9: Generate line audio through TTS provider

**Command**

```bash
uv run podcast tts --date yesterday --version v1_qwen --provider qwen
```

or experimental:

```bash
uv run podcast tts --date yesterday --version v2_moss --provider moss
```

**Output**

```text
audio/speech/*.wav
audio/audio_manifest.json
```

**Rules**

- synthesize one WAV file per line;
- use the approved reference assets for the matching speaker;
- record provider and model ID;
- skip already successful line files unless regeneration is requested;
- allow individual-line regeneration;
- do not assemble final audio while required lines are missing.

**Acceptance criteria**

- manifest line count equals script line count;
- every successful entry points to an existing WAV file;
- no line uses a mismatched speaker reference.

---

### Stage 10: Assemble episode

**Command**

```bash
uv run podcast assemble --date yesterday --version v1_qwen
```

**Output**

```text
audio/raw_episode.wav
```

**Rules**

- order WAVs exactly according to the script;
- apply `pause_after_ms` values;
- convert fragments to a common sample rate/channel layout before concatenation;
- use no background music in MVP;
- optional intro/outro stings remain disabled by default.

**Acceptance criteria**

- the entire line sequence is present once and in order;
- raw duration is approximately consistent with planned duration.

---

### Stage 11: Master and export MP3

**Command**

```bash
uv run podcast master --date yesterday --version v1_qwen
```

**Output**

```text
audio/normalized_episode.wav
audio/episode.mp3
```

**Target format**

```yaml
sample_rate: 44100
channels: mono
bitrate: 128k
loudness_lufs: -16
true_peak_db: -1.0
```

**Suggested ffmpeg normalization baseline**

```bash
ffmpeg -i raw_episode.wav \
  -af loudnorm=I=-16:TP=-1.0:LRA=11 \
  normalized_episode.wav

ffmpeg -i normalized_episode.wav \
  -codec:a libmp3lame -b:a 128k -ar 44100 -ac 1 \
  episode.mp3
```

The implementation may replace this with a two-pass EBU R128 workflow while preserving configuration targets.

**Acceptance criteria**

- final MP3 exists;
- no clipping is detected;
- final duration is 20–30 minutes unless explicitly overridden;
- output parameters match configured audio profile.

---

### Stage 12: Archive episode

**Command**

```bash
uv run podcast archive --date yesterday --version v1_qwen
```

**Output**

```text
archive/episode_metadata.json
archive/episode.md
archive/sources.md
vault/Episodes/YYYY-MM-DD--v1_qwen.md
```

**Episode note must include**

- title;
- covered news date;
- generation date;
- version;
- TTS provider/model;
- audio path;
- duration;
- hosts and guest;
- main topic;
- readable summary;
- source links;
- known uncertainties and validation notes.

---

## 16. Prompt Requirements

All prompts must be stored under `prompts/` and version-controlled.

Each prompt must state:

- task;
- input artifact(s);
- output schema;
- language requirements;
- prohibited behaviour;
- factual and style constraints.

### Required constraints for `create_episode_script.md`

```markdown
Generate a Russian-language podcast script as valid JSON only.

Use exactly two hosts: host_maksim and host_anna.
Use exactly one selected guest from the episode plan.
The guest must not appear as a general co-host.
Hosts together must speak approximately 60–75% of the episode.
The guest must speak approximately 25–40% of the episode.
Use the safe_script_wording values from verified claims.
Do not invent sources, figures, products, quotes or research conclusions.
Do not write Markdown in spoken line text.
Keep each spoken line no longer than 320 characters.
Write natural conversational Russian suitable for TTS.
```

---

## 17. Error Handling and Resume Rules

### 17.1 Global rules

- never silently discard a failed record;
- store stage errors in JSON outputs and logs;
- make every stage restartable from its input artifacts;
- do not rerun completed upstream stages when only downstream output fails;
- prevent TTS when script validation fails;
- prevent assembly when required line audio is missing.

### 17.2 Resume behaviour

Examples:

```bash
uv run podcast extract --date yesterday --version v1_qwen --skip-existing
uv run podcast tts --date yesterday --version v1_qwen --only-id line_0042 --force
uv run podcast master --date yesterday --version v1_qwen --force
```

### 17.3 Run status

`run.json` must hold current status:

```json
{
  "run_id": "2026-05-28--v1_qwen",
  "news_date": "2026-05-28",
  "version": "v1_qwen",
  "status": "script_validated",
  "completed_stages": ["init", "collect", "extract", "rank", "summarize", "verify", "plan", "script", "validate-script"],
  "failed_stage": null,
  "tts_provider": "qwen",
  "tts_model": "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
}
```

---

## 18. Tests

### 18.1 Required automated tests

```bash
uv run pytest
```

Required test groups:

| Test group | Required checks |
|---|---|
| JSON schemas | example artifacts validate; invalid artifacts fail |
| run versioning | completed version cannot be overwritten silently |
| speaker validation | unknown speaker fails; more than one guest fails |
| claim safety | unsafe/unclear claim cannot pass into final script unchecked |
| duration | scripts outside 20–30 minutes fail validation |
| TTS provider interface | Qwen and MOSS adapters return the same manifest shape |
| audio manifest | each script line corresponds to exactly one audio entry |
| assembly | output line order matches script order |

### 18.2 Manual audio review for TTS selection

Before selecting a default production TTS provider, run a controlled listening test using the same script and approved reference voices.

Review fields:

```yaml
pronunciation_ru: 1-5
technical_terms: 1-5
speaker_similarity: 1-5
speaker_distinctness: 1-5
naturalness: 1-5
artifacts: 1-5
generation_speed: measured
memory_pressure: observed
selected_for_daily_use: true|false
notes: ""
```

Qwen remains the default provider until MOSS receives a sufficient evaluation on real podcast fragments.

---

## 19. Acceptance Criteria

The MVP is complete only when all criteria below are met.

### 19.1 Functional acceptance

- one CLI command creates a complete local episode from an initialized daily run;
- each pipeline stage is independently runnable;
- each stage saves validated artifacts to disk;
- final MP3 is generated;
- episode duration is between 20 and 30 minutes;
- each episode uses exactly two hosts and exactly one topic-matched guest;
- the final readable archive note is written.

### 19.2 Editorial acceptance

- the episode follows the standard repeated structure;
- the dialogue sounds conversational and not like bullet-point narration;
- the guest is used for the main topic only;
- all important factual claims have safe wording;
- sources are retained and visible in archive metadata.

### 19.3 Audio acceptance

- host voices remain recognizably stable across episodes;
- guest voices are clearly distinguishable from hosts;
- each failed line can be regenerated independently;
- final MP3 loudness is consistent and free from obvious clipping;
- TTS model/provider identity is recorded per version.

### 19.4 Technical acceptance

- project runs locally through `uv`;
- no paid APIs are required;
- architecture is a modular monolith, not microservices;
- JSON contracts decouple stages;
- Qwen baseline works end-to-end;
- MOSS adapter, if implemented, does not alter editorial or manifest contracts;
- public distribution and automation are not required for MVP completion.

---

## 20. Implementation Order

Implement in the following order:

1. create repository layout and `uv` project;
2. implement Pydantic models and JSON Schema validation;
3. implement run versioning and file storage conventions;
4. create `characters.yaml` and voice-reference folders;
5. generate and approve the ten Qwen VoiceDesign character references;
6. implement Qwen TTS provider interface and a minimal one-line synthesis test;
7. implement article collection and extraction for the first reliable sources;
8. implement ranking, summaries and claims artifacts;
9. implement episode plan and script generation;
10. implement blocking script validation;
11. implement per-line speech generation and manifest;
12. implement assembly and mastering;
13. implement archive output;
14. create one full manual-review Qwen episode;
15. implement MOSS adapter and render the same episode as a separate version;
16. perform A/B evaluation and decide whether MOSS is draft-only or eligible for daily generation;
17. only after stable local episodes, consider RSS and scheduling.

---

## 21. Post-MVP Roadmap

### Phase 2: Trend memory and stronger sourcing

- recurring topic tracking across days;
- source reliability scoring;
- better duplicate/event clustering;
- cross-source corroboration of key claims;
- a segment for recurring weekly trends.

### Phase 3: RSS and distribution preparation

- RSS feed generation;
- cover art and episode metadata;
- RSS validation;
- static hosting or local hosting strategy;
- manual platform submission.

### Phase 4: Automation

- local scheduler or system service;
- notification when a daily episode is ready;
- optional self-hosted GitHub runner;
- optional Telegram delivery.

### Phase 5: Audio polish

- intro and outro branding;
- transition sounds;
- pronunciation overrides and dictionary;
- character-specific pace tuning;
- optional background mix only after speech quality is stable.

---

## 22. Security, Ethics and Licensing

### 22.1 Voice policy

- use fictional synthetic podcast characters only;
- do not clone a real private person's voice without explicit permission;
- do not imitate public figures;
- do not present synthetic speakers as real human experts.

### 22.2 Source policy

- preserve original article URLs and attribution;
- store extracted text locally for processing/debugging only;
- do not republish full copyrighted article text as public episode notes;
- clearly distinguish reporting, company claims and LLM interpretation.

### 22.3 Model/licensing gate before publication

Before any public publication, verify the current license and redistribution terms of:

- Qwen3-TTS models used by the project;
- MOSS-TTS-Nano if used in exported production episodes;
- the selected local LLM;
- intro/outro assets;
- source text storage and quotation practices;
- any hosting or feed distribution service.

---

## 23. Non-Negotiable Rules

1. MVP is a modular monolith with independent stages.
2. Separate repositories and microservices are not allowed for MVP.
3. Every machine-readable stage output is JSON and schema-validated.
4. Completed episode versions are not silently overwritten.
5. Two permanent hosts and exactly one topic-matched guest are used in a normal episode.
6. Approved voice references are stable assets and are not regenerated daily.
7. Qwen is the baseline TTS workflow for character creation and first full production test.
8. MOSS is an optional interchangeable TTS adapter and must be evaluated on identical scripts before adoption.
9. Invalid scripts never enter TTS generation.
10. Unsupported claims never sound like established facts.
11. Working files remain outside the readable archive vault.
12. Public release and automated distribution are deferred until local quality is stable.

---

## 24. Definition of Done

The MVP is done when the following command succeeds locally:

```bash
uv run podcast run --date yesterday --version v1_qwen --provider qwen
```

and produces a listenable Russian-language podcast episode with:

```text
data/runs/YYYY-MM-DD/v1_qwen/audio/episode.mp3
```

plus validated preserved artifacts:

```text
data/runs/YYYY-MM-DD/v1_qwen/research/sources.json
data/runs/YYYY-MM-DD/v1_qwen/research/articles/*.json
data/runs/YYYY-MM-DD/v1_qwen/research/ranked_news.json
data/runs/YYYY-MM-DD/v1_qwen/research/claims.json
data/runs/YYYY-MM-DD/v1_qwen/editorial/episode_plan.json
data/runs/YYYY-MM-DD/v1_qwen/editorial/episode_script.json
data/runs/YYYY-MM-DD/v1_qwen/editorial/validation_report.json
data/runs/YYYY-MM-DD/v1_qwen/audio/audio_manifest.json
data/runs/YYYY-MM-DD/v1_qwen/archive/episode_metadata.json
vault/Episodes/YYYY-MM-DD--v1_qwen.md
```

The final episode must:

- be in Russian;
- last 20–30 minutes;
- use stable voices for Максим and Анна;
- use one relevant expert guest;
- preserve sources and safe factual wording;
- be generated locally without paid APIs;
- be reproducible through stored versioned artifacts;
- allow a second TTS rendering as `v2_moss` without changing the editorial pipeline.

---

## 25. Official Model References for Implementation Verification

Before implementing TTS adapters, verify installation commands, package requirements, model availability and licenses against the official upstream resources:

- Qwen3-TTS official repository: `https://github.com/QwenLM/Qwen3-TTS`
- MOSS-TTS-Nano official repository: `https://github.com/OpenMOSS/MOSS-TTS-Nano`
- MOSS-TTS family repository: `https://github.com/OpenMOSS/MOSS-TTS`

Do not copy third-party installation assumptions into production code without checking official documentation for the selected environment.
