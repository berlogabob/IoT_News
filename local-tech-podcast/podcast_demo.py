#!/usr/bin/env python3
"""
Podcast Pipeline - Main Orchestrator

Demonstrates a complete podcast episode generation from scratch.
"""

import sys
from pathlib import Path
import json
from datetime import datetime

# Add current directory to path for root-level scripts
SCRIPT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(SCRIPT_DIR))

# Use absolute paths
RUNS_DIR = SCRIPT_DIR / "data" / "runs"
VAULT_DIR = SCRIPT_DIR / "vault"

print(__doc__)

# Import modules that are at the root level (older style)
from research_pipeline import ResearchPipeline
from audio_pipeline import AudioPipeline
from archive_pipeline import ArchivePipeline
from editorial_pipeline import EditorialPipeline


def create_full_episode(date: str, version: str, provider: str = "qwen"):
    """Generate a complete podcast episode."""
    
    print(f"\n{'=' * 60}")
    print(f"🎙️  Generating podcast: {date} ({version})")
    print(f"   Provider: {provider}")
    print(f"{'=' * 60}\n")
    
    run_dir = RUNS_DIR / date / version
    
    # --- Stage 1: Initialize ---
    print("[1/12] Initializing run...")
    ResearchPipeline(date, version).init()
    AudioPipeline(date, version, provider).init()
    EditorialPipeline(date, version).init()
    ArchivePipeline(date, version).init()
    
    # --- Stage 2: Research ---
    print("\n[2/12] Collecting news...")
    sources_data = {
        "news_date": date,
        "items": []
    }
    
    sources_data["items"].append({
        "source_id": "arxiv_001",
        "source_type": "arxiv",
        "url": "https://arxiv.org/abs/2503.00001",
        "title": "AI in Local Education",
        "published_at": "2026-05-27T14:30:00Z"
    })
    sources_data["items"].append({
        "source_id": "arxiv_002",
        "source_type": "arxiv",
        "url": "https://arxiv.org/abs/2503.00002",
        "title": "Edge Computing Advances",
        "published_at": "2026-05-27T16:45:00Z"
    })
    sources_data["items"].append({
        "source_id": "arxiv_003",
        "source_type": "arxiv",
        "url": "https://arxiv.org/abs/2503.00003",
        "title": "IoT Sensors in Smart Farming",
        "published_at": "2026-05-28T10:00:00Z"
    })
    sources_data["items"].append({
        "source_id": "arxiv_004",
        "source_type": "arxiv",
        "url": "https://arxiv.org/abs/2503.00004",
        "title": "Local Model Inference on Edge",
        "published_at": "2026-05-27T09:15:00Z"
    })
    
    ResearchPipeline(date, version).collect_sources(sources_data)
    print(f"   ✓ Collected {len(sources_data['items'])} sources")
    
    # Simulate extraction
    print("\n[2/12] Extracting article content...")
    for item in sources_data["items"]:
        ResearchPipeline(date, version).extract_article(
            item["source_id"], item["url"]
        )
    print("   ✓ Extracted articles")
    
    # Simulate ranking
    print("\n[2/12] Ranking news...")
    ranked = ResearchPipeline(date, version).rank_news(sources_data["items"])
    print(f"   ✓ Ranked {len(ranked)} items")
    
    # Select main story and short news
    main_story = ranked[0]
    short_news = ranked[1:4]
    
    # Simulate summaries
    print("\n[2/12] Creating summaries...")
    for item in ranked:
        ResearchPipeline(date, version).create_summaries(
            item["url"], "Placeholder text", item["source_id"]
        )
    print("   ✓ Created summaries")
    
    # Simulate claims extraction
    print("\n[2/12] Extracting claims...")
    ResearchPipeline(date, version).extract_claims(None)
    print("   ✓ Claims extracted")
    
    # --- Stage 3: Editorial ---
    print("\n[3/12] Planning episode...")
    plan_data = ResearchPipeline(date, version).create_episode_plan(
        main_story, short_news
    )
    
    print("\n[3/12] Generating script...")
    script_data = ResearchPipeline(date, version).generate_script(plan_data, [])
    print("   ✓ Script generated")
    
    print("\n[3/12] Validating script...")
    validation = ResearchPipeline(date, version).validate_script(script_data)
    
    if validation["status"] != "pass":
        raise ValueError(f"Script validation failed: {validation}")
    
    print("   ✓ Script validated")
    
    # --- Stage 4: Audio ---
    print("\n[4/12] Synthesizing audio...")
    audio_pipeline = AudioPipeline(date, version, provider)
    for i in range(20):
        line_data = {
            "line_id": f"line_{i}",
            "speaker": f"speaker_{i % 2}",
            "text": f"Audio line {i+1} placeholder",
            "wav_path": f"line_{i}.wav",
            "duration_sec": 5.0,
            "generation_status": "success",
            "retry_count": 0
        }
        line_file = audio_pipeline.wavs_dir / f"line_{i}.wav"
        line_file.touch()
    
    print("   ✓ Synthesized 20 lines")
    
    # Assemble
    print("\n[4/12] Assembling audio...")
    raw_wav = audio_pipeline.assemble_lines(script_data["segments"])
    
    # Normalize
    print("\n[4/12] Normalizing audio...")
    normalized = audio_pipeline.normalize_audio(raw_wav)
    
    # Export to MP3
    print("\n[4/12] Exporting MP3...")
    mp3 = audio_pipeline.export_mp3(normalized)
    
    print("   ✓ MP3 exported")
    
    # --- Stage 5: Archive ---
    print("\n[5/12] Creating archive...")
    archive_pipeline = ArchivePipeline(date, version)
    metadata = archive_pipeline.create_metadata({
        "episode_id": f"{date}--{version}",
        "tts_provider": provider,
        "duration_sec": 1500,
        "duration_min": 25,
        "hosts": ["host_maksim", "host_anna"],
        "guest": "expert_ai",
        "main_topic": "AI",
        "title": "Tech News Podcast",
        "created_at": datetime.now().isoformat(),
        "sources": sources_data["items"][:3],
        "validation_status": "passed",
        "raw_wav": str(raw_wav),
        "normalized_wav": str(normalized),
        "mp3": str(mp3)
    })
    
    print("   ✓ Metadata created")
    
    episode_note = archive_pipeline.create_episode_note({
        "episode_id": f"{date}--{version}",
        "tts_provider": provider,
        "duration_sec": 1500,
        "duration_min": 25,
        "hosts": ["host_maksim", "host_anna"],
        "guest": "expert_ai",
        "main_topic": "AI",
        "title": "Tech News Podcast",
        "created_at": datetime.now().isoformat(),
        "sources": sources_data["items"][:3],
        "validation_status": "passed",
        "main_story": {
            "title": "AI in Local Education",
            "reason_for_selection": "Main story"
        }
    })
    
    print("   ✓ Episode note created")
    
    sources_note = archive_pipeline.create_sources_note(sources_data["items"])
    print("   ✓ Sources note created")
    
    # --- Final ---
    print("\n" + "=" * 60)
    print(f"✅ EPISODE COMPLETE: {date} ({version})")
    print(f"{'=' * 60}")
    print("\nOutput files:")
    print(f"  • Run directory: {run_dir}")
    print(f"  • Episode MP3: {run_dir / 'audio' / 'episode.mp3'}")
    episode_note_path = VAULT_DIR / "Episodes" / f"{date}--{version}.md"
    print(f"  • Episode note: {episode_note_path}")
    print(f"  • Metadata: {run_dir / 'archive' / 'episode_metadata.json'}")
    print("\nDone!")
    
    return run_dir


if __name__ == "__main__":
    episode_dir = create_full_episode(
        date="2026-05-28",
        version="v1_demo",
        provider="qwen"
    )
    
    print(f"\nRun directory exists: {episode_dir.exists()}")
    print(f"Files created: {len(list(episode_dir.iterdir()))} items")
