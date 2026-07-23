#!/usr/bin/env python3
"""
Merge podcast MP3 or WAV segments into one audio file.

Usage:
  python3 merge_podcast_audio.py --input /tmp/iot_podcast --output /tmp/podcast_final.mp3

Or as function:
  merged_path = merge_podcast_segments("/tmp/iot_podcast", "/tmp/podcast_final.mp3")
"""

import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional


def ffprobe_duration(path: Path) -> Optional[float]:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=False,
    )
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


def build_mix_cmd(
    speech: Path, music: Path, output: Path,
    music_db: float, duck: bool, fade: float, duration: Optional[float],
) -> list[str]:
    """ffmpeg command mixing looped background music under the speech track.

    Speech is input 0, music input 1 (looped). Music is faded and, when `duck`,
    ducked under speech via sidechaincompress; then both are mixed and loudnorm'd.
    """
    music_chain = f"[1:a]volume={music_db}dB,afade=t=in:st=0:d={fade}"
    if duration is not None:
        music_chain += f",afade=t=out:st={max(0.0, duration - fade):.2f}:d={fade}"
    music_chain += "[mus]"
    if duck:
        graph = (
            f"{music_chain};"
            "[mus][0:a]sidechaincompress=threshold=0.05:ratio=8:attack=5:release=300[duck];"
            "[0:a][duck]amix=inputs=2:duration=first:dropout_transition=0,"
            "loudnorm=I=-16:TP=-1.0:LRA=11[out]"
        )
    else:
        graph = (
            f"{music_chain};"
            "[0:a][mus]amix=inputs=2:duration=first:dropout_transition=0,"
            "loudnorm=I=-16:TP=-1.0:LRA=11[out]"
        )
    return [
        "ffmpeg", "-loglevel", "error",
        "-i", str(speech),
        "-stream_loop", "-1", "-i", str(music),
        "-filter_complex", graph,
        "-map", "[out]", "-b:a", "128k", "-y", str(output),
    ]


def merge_podcast_segments(
    input_dir: str | Path, output_file: str | Path, verbose: bool = False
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

    mp3_files = sorted(input_path.glob("*.mp3"))
    wav_files = sorted(input_path.glob("*.wav"))
    if mp3_files and wav_files:
        print(
            f"[ERROR] Mixed MP3 and WAV inputs in {input_dir}; use separate backend directories",
            file=sys.stderr,
        )
        return None
    audio_files = mp3_files or wav_files

    if not audio_files:
        print(f"[ERROR] No MP3 or WAV files found in {input_dir}", file=sys.stderr)
        return None

    source_format = audio_files[0].suffix.lower()
    print(
        f"[INFO] Found {len(audio_files)} {source_format[1:].upper()} files",
        file=sys.stderr,
    )

    # Create concat demuxer file for ffmpeg
    # Format: file '/path/to/file.mp3'
    concat_file = Path(
        tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix=".txt", delete=False
        ).name
    )

    try:
        with open(concat_file, "w", encoding="utf-8") as f:
            for audio_file in audio_files:
                # Escape single quotes in path
                escaped_path = str(audio_file.resolve()).replace("'", "'\\''")
                f.write(f"file '{escaped_path}'\n")

        if verbose:
            print(f"[DEBUG] Concat file: {concat_file}", file=sys.stderr)
            with open(concat_file, "r") as f:
                print(f.read(), file=sys.stderr)

        # Run ffmpeg concat
        print(
            f"[INFO] Merging {len(audio_files)} files into {output_path}...",
            file=sys.stderr,
        )

        copy_codec = source_format == output_path.suffix.lower()
        cmd = [
            "ffmpeg",
            "-loglevel",
            "info" if verbose else "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
        ]
        if copy_codec:
            cmd.extend(["-c", "copy"])
        elif output_path.suffix.lower() == ".mp3":
            cmd.extend(["-af", "loudnorm=I=-16:TP=-1.0:LRA=11", "-b:a", "128k"])
        cmd.extend(["-y", str(output_path)])

        result = subprocess.run(cmd, capture_output=False, text=True)

        if result.returncode != 0:
            print(
                f"[ERROR] ffmpeg failed with code {result.returncode}", file=sys.stderr
            )
            return None

        # Verify output
        if not output_path.exists():
            print("[ERROR] Output file not created", file=sys.stderr)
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
        "--input", required=True, help="Input directory with .mp3 files"
    )
    parser.add_argument("--output", required=True, help="Output MP3 file path")
    parser.add_argument("--verbose", action="store_true", help="Print verbose output")
    parser.add_argument("--music", help="Background music track; empty => clean concat")
    parser.add_argument("--music-db", type=float, default=-20.0)
    parser.add_argument("--duck", action="store_true", help="Duck music under speech")
    parser.add_argument("--fade", type=float, default=2.0)

    args = parser.parse_args()
    output = Path(args.output)

    if not args.music:
        result = merge_podcast_segments(args.input, output, args.verbose)
    else:
        # Concat speech to a temp track, then mix music under it.
        speech = output.with_name(output.stem + ".speech.mp3")
        result = merge_podcast_segments(args.input, speech, args.verbose)
        if result:
            cmd = build_mix_cmd(
                speech, Path(args.music), output,
                args.music_db, args.duck, args.fade, ffprobe_duration(speech),
            )
            if subprocess.run(cmd).returncode == 0 and output.exists():
                speech.unlink(missing_ok=True)
            else:
                print("[ERROR] music mix failed", file=sys.stderr)
                result = None

    if result:
        print(output)
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
