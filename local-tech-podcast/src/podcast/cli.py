"""
Podcast Pipeline CLI Application

A modular monolith Python application for generating Russian tech podcasts
with integrated LLM and TTS, with validation before synthesis.
"""

import subprocess
from pathlib import Path
from typer import Typer
import sys
import os
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

app = Typer()

# ============================================================================
# Infrastructure imports
# ============================================================================

from podcast.infrastructure import (
    ensure_dir,
    get_run_directory,
    RunContext,
    get_project_root,
    load_yaml
)

from podcast.schemas.models import (
    ValidationReportDocumentModel,
    SourcesDocumentModel,
    EpisodeScriptDocumentModel,
    EpisodePlanDocumentModel,
    ClaimsDocumentModel,
    RankedNewsDocumentModel,
    ArticleDocumentModel,
    AudioManifestDocumentModel
)

# ============================================================================
# Main CLI Application
# ============================================================================

@app.command()
def run(
    date: str = "yesterday",
    version: str = "v1_qwen",
    provider: str = "qwen"
):
    """Run the full podcast pipeline."""
    # Implement full run pipeline
    from podcast.cli import cmd_init
    cmd_init(date, version)
    
    # Remaining stages will be implemented
    print(f"Run pipeline completed for {date} (version {version})")

# ============================================================================
# Stage Commands
# ============================================================================

@app.command()
def init(
    date: str,
    version: str
):
    """Initialize a new versioned run directory."""
    from podcast.infrastructure import ensure_dir, get_run_directory, RunContext
    
    # Validate date format
    import re
    if not re.match(r'\d{4}-\d{2}-\d{2}', date):
        print(f"[red]Error[/red]: Invalid date format. Use YYYY-MM-DD")
        sys.exit(1)
    
    run_dir = get_run_directory(date, version)
    
    # Create run context
    context = RunContext(
        news_date=date,
        version=version,
        tts_provider="qwen"
    )
    
    run_data = context.to_dict()
    
    # Create directory structure
    ensure_dir(run_dir, strict=False)
    
    # Save run.json
    run_file = run_dir / "run.json"
    run_file.write_text(
        json.dump(run_data, indent=2, ensure_ascii=False)
    )
    
    # Copy configuration snapshot
    config_snapshot_dir = run_dir / "config_snapshot"
    config_files = [
        "pipeline.yaml", "sources.yaml", "topics.yaml",
        "characters.yaml", "audio.yaml", "llm.yaml"
    ]
    
    for config_file in config_files:
        source_path = Path.cwd() / "config" / config_file
        target_path = config_snapshot_dir / config_file
        if source_path.exists():
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(source_path.read_text(encoding='utf-8'))
    
    # Save context
    context_file = run_dir / "context.json"
    context_file.write_text(
        json.dump(context.to_dict(), indent=2, ensure_ascii=False)
    )
    
    # Create stage directories
    for stage in ['research', 'editorial', 'audio', 'archive']:
        (run_dir / stage).mkdir(exist_ok=True)
    
    print(f"[green]✓ Run initialized[/green]")
    print(f"  Date: {date}")
    print(f"  Version: {version}")
    print(f"  Directory: {run_dir.absolute()}")
    
    return 0

@app.command()
def collect(
    date: str,
    version: str
):
    """Collect news from configured sources."""
    from podcast.research.collector import SourceCollector
    
    run_dir = get_run_directory(date, version)
    
    # Load context
    context_path = run_dir / "context.json"
    context_data = json.loads(context_path.read_text(encoding='utf-8'))
    
    collector = SourceCollector()
    sources = collector.get_enabled_sources()
    
    print(f"Collecting from {len(sources)} enabled source(s)")
    
    # Implement actual collection logic
    collected = collector.run_collection(date)
    
    # Save results
    collector.save_results(run_dir / "research", date, version)
    
    print(f"[green]✓ Collection completed: {len(collected)} items")

# ============================================================================
# Implementation Templates
# ============================================================================

def impl_templates():
    """Print implementation templates for remaining stages."""
    print("""
# TODO: Implement remaining pipeline stages

# Stage: extract
def cmd_extract(date, version):
    # Use trafilatura/beautifulsoup for content extraction
    pass

# Stage: rank
def cmd_rank(date, version):
    # Rank news by relevance, novelty, discussion value
    pass

# Stage: summarize
def cmd_summarize(date, version):
    # Summarize selected articles in Russian
    pass

# Stage: verify
def cmd_verify(date, version):
    # Extract and validate claims
    pass

# Stage: plan
def cmd_plan(date, version):
    # Create episode plan with main story and guest
    pass

# Stage: script
def cmd_script(date, version):
    # Generate dialogue script in JSON
    pass

# Stage: validate-script
def cmd_validate_script(date, version):
    # Validate script against rules
    pass

# Stage: tts
def cmd_tts(date, version, provider):
    # Generate speech using Qwen or MOSS TTS
    pass

# Stage: assemble
def cmd_assemble(date, version):
    # Assemble raw audio
    pass

# Stage: master
def cmd_master(date, version):
    # Normalize and export MP3
    pass

# Stage: archive
def cmd_archive(date, version):
    # Create archive note
    pass
""")

if __name__ == "__main__":
    app()
