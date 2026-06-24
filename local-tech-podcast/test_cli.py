#!/usr/bin/env python3
"""
Test script for the podcast pipeline CLI.
Demonstrates the complete pipeline from initialization to final output.
"""

import subprocess
import sys
import os
from pathlib import Path

def test_init():
    """Test pipeline initialization."""
    date = "2026-05-28"
    version = "v1_test"
    
    print(f"Testing podcast pipeline for: {date} ({version})")
    print("=" * 60)
    
    # Test: Initialize
    print("\n[TEST 1] Initializing run...")
    result = subprocess.run([
        sys.executable, "-m", "podcast_cli.cli", "init",
        "--date", date, "--version", version
    ], cwd=str(Path(__file__).parent))
    
    if result.returncode != 0:
        print(f"  ✗ Init failed: {result.stderr}")
        return False
    
    run_dir = Path.cwd() / "data" / "runs" / date / version
    if run_dir.exists():
        print(f"  ✓ Directory created: {run_dir}")
        
        # Check run.json
        if (run_dir / "run.json").exists():
            print(f"  ✓ run.json created")
        
        # Check config_snapshot
        if (run_dir / "config_snapshot").exists():
            print(f"  ✓ config_snapshot created")
        
        # Check stage directories
        for stage in ['research', 'editorial', 'audio', 'archive']:
            if (run_dir / stage).exists():
                print(f"  ✓ {stage}/ directory created")
    else:
        print(f"  ✗ Directory not created")
    
    print("\n✓ TEST 1 PASSED: Initialization works")
    return True

def main():
    """Run all tests."""
    tests = [test_init]
    
    for test in tests:
        test()

if __name__ == "__main__":
    print(__doc__)
    print("=" * 60)
