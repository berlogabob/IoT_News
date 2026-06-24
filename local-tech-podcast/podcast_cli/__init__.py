#!/usr/bin/env python3
"""
Podcast Pipeline CLI - Simple entry point for the local tech podcast generator.

Usage:
    python -m podcast_cli.cli run --date 2026-05-28 --version v1_qwen
"""

import sys
import os
import json
import re
from pathlib import Path
from datetime import datetime
from typer import Typer, Option

# Minimal self-contained CLI implementation
app = Typer()

# ============================================================================
# Constants
# ============================================================================

PROJECT_ROOT = Path(__file__).parent.parent
RUNS_DIR = PROJECT_ROOT / "data" / "runs"
CONFIG_DIR = PROJECT_ROOT / "config"


# ============================================================================
# Main CLI
# ============================================================================

@app.command()
def init(
    date: str,
    version: str
):
    """Initialize a new versioned run directory."""
    from rich.console import Console
    from rich.panel import Panel
    
    console = Console()
    
    # Validate date format
    if not re.match(r'\d{4}-\d{2}-\d{2}', date):
        console.print(f"[red]Error[/red]: Invalid date format. Use YYYY-MM-DD")
        sys.exit(1)
    
    run_dir = RUNS_DIR / date / version
    
    # Create run context
    context = {
        "run_id": f"{date}--{version}",
        "news_date": date,
        "version": version,
        "tts_provider": "qwen",
        "created_at": datetime.now().isoformat(),
        "status": "init",
        "completed_stages": [],
        "failed_stages": []
    }
    
    # Create directory structure
    run_dir.mkdir(parents=True, exist_ok=True)
    
    # Save run.json
    run_file = run_dir / "run.json"
    run_file.write_text(
        json.dumps(context, indent=2, ensure_ascii=False)
    )
    
    # Copy configuration snapshot
    config_snapshot_dir = run_dir / "config_snapshot"
    config_files = [
        "pipeline.yaml", "sources.yaml", "topics.yaml",
        "characters.yaml", "audio.yaml", "llm.yaml"
    ]
    
    for config_file in config_files:
        source_path = CONFIG_DIR / config_file
        target_path = config_snapshot_dir / config_file
        if source_path.exists():
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(source_path.read_text(encoding='utf-8'))
    
    # Save context
    context_file = run_dir / "context.json"
    context_file.write_text(
        json.dumps(context, indent=2, ensure_ascii=False)
    )
    
    # Create stage directories
    for stage in ['research', 'editorial', 'audio', 'archive']:
        (run_dir / stage).mkdir(exist_ok=True)
    
    console.print(Panel("[green]✓ Run initialized[/green]", title=f"Podcast Pipeline v0.1.0"))
    console.print(f"  Date: {date}")
    console.print(f"  Version: {version}")
    console.print(f"  Directory: {run_dir.absolute()}")
    console.print("\n[blue]Next steps:[/blue]")
    console.print("  - podcast_cli collect --date <DATE> --version <VERSION>")
    console.print("  - podcast_cli extract --date <DATE> --version <VERSION>")


def main():
    app()
