#!/usr/bin/env python3
"""Review generated podcast audio with ffmpeg/ffprobe and local Whisper CLI."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PRONUNCIATION = ROOT / "config" / "pronunciation.yaml"
WORD_RE = re.compile(r"[0-9A-Za-zА-Яа-яЁё-]+")
ACRONYM_RE = re.compile(r"\b[A-Z][A-Z0-9+]+(?:-[A-Z0-9]+)*\b")
SILENCE_START_RE = re.compile(r"silence_start: (?P<value>[0-9.]+)")
SILENCE_END_RE = re.compile(
    r"silence_end: (?P<end>[0-9.]+) \| silence_duration: (?P<duration>[0-9.]+)"
)


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")


def load_pronunciation(path: Path = DEFAULT_PRONUNCIATION) -> dict[str, str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    terms = data.get("terms", {})
    if not isinstance(terms, dict):
        raise ValueError("pronunciation config 'terms' value must be a mapping")
    return {str(term): str(spoken) for term, spoken in terms.items()}


def script_lines(script: object) -> list[dict]:
    if isinstance(script, list):
        return [line for line in script if isinstance(line, dict)]
    if isinstance(script, dict) and isinstance(script.get("lines"), list):
        return [line for line in script["lines"] if isinstance(line, dict)]
    if isinstance(script, dict) and isinstance(script.get("segments"), list):
        lines: list[dict] = []
        for segment in script["segments"]:
            if isinstance(segment, dict) and isinstance(segment.get("lines"), list):
                lines.extend(line for line in segment["lines"] if isinstance(line, dict))
        return lines
    return []


def normalize_words(text: str) -> set[str]:
    return {word.lower() for word in WORD_RE.findall(text)}


def text_overlap(expected: str, actual: str) -> float:
    expected_words = normalize_words(expected)
    if not expected_words:
        return 1.0
    return len(expected_words & normalize_words(actual)) / len(expected_words)


def parse_silences(stderr: str, min_duration: float) -> list[dict]:
    silences = []
    start: float | None = None
    for line in stderr.splitlines():
        start_match = SILENCE_START_RE.search(line)
        if start_match:
            start = float(start_match.group("value"))
            continue
        end_match = SILENCE_END_RE.search(line)
        if not end_match:
            continue
        duration = float(end_match.group("duration"))
        if duration >= min_duration:
            end = float(end_match.group("end"))
            silences.append(
                {"start_sec": start, "end_sec": end, "duration_sec": duration}
            )
        start = None
    return silences


def ffprobe_duration(path: Path) -> float | None:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


def detect_silences(path: Path, min_duration: float) -> list[dict]:
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            f"silencedetect=noise=-35dB:d={min_duration}",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    return parse_silences(result.stderr, min_duration)


def audio_qc(run_dir: Path, silence_threshold: float) -> dict:
    mp3 = run_dir / "audio" / "episode.mp3"
    manifest_path = run_dir / "audio" / "speech" / "audio_manifest.json"
    script_path = run_dir / "editorial" / "episode_script.json"
    issues = []
    duration = None
    silences: list[dict] = []

    if not mp3.exists() or mp3.stat().st_size == 0:
        issues.append({"code": "mp3_missing_or_empty", "path": str(mp3)})
    else:
        duration = ffprobe_duration(mp3)
        if duration is None:
            issues.append({"code": "duration_unavailable", "path": str(mp3)})
        silences = detect_silences(mp3, silence_threshold)
        for silence in silences:
            issues.append({"code": "long_silence", **silence})

    manifest_count = None
    script_count = None
    if manifest_path.exists():
        manifest = read_json(manifest_path)
        if isinstance(manifest, dict):
            manifest_count = len(manifest.get("items", []))
    if script_path.exists():
        script_count = len(script_lines(read_json(script_path)))
    if manifest_count is not None and script_count is not None:
        if manifest_count != script_count:
            issues.append(
                {
                    "code": "segment_count_mismatch",
                    "manifest_count": manifest_count,
                    "script_line_count": script_count,
                }
            )

    return {
        "ok": not issues,
        "issues": issues,
        "duration_sec": duration,
        "silences": silences,
        "segment_count": manifest_count,
        "script_line_count": script_count,
    }


def run_whisper(mp3: Path, review_dir: Path, model: str) -> dict:
    before = set(review_dir.glob("*.json"))
    subprocess.run(
        [
            "whisper",
            str(mp3),
            "--language",
            "ru",
            "--model",
            model,
            "--output_dir",
            str(review_dir),
            "--output_format",
            "all",
            "--verbose",
            "False",
        ],
        check=True,
    )
    candidates = sorted(set(review_dir.glob("*.json")) - before)
    transcript_path = candidates[0] if candidates else review_dir / f"{mp3.stem}.json"
    transcript = read_json(transcript_path)
    if not isinstance(transcript, dict):
        raise ValueError(f"unexpected Whisper JSON: {transcript_path}")
    target = review_dir / "transcript.json"
    if transcript_path != target:
        shutil.copy2(transcript_path, target)
    srt = review_dir / f"{mp3.stem}.srt"
    if srt.exists():
        shutil.copy2(srt, review_dir / "episode.srt")
    return transcript


def transcript_text(transcript: dict) -> str:
    segments = transcript.get("segments")
    if isinstance(segments, list):
        return " ".join(str(segment.get("text", "")) for segment in segments)
    return str(transcript.get("text", ""))


def expected_term_suggestions(
    lines: list[dict], transcript: str, terms: dict[str, str]
) -> list[dict]:
    folded_transcript = transcript.casefold()
    suggestions = []
    for line in lines:
        text = str(line.get("text", ""))
        line_id = str(line.get("line_id", ""))
        for source_text, suggested_spoken in terms.items():
            if not re.search(rf"\b{re.escape(source_text)}\b", text, re.IGNORECASE):
                continue
            if suggested_spoken.casefold() in folded_transcript:
                continue
            suggestions.append(
                {
                    "source_text": source_text,
                    "suggested_spoken": suggested_spoken,
                    "reason": "missing_in_transcript",
                    "line_ids": [line_id],
                }
            )
    return suggestions


def unknown_acronym_suggestions(
    lines: list[dict], known_terms: set[str]
) -> list[dict]:
    suggestions = []
    known = {term.casefold() for term in known_terms}
    for line in lines:
        text = str(line.get("text", ""))
        line_id = str(line.get("line_id", ""))
        for token in sorted(set(ACRONYM_RE.findall(text))):
            if token.casefold() in known:
                continue
            suggestions.append(
                {
                    "source_text": token,
                    "suggested_spoken": "",
                    "reason": "unknown_acronym",
                    "line_ids": [line_id],
                }
            )
    return suggestions


def low_overlap_suggestions(lines: list[dict], transcript: str) -> list[dict]:
    suggestions = []
    for line in lines:
        text = str(line.get("text", ""))
        overlap = text_overlap(text, transcript)
        if overlap >= 0.2:
            continue
        suggestions.append(
            {
                "source_text": text[:120],
                "suggested_spoken": "",
                "reason": "low_overlap",
                "line_ids": [str(line.get("line_id", ""))],
                "overlap": overlap,
            }
        )
    return suggestions


def pronunciation_suggestions(
    lines: list[dict], transcript: dict, terms: dict[str, str]
) -> list[dict]:
    text = transcript_text(transcript)
    return (
        expected_term_suggestions(lines, text, terms)
        + unknown_acronym_suggestions(lines, set(terms))
        + low_overlap_suggestions(lines, text)
    )


def review_markdown(qc: dict, suggestions: list[dict], transcript: dict) -> str:
    issue_lines = [
        f"- `{issue.get('code')}`: {json.dumps(issue, ensure_ascii=False)}"
        for issue in qc.get("issues", [])
    ]
    suggestion_lines = [
        "- `{reason}` `{source}` -> `{spoken}` lines: {lines}".format(
            reason=item.get("reason"),
            source=item.get("source_text"),
            spoken=item.get("suggested_spoken"),
            lines=", ".join(item.get("line_ids", [])),
        )
        for item in suggestions
    ]
    body = [
        "# Audio Review",
        "",
        f"- Audio QC: {'OK' if qc.get('ok') else 'CHECK'}",
        f"- Duration: {qc.get('duration_sec')}",
        f"- Script lines: {qc.get('script_line_count')}",
        f"- Audio segments: {qc.get('segment_count')}",
        f"- Transcript chars: {len(transcript_text(transcript))}",
        "",
        "## QC Issues",
        *(issue_lines or ["- none"]),
        "",
        "## Pronunciation Suggestions",
        *(suggestion_lines or ["- none"]),
        "",
    ]
    return "\n".join(body)


def write_review(run_dir: Path, qc: dict, transcript: dict, suggestions: list[dict]) -> None:
    review_dir = run_dir / "review"
    review_dir.mkdir(parents=True, exist_ok=True)
    write_json(review_dir / "audio_qc.json", qc)
    write_json(review_dir / "transcript.json", transcript)
    write_json(
        review_dir / "pronunciation_suggestions.json",
        {"suggestions": suggestions, "proposed_yaml": proposed_yaml(suggestions)},
    )
    (review_dir / "review.md").write_text(
        review_markdown(qc, suggestions, transcript), encoding="utf-8"
    )


def proposed_yaml(suggestions: list[dict]) -> str:
    entries = {}
    for item in suggestions:
        if item.get("reason") != "unknown_acronym":
            continue
        source = str(item.get("source_text", ""))
        if source:
            entries[source] = str(item.get("suggested_spoken", ""))
    if not entries:
        return ""
    lines = ["terms:"]
    for source, spoken in sorted(entries.items()):
        lines.append(f"  {source}: {spoken}")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--silence-threshold", type=float, default=2.0)
    parser.add_argument("--whisper-model", default="turbo")
    parser.add_argument(
        "--skip-stt",
        action="store_true",
        help="Write QC artifacts without running Whisper; useful for quick smoke tests.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        run_dir = args.run_dir
        review_dir = run_dir / "review"
        review_dir.mkdir(parents=True, exist_ok=True)
        script_path = run_dir / "editorial" / "episode_script.json"
        mp3 = run_dir / "audio" / "episode.mp3"
        qc = audio_qc(run_dir, args.silence_threshold)
        transcript = {"text": "", "segments": [], "status": "skipped"}
        if not args.skip_stt and mp3.exists() and mp3.stat().st_size > 0:
            transcript = run_whisper(mp3, review_dir, args.whisper_model)
        lines = script_lines(read_json(script_path)) if script_path.exists() else []
        suggestions = []
        if not args.skip_stt:
            suggestions = pronunciation_suggestions(
                lines, transcript, load_pronunciation()
            )
        write_review(run_dir, qc, transcript, suggestions)
        print(run_dir / "review" / "review.md")
        return 0
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
