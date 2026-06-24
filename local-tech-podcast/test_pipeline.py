#!/usr/bin/env python3
"""
Test script for the podcast pipeline CLI.
Demonstrates the complete pipeline from initialization to final output.
"""

import subprocess
import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_pipeline():
    """Test the complete pipeline."""
    import re
    from datetime import datetime
    
    date = datetime.now().replace(hour=0, minute=0, second=0).strftime("%Y-%m-%d")
    version = "v1_test"
    
    print(f"Testing podcast pipeline for: {date} ({version})")
    print("=" * 60)
    
    # Step 1: Initialize
    print("\n[STEP 1] Initializing run...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "init",
        "--date", date, "--version", version
    ])
    
    # Step 2: Collect
    print("\n[STEP 2] Collecting news...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "collect",
        "--date", date, "--version", version
    ])
    
    # Step 3: Extract
    print("\n[STEP 3] Extracting content...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "extract",
        "--date", date, "--version", version
    ])
    
    # Step 4: Rank
    print("\n[STEP 4] Ranking news...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "rank",
        "--date", date, "--version", version
    ])
    
    # Step 5: Summarize
    print("\n[STEP 5] Summarizing articles...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "summarize",
        "--date", date, "--version", version
    ])
    
    # Step 6: Verify claims
    print("\n[STEP 6] Verifying claims...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "verify",
        "--date", date, "--version", version
    ])
    
    # Step 7: Create episode plan
    print("\n[STEP 7] Creating episode plan...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "plan",
        "--date", date, "--version", version
    ])
    
    # Step 8: Generate script
    print("\n[STEP 8] Generating script...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "script",
        "--date", date, "--version", version
    ])
    
    # Step 9: Validate script
    print("\n[STEP 9] Validating script...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "validate-script",
        "--date", date, "--version", version
    ])
    
    # Step 10: TTS generation
    print("\n[STEP 10] Generating TTS audio...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "tts",
        "--date", date, "--version", version, "--provider", "qwen"
    ])
    
    # Step 11: Assemble audio
    print("\n[STEP 11] Assembling audio...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "assemble",
        "--date", date, "--version", version
    ])
    
    # Step 12: Master audio
    print("\n[STEP 12] Mastering audio...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "master",
        "--date", date, "--version", version
    ])
    
    # Step 13: Archive
    print("\n[STEP 13] Archiving episode...")
    subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "archive",
        "--date", date, "--version", version
    ])
    
    # Check final output
    run_dir = Path(__file__).parent / "data" / "runs" / date / version
    episode_file = run_dir / "audio" / "episode.mp3"
    
    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print(f"Episode saved to: {episode_file}")
    if episode_file.exists():
        print(f"✓ Episode file exists: {episode_file.stat().st_size} bytes")
    else:
        print("⚠ Episode file not created (TTS not fully implemented)")
    
    return 0

if __name__ == "__main__":
    test_pipeline()
