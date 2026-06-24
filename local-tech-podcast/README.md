# Local Russian Tech Podcast Pipeline

A modular monolith Python application for generating Russian tech podcasts with integrated LLM and TTS, with validation before synthesis.

## Quick Start

### Installation

```bash
cd local-tech-podcast
uv venv
uv venv --with py311
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install typer rich pyyaml jsonschema pydantic soundfile pydub trafilatura beautifulsoup4 httpx feedparser pytest
```

### Setup Local LLM and TTS

```bash
# Start Ollama with Qwen model
ollama run qwen-3

# Install Qwen-TTS in models directory
cd models/Qwen/Qwen3-TTS-12Hz-1.7B-Base
uv venv
uv venv --with py311
pip install soundfile torch safetensors
# Run inference for voice design
uv run python voice_design.py
```

### Run Full Pipeline

```bash
# Full pipeline run (all stages)
python -m podcast_cli.run --date 2026-05-28 --version v1_qwen

# Single stage (regenerate only failed stage)
python -m podcast_cli.collect --date 2026-05-28 --version v1_qwen
python -m podcast_cli.extract --date 2026-05-28 --version v1_qwen
python -m podcast_cli.rank --date 2026-05-28 --version v1_qwen
# ... etc
```

## Project Structure

```
local-tech-podcast/
├── podcast_cli/
│   └── __init__.py          # CLI entry point
├── config/
│   ├── pipeline.yaml        # Main pipeline config
│   ├── sources.yaml         # News source configuration
│   ├── topics.yaml          # Topic definitions
│   ├── characters.yaml      # Character/voice profiles
│   ├── audio.yaml           # Audio processing settings
│   └── llm.yaml             # LLM configuration
├── data/
│   └── runs/
│       └── YYYY-MM-DD/
│           ├── v1_qwen/     # Episode version directories
│           ├── v2_moss/     # Alternative TTS version
│           │   └── research/
│           │   ├── editorial/
│           │   └── audio/
│           ├── v3_edited/   # Edited version
├── vault/                    # Readable archive (Obsidian format)
│   ├── Episodes/
│   ├── Topics/
│   ├── Sources/
│   └── Guests/
└── README.md
```

## Pipeline Stages

### 1. `podcast_cli.init`
Initialize a new versioned run directory with:
- Run metadata (JSON)
- Configuration snapshot
- Stage directories

### 2. `podcast_cli.collect`
Collect news from configured sources:
- ArXiv API
- RSS feeds
- Web scraping

### 3. `podcast_cli.extract`
Extract article content:
- Use trafilatura for web scraping
- BeautifulSoup as fallback
- Validate extracted content

### 4. `podcast_cli.rank`
Rank news by:
- Relevance to topics
- Novelty
- Discussion value
- Source quality

### 5. `podcast_cli.summarize`
Summarize selected articles:
- Russian language
- Preserve links
- Flag uncertainties

### 6. `podcast_cli.verify`
Extract and validate claims:
- Numerical claims
- Research results
- Release statements
- Investment figures

### 7. `podcast_cli.plan`
Create episode structure:
- Select main story
- Choose 3 short news items
- Match expert guest to topic

### 8. `podcast_cli.script`
Generate dialogue script:
- JSON format with segments
- Speaker assignments
- Emotional markers
- Duration estimation

### 9. `podcast_cli.validate-script`
Validate script against rules:
- Valid JSON
- Speaker consistency
- Line length limits
- Duration range (20-30 min)
- Safe claim wording

### 10. `podcast_cli.tts`
Generate speech:
- Qwen or MOSS TTS
- Voice cloning
- Per-line audio generation
- Manifest creation

### 11. `podcast_cli.assemble`
Assemble audio:
- Concatenate WAV files
- Apply pauses
- Common sample rate

### 12. `podcast_cli.master`
Master audio:
- Normalize loudness (-16 LUFS)
- Peak control
- Export as MP3 (128k)

### 13. `podcast_cli.archive`
Create archive:
- Episode metadata
- Source links
- Episode summary
- Readable note

## Output Structure

Each version creates:

```
data/runs/YYYY-MM-DD/v1_qwen/
├── run.json                     # Run metadata
├── context.json                  # Pipeline context
├── config_snapshot/              # Config snapshot
├── research/
│   ├── sources.json              # Collected sources
│   ├── articles/
│   │   ├── article1.json
│   │   ├── article2.json
│   ├── ranked_news.json          # Ranked list
│   ├── summaries/
│   │   └── summary1.json
│   └── claims.json               # Extracted claims
├── editorial/
│   ├── episode_plan.json         # Episode plan
│   ├── episode_script.json       # Dialogue script
│   └── validation_report.json    # Validation result
├── audio/
│   ├── speech/
│   │   ├── line1.wav
│   │   └── ...
│   ├── audio_manifest.json       # TTS manifest
│   ├── raw_episode.wav           # Raw assembled audio
│   ├── normalized_episode.wav    # Mastered WAV
│   └── episode.mp3                # Final MP3
└── archive/
    ├── episode_metadata.json
    ├── episode.md                 # Episode note
    └── sources.md                 # Source list
```

## CLI Usage

```bash
# Full pipeline (convenience command)
python -m podcast_cli.cli run --date 2026-05-28 --version v1_qwen

# Manual stage control
python -m podcast_cli.cli init 2026-05-28 v1_qwen
python -m podcast_cli.cli collect 2026-05-28 v1_qwen
python -m podcast_cli.cli extract 2026-05-28 v1_qwen

# Debug
python -m podcast_cli.cli status 2026-05-28 v1_qwen

# A/B test
python -m podcast_cli.cli tts 2026-05-28 v1_qwen qwen
python -m podcast_cli.cli tts 2026-05-28 v2_moss moss
python -m podcast_cli.cli compare-tts 2026-05-28 v1_qwen v2_moss
```

## Requirements

### Base Dependencies
- Python 3.11+
- typer
- rich
- pyyaml
- jsonschema
- pydantic
- soundfile
- pydub
- trafilatura
- beautifulsoup4
- httpx
- feedparser

### TTS Dependencies (Qwen)
- torch
- safetensors
- soundfile

### LLM Server
- Ollama (local Qwen-3 model)

## Voice References

Created 10 fictional characters:
- `host_maksim` (35, baritone)
- `host_anna` (32, soft voice)
- `expert_ai` (29)
- `expert_science` (40)
- `expert_design` (37)
- `expert_engineering` (48)
- `expert_economics` (42)
- `expert_psychology` (45)
- `expert_history` (60)
- `expert_ecology` (28)

Voice design requires 3-5 candidates per character before selection.

## A/B Testing

Compare Qwen and MOSS TTS on same script:

```bash
# Generate both versions
python podcast_cli.py tts --date 2026-05-28 --version v1_qwen --provider qwen
python podcast_cli.py tts --date 2026-05-28 --version v2_moss --provider moss

# Compare
python podcast_cli.py compare-tts --date 2026-05-28 --versions v1_qwen v2_moss
```

## Validation Rules

Scripts must pass all checks:
- Valid JSON
- Exactly 2 hosts
- Exactly 1 guest
- Line length ≤ 320 chars
- Duration 20-30 min (1200-1800 sec)
- Safe claim wording
- Valid speaker IDs

## License

MIT - MIT License

## Author

Sounding Doubts Team
