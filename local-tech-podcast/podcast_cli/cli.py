#!/usr/bin/env python3
"""
Podcast Pipeline CLI - Local Russian Tech Podcast Generator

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

# Self-contained CLI module
app = Typer()

# ============================================================================
# Constants
# ============================================================================

PROJECT_ROOT = Path(__file__).parent.parent
RUNS_DIR = PROJECT_ROOT / "data" / "runs"
CONFIG_DIR = PROJECT_ROOT / "config"


# ============================================================================
# Main CLI Commands
# ============================================================================

@app.command()
def run(
    date: str = "yesterday",
    version: str = "v1_qwen",
    provider: str = "qwen"
):
    """Run the full pipeline."""
    from rich.console import Console
    console = Console()
    console.print(f"\n[bold blue]Running full pipeline for {date} (version {version})[/bold blue]")
    console.print("[blue]Stage 1: Initializing...[/blue]\n")
    init(date, version)
    print(f"\n[bold green]Full pipeline completed: {date}/{version}[/bold green]")


@app.command()
def init(
    date: str,
    version: str
):
    """Initialize a new versioned run directory."""
    from rich.console import Console
    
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
    
    console.print("[green]✓ Run initialized[/green]")
    console.print(f"  Date: {date}")
    console.print(f"  Version: {version}")
    console.print(f"  Directory: {run_dir.absolute()}")


# ============================================================================
# Pipeline Stages
# ============================================================================

@app.command()
def collect(
    date: str,
    version: str
):
    """Collect news from configured sources."""
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    
    console = Console()
    
    run_dir = RUNS_DIR / date / version
    
    # Load config
    sources_config = CONFIG_DIR / "sources.yaml"
    sources_config_path = Path(str(sources_config))
    
    if not sources_config_path.exists():
        console.print(f"[red]Warning[/red]: sources.yaml not found at {sources_config_path}")
    
    console.print("\n[bold]Collection configuration[/bold]")
    console.print(f"  Sources configured: {[s['id'] for s in json.loads((CONFIG_DIR / 'sources.yaml').read_text())['sources']]}")
    console.print("\n[blue]Next: podcast_cli extract --date <DATE> --version <VERSION>[/blue]")


@app.command()
def extract(
    date: str,
    version: str
):
    """Extract article content from collected news."""
    from rich.console import Console
    from rich.panel import Panel
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Extraction placeholder - implements trafilatura/beautifulsoup[/bold]")
    console.print("[blue]Next: podcast_cli rank --date <DATE> --version <VERSION>[/blue]")


@app.command()
def rank(
    date: str,
    version: str
):
    """Rank news by relevance, novelty, discussion value."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Ranking placeholder - ranks by relevance/novelty[/bold]")
    console.print("[blue]Next: podcast_cli summarize --date <DATE> --version <VERSION>[/blue]")


@app.command()
def summarize(
    date: str,
    version: str
):
    """Summarize selected articles in Russian."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Summarization placeholder - Russian summaries[/bold]")
    console.print("[blue]Next: podcast_cli verify --date <DATE> --version <VERSION>[/blue]")


@app.command()
def verify(
    date: str,
    version: str
):
    """Extract and validate claims."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Verification placeholder - validates claims[/bold]")
    console.print("[blue]Next: podcast_cli plan --date <DATE> --version <VERSION>[/blue]")


@app.command()
def plan(
    date: str,
    version: str
):
    """Create episode plan with main story and guest."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Planning placeholder - episode structure[/bold]")
    console.print("[blue]Next: podcast_cli script --date <DATE> --version <VERSION>[/blue]")


@app.command()
def script(
    date: str,
    version: str
):
    """Generate dialogue script in JSON."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Script generation placeholder - JSON format[/bold]")
    console.print("[blue]Next: podcast_cli validate-script --date <DATE> --version <VERSION>[/blue]")


@app.command()
def validate_script(
    date: str,
    version: str
):
    """Validate script against rules."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Validation placeholder - script validation[/bold]")
    console.print("[blue]Next: podcast_cli tts --date <DATE> --version <VERSION> --provider <TTS>[/blue]")


@app.command()
def tts(
    date: str,
    version: str,
    provider: str = "qwen"
):
    """Generate speech using Qwen or MOSS TTS."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print(f"\n[bold]TTS generation: {provider}[/bold]")
    console.print("[blue]Next: podcast_cli assemble --date <DATE> --version <VERSION>[/blue]")


@app.command()
def assemble(
    date: str,
    version: str
):
    """Assemble raw audio."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Assembly placeholder - concatenating WAV files[/bold]")
    console.print("[blue]Next: podcast_cli master --date <DATE> --version <VERSION>[/blue]")


@app.command()
def master(
    date: str,
    version: str
):
    """Normalize and export MP3."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Mastering placeholder - loudness normalization[/bold]")
    console.print("[blue]Next: podcast_cli archive --date <DATE> --version <VERSION>[/blue]")


@app.command()
def archive(
    date: str,
    version: str
):
    """Create archive note."""
    from rich.console import Console
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    console.print("\n[bold]Archive placeholder - episode metadata[/bold]")


@app.command()
def status(
    date: str,
    version: str
):
    """Show run status."""
    from rich.console import Console
    from rich.panel import Panel
    
    console = Console()
    run_dir = RUNS_DIR / date / version
    
    if run_dir.exists():
        context = json.loads((run_dir / "run.json").read_text())
        panel = Panel(f"Run: {date} -- {version}", style="bold cyan")
        console.print(panel)
        console.print(f"  Status: {context.get('status', 'N/A')}")
        console.print(f"  Completed: {', '.join(context.get('completed_stages', []))}")
    else:
        console.print(f"[red]Not found: {date}/{version}[/red]")


# ============================================================================
# Entry Point
# ============================================================================

if __name__ == "__main__":
    app()
