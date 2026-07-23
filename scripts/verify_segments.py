#!/usr/bin/env python3
"""Transcribe each TTS segment, score it against the script, and regenerate failures.

Sits between the `tts` and `merge` stages: for every segment WAV it runs Whisper,
compares the hypothesis to the intended line via word overlap, and re-synthesizes
only the segments below threshold (up to `verify.max_rounds`). Writes verify_report.json.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from review_episode_audio import text_overlap  # noqa: E402


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")


def load_verify_config() -> dict:
    data = yaml.safe_load((ROOT / "config" / "pipeline.yaml").read_text()) or {}
    cfg = data.get("verify", {}) or {}
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "min_overlap": float(cfg.get("min_overlap", 0.6)),
        "max_rounds": int(cfg.get("max_rounds", 2)),
        "on_fail": str(cfg.get("on_fail", "warn")),
    }


def verify(
    items: list[dict],
    transcribe_batch: Callable[[list[str]], dict[str, str]],
    regenerate: Callable[[list[int]], None],
    min_overlap: float,
    max_rounds: int,
) -> dict:
    """Core loop, pure except for the two injected callables (real Whisper / subprocess).

    `transcribe_batch(paths) -> {path: hypothesis text}` — transcribes a whole round at once
    (the real one loads the Whisper model once per call). `regenerate(indices)` re-synthesizes
    those segment indices in place. Returns the report dict.
    """
    scores: dict[int, float] = {}
    rounds: dict[int, int] = {i: 0 for i in range(len(items))}
    to_check = list(range(len(items)))

    for round_num in range(max_rounds + 1):
        hyps = transcribe_batch([items[idx]["path"] for idx in to_check])
        for idx in to_check:
            path = items[idx]["path"]
            scores[idx] = text_overlap(str(items[idx].get("text", "")), hyps.get(path, ""))
        failing = [idx for idx in to_check if scores[idx] < min_overlap]
        if not failing or round_num == max_rounds:
            break
        regenerate(failing)
        for idx in failing:
            rounds[idx] += 1
        to_check = failing

    failed_after_max = sorted(idx for idx, score in scores.items() if score < min_overlap)
    segments = [
        {
            "index": idx,
            "line_id": items[idx].get("line_id"),
            "speaker": items[idx].get("speaker"),
            "score": round(scores[idx], 3),
            "rounds": rounds[idx],
            "status": "failed" if idx in failed_after_max else "ok",
        }
        for idx in range(len(items))
    ]
    return {
        "status": "checked",
        "ok": not failed_after_max,
        "min_overlap": min_overlap,
        "max_rounds": max_rounds,
        "failed_after_max": failed_after_max,
        "segments": segments,
    }


def make_transcriber(whisper_model: str) -> Callable[[list[str]], dict[str, str]]:
    """Shell the `whisper` CLI once over all given WAVs (model loads once per call).

    ponytail: batch-per-round CLI call instead of `import whisper` — the module isn't in
    the pipeline venv, only the CLI is. Model reloads at most (max_rounds+1) times, not per clip.
    """

    def transcribe_batch(paths: list[str]) -> dict[str, str]:
        if not paths:
            return {}
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                ["whisper", *paths, "--language", "ru", "--model", whisper_model,
                 "--output_dir", tmp, "--output_format", "json", "--verbose", "False"],
                check=True,
            )
            out = {}
            for path in paths:
                data = read_json(Path(tmp) / f"{Path(path).stem}.json")
                out[path] = str(data.get("text", "")) if isinstance(data, dict) else ""
            return out

    return transcribe_batch


def make_regenerate(
    tts_python: str, script: Path, validation: Path, speech_dir: Path, backend: str
) -> Callable[[list[int]], None]:
    def regenerate(indices: list[int]) -> None:
        subprocess.run(
            [
                tts_python,
                str(ROOT / "scripts" / "podcast_generator.py"),
                "--script",
                str(script),
                "--validation-report",
                str(validation),
                "--output",
                str(speech_dir),
                "--backend",
                backend,
                "--only",
                ",".join(str(i) for i in indices),
            ],
            check=True,
        )

    return regenerate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--tts-python", default=sys.executable, help="Python for regeneration.")
    parser.add_argument("--whisper-model", default="turbo")
    parser.add_argument("--backend", default="qwen")
    parser.add_argument("--skip-verify", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    run_dir = args.run_dir
    report_path = run_dir / "audio" / "verify_report.json"
    cfg = load_verify_config()

    if args.skip_verify or not cfg["enabled"]:
        write_json(report_path, {"status": "disabled", "ok": True})
        print(report_path)
        return 0

    try:
        speech_dir = run_dir / "audio" / "speech"
        manifest = read_json(speech_dir / "audio_manifest.json")
        if not isinstance(manifest, dict):
            raise ValueError("audio_manifest.json is not an object")
        items = manifest.get("items", [])
        if not items:
            raise ValueError("manifest has no items")

        transcribe_batch = make_transcriber(args.whisper_model)

        regenerate = make_regenerate(
            args.tts_python,
            Path(manifest.get("script", run_dir / "editorial" / "episode_script.json")),
            run_dir / "editorial" / "validation_report.json",
            speech_dir,
            manifest.get("backend", args.backend),
        )

        report = verify(items, transcribe_batch, regenerate, cfg["min_overlap"], cfg["max_rounds"])
        write_json(report_path, report)
        print(report_path)
        if not report["ok"] and cfg["on_fail"] == "block":
            print(
                f"error: {len(report['failed_after_max'])} segment(s) below "
                f"min_overlap={cfg['min_overlap']} after {cfg['max_rounds']} rounds",
                file=sys.stderr,
            )
            return 1
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
