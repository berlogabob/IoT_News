#!/usr/bin/env python3
"""
Merge podcast audio segments into a single MP3 file.

Usage:
  python3 merge_podcast_audio.py --input /tmp/iot_podcast --output /tmp/podcast_final.mp3
  
Or as function:
  merged_path = merge_podcast_segments("/tmp/iot_podcast", "/tmp/podcast_final.mp3")
"""

import subprocess
import sys
from pathlib import Path
from typing import Optional


def merge_podcast_segments(
    input_dir: str | Path,
    output_file: str | Path,
    verbose: bool = False
) -> Optional[Path]:
    """
    Merge all MP3 files in input_dir into a single output file.
    
    Args:
        input_dir: Directory with .mp3 files (sorted alphabetically/numerically)
        output_file: Path to output merged .mp3 file
        verbose: Print ffmpeg progress
    
    Returns:
        Path to merged file if successful, None if failed
    """
    
    input_path = Path(input_dir)
    output_path = Path(output_file)
    
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Find all MP3 files and sort them
    mp3_files = sorted(input_path.glob("*.mp3"))
    
    if not mp3_files:
        print(f"[ERROR] No MP3 files found in {input_dir}", file=sys.stderr)
        return None
    
    print(f"[INFO] Found {len(mp3_files)} MP3 files", file=sys.stderr)
    
    # Create concat demuxer file for ffmpeg
    # Format: file '/path/to/file.mp3'
    concat_file = output_path.parent / ".concat_list.txt"
    
    try:
        with open(concat_file, 'w', encoding='utf-8') as f:
            for mp3 in mp3_files:
                # Escape single quotes in path
                escaped_path = str(mp3).replace("'", "'\\''")
                f.write(f"file '{escaped_path}'\n")
        
        if verbose:
            print(f"[DEBUG] Concat file: {concat_file}", file=sys.stderr)
            with open(concat_file, 'r') as f:
                print(f.read(), file=sys.stderr)
        
        # Run ffmpeg concat
        print(f"[INFO] Merging {len(mp3_files)} files into {output_path}...", file=sys.stderr)
        
        cmd = [
            "ffmpeg",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",  # Copy codec without re-encoding (fast)
            "-y",  # Overwrite output
            str(output_path)
        ]
        
        if not verbose:
            cmd.extend(["-loglevel", "error"])
        
        result = subprocess.run(cmd, capture_output=False, text=True)
        
        if result.returncode != 0:
            print(f"[ERROR] ffmpeg failed with code {result.returncode}", file=sys.stderr)
            return None
        
        # Verify output
        if not output_path.exists():
            print(f"[ERROR] Output file not created", file=sys.stderr)
            return None
        
        file_size_mb = output_path.stat().st_size / (1024 * 1024)
        print(f"[✓] Merged successfully: {file_size_mb:.1f} MB", file=sys.stderr)
        
        return output_path
        
    finally:
        # Clean up concat file
        if concat_file.exists():
            concat_file.unlink()


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Merge podcast audio segments into a single MP3 file"
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Input directory with .mp3 files"
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output MP3 file path"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print verbose output"
    )
    
    args = parser.parse_args()
    
    result = merge_podcast_segments(args.input, args.output, args.verbose)
    
    if result:
        print(result)
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
