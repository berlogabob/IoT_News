#!/usr/bin/env python3
"""Thin restartable controller for the IoT News pipeline."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
STAGES = ("collect", "report", "script", "tts", "verify", "merge", "archive", "review")


def episode_number(covered: str) -> str:
    return covered.replace("-", "")


def episode_filename(covered: str) -> str:
    return f"IoT Daily Digest, {covered}, Episode {episode_number(covered)}.mp3"


def covered_date(value: str) -> str:
    if value == "yesterday":
        return (date.today() - timedelta(days=1)).isoformat()
    date.fromisoformat(value)
    return value


def run(cmd: list[str]) -> None:
    print("+ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def selected_stages(start: str, end: str) -> tuple[str, ...]:
    start_index = STAGES.index(start)
    end_index = STAGES.index(end)
    if start_index > end_index:
        raise ValueError("--from must be before or equal to --to")
    return STAGES[start_index : end_index + 1]


def paths(run_dir: Path) -> dict[str, Path]:
    covered = run_dir.parent.name
    return {
        "raw": run_dir / "research" / "raw.json",
        "ranked": run_dir / "research" / "ranked_news.json",
        "report": run_dir / "research" / "report.md",
        "content": run_dir / "editorial" / "episode_content.json",
        "script": run_dir / "editorial" / "episode_script.json",
        "validation": run_dir / "editorial" / "validation_report.json",
        "speech": run_dir / "audio" / "speech",
        "verify_report": run_dir / "audio" / "verify_report.json",
        "episode": run_dir / "audio" / episode_filename(covered),
        "legacy_episode": run_dir / "audio" / "episode.mp3",
        "archive": run_dir / "archive",
        "review": run_dir / "review",
    }


def file_ok(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


def stage_outputs(stage: str, files: dict[str, Path]) -> list[Path]:
    if stage == "collect":
        return [files["raw"]]
    if stage == "report":
        return [files["ranked"], files["report"]]
    if stage == "script":
        if files["validation"].exists():
            validation = json.loads(files["validation"].read_text(encoding="utf-8"))
            if validation.get("publishable") is False:
                return [files["content"], files["validation"]]
        return [files["content"], files["script"], files["validation"]]
    if stage == "verify":
        return [files["verify_report"]]
    if stage == "merge":
        return [files["episode"]]
    if stage == "archive":
        return [
            files["archive"] / "episode_annotation.json",
            files["archive"] / "podcast_description.html",
            files["archive"] / "cover.svg",
        ]
    if stage == "review":
        return [
            files["review"] / "audio_qc.json",
            files["review"] / "transcript.json",
            files["review"] / "pronunciation_suggestions.json",
            files["review"] / "review.md",
        ]
    manifest_path = files["speech"] / "audio_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    outputs = [manifest_path]
    for item in manifest.get("items", []):
        path = Path(item.get("path", ""))
        outputs.append(path if path.is_absolute() else ROOT / path)
    return outputs


def verified_outputs(stage: str, files: dict[str, Path]) -> list[str]:
    outputs = stage_outputs(stage, files)
    missing = [str(path) for path in outputs if not file_ok(path)]
    if missing:
        raise ValueError(f"{stage} did not produce: {', '.join(missing)}")
    return [str(path) for path in outputs]


def publishable_script(files: dict[str, Path]) -> bool:
    if not files["validation"].exists():
        return True
    validation = json.loads(files["validation"].read_text(encoding="utf-8"))
    return validation.get("publishable", True) is not False


def write_run_json(run_dir: Path, state: dict) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.json").write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def load_state(run_dir: Path, state: dict) -> dict:
    path = run_dir / "run.json"
    if path.exists():
        previous = json.loads(path.read_text(encoding="utf-8"))
        state["stages"] = previous.get("stages", {})
    return state


def require_not_complete(run_dir: Path, force: bool) -> None:
    path = run_dir / "run.json"
    if force or not path.exists():
        return
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("stages", {}).get("merge", {}).get("status") == "complete":
        raise ValueError(f"completed run exists: {run_dir}; use --force to overwrite")


def snapshot_inputs(run_dir: Path) -> dict:
    snapshot_dir = run_dir / "config"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    for path in sorted((ROOT / "config").glob("*.yaml")):
        shutil.copy2(path, snapshot_dir / path.name)

    characters = yaml.safe_load((ROOT / "config" / "characters.yaml").read_text()) or {}
    pipeline = yaml.safe_load((ROOT / "config" / "pipeline.yaml").read_text()) or {}
    return {
        "config_dir": str(snapshot_dir),
        "tts_provider": characters.get("tts", {}).get("provider"),
        "tts_model": characters.get("tts", {}).get("model_id"),
        "llm_model": pipeline.get("llm", {}).get("model"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="yesterday", type=covered_date)
    parser.add_argument("--version", default="v1_qwen")
    parser.add_argument("--from", dest="start", choices=STAGES, default="collect")
    parser.add_argument("--to", dest="end", choices=STAGES, default="archive")
    parser.add_argument("--backend", choices=("qwen", "qwen_clone"), default="qwen")
    parser.add_argument("--approve-tts", action="store_true")
    parser.add_argument("--offline-script", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--whisper-model", default="turbo")
    parser.add_argument("--skip-verify", action="store_true")
    parser.add_argument("--skip-audio-review-stt", action="store_true")
    args = parser.parse_args()

    run_dir = ROOT / "data" / "runs" / args.date / args.version
    files = paths(run_dir)
    try:
        require_not_complete(run_dir, args.force)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    state = load_state(
        run_dir,
        {
            "date": args.date,
            "version": args.version,
            "backend": args.backend,
            "run_dir": str(run_dir),
            "snapshot": snapshot_inputs(run_dir),
            "stages": {},
        },
    )
    qwen_python = ROOT / "qwen3-tts-vd" / ".venv" / "bin" / "python"
    tts_python = str(qwen_python if qwen_python.exists() else Path(sys.executable))
    py = sys.executable

    try:
        for stage in selected_stages(args.start, args.end):
            state["current_stage"] = stage
            try:
                if stage == "collect":
                    run(
                        [
                            py,
                            "scripts/report_builder.py",
                            "collect",
                            "--date",
                            args.date,
                            "--config",
                            "config/sources.yaml",
                            "--output",
                            str(files["raw"]),
                        ]
                    )
                elif stage == "report":
                    run(
                        [
                            py,
                            "scripts/report_builder.py",
                            "report",
                            "--date",
                            args.date,
                            "--input",
                            str(files["raw"]),
                            "--ranked-output",
                            str(files["ranked"]),
                            "--report-output",
                            str(files["report"]),
                        ]
                    )
                elif stage == "script":
                    cmd = [
                        py,
                        "scripts/script_builder.py",
                        "--input",
                        str(files["ranked"]),
                        "--output",
                        str(files["script"]),
                        "--content-output",
                        str(files["content"]),
                        "--validation-report",
                        str(files["validation"]),
                        "--episode-id",
                        f"{args.date}--{args.version}",
                        "--news-date",
                        args.date,
                    ]
                    if args.offline_script:
                        cmd.append("--offline")
                    if args.approve_tts:
                        cmd.append("--approve")
                    run(cmd)
                elif stage == "tts":
                    run(
                        [
                            tts_python,
                            "scripts/podcast_generator.py",
                            "--script",
                            str(files["script"]),
                            "--validation-report",
                            str(files["validation"]),
                            "--output",
                            str(files["speech"]),
                            "--backend",
                            args.backend,
                        ]
                    )
                elif stage == "verify":
                    cmd = [
                        py,
                        "scripts/verify_segments.py",
                        "--run-dir",
                        str(run_dir),
                        "--tts-python",
                        tts_python,
                        "--whisper-model",
                        args.whisper_model,
                        "--backend",
                        args.backend,
                    ]
                    if args.skip_verify:
                        cmd.append("--skip-verify")
                    run(cmd)
                elif stage == "merge":
                    merge_cmd = [
                        py,
                        "scripts/merge_podcast_audio.py",
                        "--input",
                        str(files["speech"]),
                        "--output",
                        str(files["episode"]),
                    ]
                    mix = yaml.safe_load(
                        (ROOT / "config" / "pipeline.yaml").read_text()
                    ).get("mix", {}) or {}
                    if mix.get("music"):
                        merge_cmd += ["--music", str(mix["music"])]
                        merge_cmd += ["--music-db", str(mix.get("music_db", -20))]
                        merge_cmd += ["--fade", str(mix.get("fade_sec", 2))]
                        if mix.get("duck", True):
                            merge_cmd.append("--duck")
                    run(merge_cmd)
                    if files["legacy_episode"].exists() or files["legacy_episode"].is_symlink():
                        files["legacy_episode"].unlink()
                    files["legacy_episode"].symlink_to(files["episode"].name)
                elif stage == "archive":
                    run(
                        [
                            py,
                            "scripts/archive_episode.py",
                            "--run-dir",
                            str(run_dir),
                        ]
                    )
                elif stage == "review":
                    cmd = [
                        py,
                        "scripts/review_episode_audio.py",
                        "--run-dir",
                        str(run_dir),
                        "--whisper-model",
                        args.whisper_model,
                    ]
                    if args.skip_audio_review_stt:
                        cmd.append("--skip-stt")
                    run(cmd)
                state["stages"][stage] = {
                    "status": "complete",
                    "outputs": verified_outputs(stage, files),
                }
                write_run_json(run_dir, state)
                if stage == "script" and not publishable_script(files):
                    state["status"] = "no_new_items"
                    write_run_json(run_dir, state)
                    print(run_dir)
                    return 0
            except (subprocess.CalledProcessError, OSError, ValueError) as exc:
                state["stages"][stage] = {"status": "failed", "error": str(exc)}
                write_run_json(run_dir, state)
                raise
        print(run_dir)
        return 0
    except (subprocess.CalledProcessError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
