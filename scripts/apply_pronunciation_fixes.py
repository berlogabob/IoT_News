#!/usr/bin/env python3
"""Apply approved pronunciation dictionary fixes to a run script."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PRONUNCIATION = ROOT / "config" / "pronunciation.yaml"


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


def apply_terms(text: str, terms: dict[str, str]) -> str:
    for term, spoken in terms.items():
        text = re.sub(rf"\b{re.escape(term)}\b", spoken, text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def iter_line_refs(script: object) -> list[dict]:
    if isinstance(script, list):
        return [line for line in script if isinstance(line, dict)]
    if isinstance(script, dict) and isinstance(script.get("lines"), list):
        return [line for line in script["lines"] if isinstance(line, dict)]
    if isinstance(script, dict) and isinstance(script.get("segments"), list):
        lines = []
        for segment in script["segments"]:
            if isinstance(segment, dict) and isinstance(segment.get("lines"), list):
                lines.extend(line for line in segment["lines"] if isinstance(line, dict))
        return lines
    return []


def update_script(script: object, terms: dict[str, str]) -> list[str]:
    changed = []
    for line in iter_line_refs(script):
        old = str(line.get("text", ""))
        new = apply_terms(old, terms)
        if new == old:
            continue
        line["text"] = new
        changed.append(str(line.get("line_id", "")))
    return changed


def audio_files_for_lines(run_dir: Path, line_ids: set[str]) -> list[Path]:
    manifest_path = run_dir / "audio" / "speech" / "audio_manifest.json"
    if not manifest_path.exists():
        return []
    manifest = read_json(manifest_path)
    if not isinstance(manifest, dict):
        return []
    paths = []
    for item in manifest.get("items", []):
        if not isinstance(item, dict) or str(item.get("line_id", "")) not in line_ids:
            continue
        path = Path(str(item.get("path", "")))
        paths.append(path if path.is_absolute() else ROOT / path)
    return paths


def apply_run(run_dir: Path, dictionary: Path, dry_run: bool) -> dict:
    script_path = run_dir / "editorial" / "episode_script.json"
    script = read_json(script_path)
    changed_line_ids = update_script(script, load_pronunciation(dictionary))
    audio_paths = audio_files_for_lines(run_dir, set(changed_line_ids))
    deleted_audio = []
    if not dry_run:
        if changed_line_ids:
            write_json(script_path, script)
        for path in audio_paths:
            if path.exists():
                path.unlink()
                deleted_audio.append(str(path))
        review_dir = run_dir / "review"
        review_dir.mkdir(parents=True, exist_ok=True)
        write_json(
            review_dir / "pronunciation_apply.json",
            {
                "changed_line_ids": changed_line_ids,
                "deleted_audio": deleted_audio,
                "rerender_command": rerender_command(run_dir),
            },
        )
    return {"changed_line_ids": changed_line_ids, "audio_paths": [str(p) for p in audio_paths]}


def rerender_command(run_dir: Path) -> str:
    date = run_dir.parent.name
    version = run_dir.name
    return (
        "python3 scripts/iot_digest_podcast.py "
        f"--date {date} --version {version} "
        "--from tts --to merge --backend qwen_clone --force"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_PRONUNCIATION)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        result = apply_run(args.run_dir, args.dictionary, args.dry_run)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
