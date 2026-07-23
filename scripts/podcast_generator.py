#!/usr/bin/env python3
"""Validate a podcast script and synthesize one audio file per line."""

from __future__ import annotations

import argparse
import json
import re
import sys
import zlib
from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "characters.yaml"
DEFAULT_PRONUNCIATION = PROJECT_ROOT / "config" / "pronunciation.yaml"
DEFAULT_QWEN_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
DEFAULT_QWEN_CLONE_MODEL = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
MARKER_RE = re.compile(r"\[[A-Z_:-]+\]")
GENERATION_KEYS = {
    "do_sample",
    "top_k",
    "top_p",
    "temperature",
    "repetition_penalty",
    "subtalker_dosample",
    "subtalker_top_k",
    "subtalker_top_p",
    "subtalker_temperature",
    "max_new_tokens",
}

SPECIAL_MARKERS = {
    "[ACRONYM:AI]": "эй-ай",
    "[ACRONYM:ML]": "эм-эл",
    "[ACRONYM:LLM]": "эл-эл-эм",
    "[PAUSE:SHORT]": "...",
    "[PAUSE:LONG]": ".....",
    "[INTERRUPTION]": "—",
}


def load_config(path: Path) -> tuple[dict, dict]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise ValueError(f"config not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML in {path}: {exc}") from exc

    tts = data.get("tts", {})
    characters = data.get("characters")
    if not isinstance(tts, dict):
        raise ValueError("config 'tts' value must be a mapping")
    if not isinstance(characters, dict) or not characters:
        raise ValueError("config must contain a non-empty 'characters' mapping")
    return tts, characters


def load_pronunciation(path: Path = DEFAULT_PRONUNCIATION) -> dict[str, str]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise ValueError(f"pronunciation config not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML in {path}: {exc}") from exc
    terms = data.get("terms", {})
    if not isinstance(terms, dict):
        raise ValueError("pronunciation config 'terms' value must be a mapping")
    return {str(term): str(spoken) for term, spoken in terms.items()}


def apply_pronunciation(text: str, terms: dict[str, str]) -> str:
    for term, spoken in terms.items():
        text = re.sub(rf"\b{re.escape(term)}\b", spoken, text, flags=re.IGNORECASE)
    return text


def clean_text(text: str, terms: dict[str, str] | None = None) -> str:
    for marker, replacement in SPECIAL_MARKERS.items():
        text = text.replace(marker, replacement)
    text = MARKER_RE.sub("", text)
    text = apply_pronunciation(text, terms or load_pronunciation())
    return re.sub(r"\s+", " ", text).strip()


def _script_items(data: object) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("lines"), list):
        return data["lines"]
    if isinstance(data, dict) and isinstance(data.get("segments"), list):
        if not all(
            isinstance(segment, dict) and isinstance(segment.get("lines"), list)
            for segment in data["segments"]
        ):
            raise ValueError("each segment must contain a 'lines' list")
        return [line for segment in data["segments"] for line in segment["lines"]]
    raise ValueError(
        "script must be a list, an object with 'lines', or an object with 'segments[].lines'"
    )


def load_script(
    path: Path,
    characters: dict,
    aliases: dict,
    default_speaker: str,
    max_chars: int,
    limit: int | None,
    pronunciation: dict[str, str] | None = None,
) -> list[dict]:
    try:
        items = _script_items(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError as exc:
        raise ValueError(f"script not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc

    lines = []
    for index, item in enumerate(items[:limit] if limit is not None else items):
        if isinstance(item, str):
            speaker, text, line_id, pause_ms = (
                default_speaker,
                item,
                f"line_{index:03d}",
                0,
            )
        elif isinstance(item, dict):
            speaker = item.get("speaker", default_speaker)
            text = item.get("text", "")
            line_id = item.get("line_id", f"line_{index:03d}")
            pause_ms = item.get("pause_after_ms", 0)
        else:
            raise ValueError(f"item {index} must be a string or object")

        if not isinstance(speaker, str):
            raise ValueError(f"item {index} speaker must be a string")
        speaker = aliases.get(speaker, speaker)
        text = clean_text(str(text), pronunciation)
        if speaker not in characters:
            raise ValueError(f"item {index} uses unknown speaker: {speaker}")
        if not text:
            raise ValueError(f"item {index} has empty text")
        if len(text) > max_chars:
            raise ValueError(f"item {index} exceeds {max_chars} characters")
        if not isinstance(pause_ms, int) or not 0 <= pause_ms <= 3000:
            raise ValueError(f"item {index} has invalid pause_after_ms")
        lines.append(
            {
                "line_id": str(line_id),
                "speaker": speaker,
                "text": text,
                "pause_after_ms": pause_ms,
            }
        )

    if not lines:
        raise ValueError("script contains no lines")
    return lines


def require_canonical_approval(script_path: Path, report_path: Path | None) -> None:
    data = json.loads(script_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        return
    report_path = report_path or script_path.with_name("validation_report.json")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(
            f"approved validation report not found: {report_path}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid validation report: {exc}") from exc
    reported_script = Path(report.get("script", ""))
    if not reported_script.is_absolute():
        reported_script = report_path.parent / reported_script
    if reported_script.resolve() != script_path.resolve():
        raise ValueError("validation report belongs to a different script")
    if not report.get("valid") or not report.get("approved"):
        raise ValueError(
            "canonical script must be valid and explicitly approved before TTS"
        )


def parse_only(value: str | None) -> set[int] | None:
    if not value:
        return None
    try:
        indices = {int(part) for part in value.split(",") if part.strip()}
    except ValueError as exc:
        raise ValueError(f"--only must be a comma list of integers: {value}") from exc
    if not indices:
        raise ValueError("--only is empty")
    return indices


def output_complete(path: Path) -> bool:
    # ponytail: size check catches interrupted writes; add ffprobe only if non-empty corrupt files appear.
    return path.exists() and path.stat().st_size > 0


def generation_kwargs(tts: dict) -> dict:
    generation = tts.get("generation", {})
    if not isinstance(generation, dict):
        raise ValueError("tts.generation must be a mapping")
    return {key: generation[key] for key in GENERATION_KEYS if key in generation}


def voice_seed(speaker: str, character: dict) -> int:
    return int(character.get("voice_seed", zlib.crc32(speaker.encode("utf-8"))))


def seed_torch(torch, seed: int) -> None:
    torch.manual_seed(seed)
    if hasattr(torch, "mps"):
        torch.mps.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def voice_ref(character: dict) -> Path:
    ref = character.get("voice_ref")
    if ref:
        path = Path(ref)
    else:
        ref_dir = character.get("voice_ref_dir")
        if not ref_dir:
            raise RuntimeError("voice_ref_dir is missing")
        ref_wavs = sorted((PROJECT_ROOT / ref_dir).glob("*.wav"))
        if not ref_wavs:
            raise RuntimeError(f"no reference wav in {ref_dir}")
        return ref_wavs[0]
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    if not output_complete(path):
        raise RuntimeError(f"reference wav is missing: {path}")
    return path


def synthesize_qwen(
    lines: list[dict],
    characters: dict,
    output_dir: Path,
    overwrite: bool,
    model_id: str,
    device: str,
    dtype_name: str,
    generate_kwargs: dict | None = None,
    only: set[int] | None = None,
) -> list[dict]:
    try:
        import soundfile as sf
        import torch
        from qwen_tts import Qwen3TTSModel
    except ModuleNotFoundError as exc:
        qwen_python = PROJECT_ROOT / "qwen3-tts-vd" / ".venv" / "bin" / "python"
        raise RuntimeError(f"run Qwen synthesis with {qwen_python}") from exc

    dtype = getattr(torch, dtype_name, None)
    if dtype is None:
        raise RuntimeError(f"unknown torch dtype: {dtype_name}")
    print(f"loading {model_id} on {device}/{dtype_name}")
    model = Qwen3TTSModel.from_pretrained(model_id, device_map=device, dtype=dtype)
    generate_kwargs = generate_kwargs or {}

    results = []
    for index, line in enumerate(lines):
        character = characters[line["speaker"]]
        seed = voice_seed(line["speaker"], character)
        description = " ".join(str(character.get("voice_description", "")).split())
        if not description:
            raise RuntimeError(f"voice_description is missing for {line['speaker']}")
        output = output_dir / f"{index:03d}_{line['speaker']}.wav"
        regen = overwrite or (only is not None and index in only)
        if output_complete(output) and not regen:
            status = "skipped"
        else:
            print(f"generate {output.name}: {line['text'][:80]}")
            seed_torch(torch, seed)
            wavs, sample_rate = model.generate_voice_design(
                text=line["text"],
                language=character.get("default_language", "Russian"),
                instruct=description,
                **generate_kwargs,
            )
            sf.write(output, wavs[0], sample_rate)
            status = "success"
        results.append(
            {
                **line,
                "voice": line["speaker"],
                "voice_seed": seed,
                "path": str(output),
                "status": status,
            }
        )
    return results


def synthesize_qwen_clone(
    lines: list[dict],
    characters: dict,
    output_dir: Path,
    overwrite: bool,
    model_id: str,
    device: str,
    dtype_name: str,
    x_vector_only: bool,
    generate_kwargs: dict | None = None,
    only: set[int] | None = None,
) -> list[dict]:
    refs = {
        speaker: voice_ref(characters[speaker])
        for speaker in sorted({line["speaker"] for line in lines})
    }
    try:
        import soundfile as sf
        import torch
        from qwen_tts import Qwen3TTSModel
    except ModuleNotFoundError as exc:
        qwen_python = PROJECT_ROOT / "qwen3-tts-vd" / ".venv" / "bin" / "python"
        raise RuntimeError(f"run Qwen synthesis with {qwen_python}") from exc

    dtype = getattr(torch, dtype_name, None)
    if dtype is None:
        raise RuntimeError(f"unknown torch dtype: {dtype_name}")
    print(f"loading {model_id} on {device}/{dtype_name}")
    model = Qwen3TTSModel.from_pretrained(model_id, device_map=device, dtype=dtype)
    generate_kwargs = generate_kwargs or {}
    prompts = {}
    results = []
    for index, line in enumerate(lines):
        character = characters[line["speaker"]]
        seed = voice_seed(line["speaker"], character)
        output = output_dir / f"{index:03d}_{line['speaker']}.wav"
        ref_wav = refs[line["speaker"]]
        ref_text = " ".join(str(character.get("reference_text", "")).split())
        if not ref_text and not x_vector_only:
            raise RuntimeError(f"reference_text is missing for {line['speaker']}")
        regen = overwrite or (only is not None and index in only)
        if output_complete(output) and not regen:
            status = "skipped"
        else:
            print(f"clone {output.name}: {line['text'][:80]}")
            prompt = prompts.get(line["speaker"])
            if prompt is None:
                seed_torch(torch, seed)
                prompt = model.create_voice_clone_prompt(
                    ref_audio=str(ref_wav),
                    ref_text=None if x_vector_only else ref_text,
                    x_vector_only_mode=x_vector_only,
                )[0]
                prompts[line["speaker"]] = prompt
            seed_torch(torch, seed)
            wavs, sample_rate = model.generate_voice_clone(
                text=line["text"],
                language=character.get("default_language", "Russian"),
                voice_clone_prompt=[prompt],
                **generate_kwargs,
            )
            sf.write(output, wavs[0], sample_rate)
            status = "success"
        results.append(
            {
                **line,
                "voice": line["speaker"],
                "voice_ref": str(ref_wav),
                "voice_seed": seed,
                "path": str(output),
                "status": status,
            }
        )
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and synthesize an IoT News podcast script."
    )
    parser.add_argument("--script", type=Path, required=True, help="Input JSON script.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/speech"),
        help="Output segment directory.",
    )
    parser.add_argument(
        "--config", type=Path, default=DEFAULT_CONFIG, help="Character/TTS YAML config."
    )
    parser.add_argument(
        "--validation-report",
        type=Path,
        help="Approval report for a canonical episode script.",
    )
    parser.add_argument(
        "--backend",
        choices=("qwen", "qwen_clone"),
        help="Overrides tts.provider in config.",
    )
    parser.add_argument("--speaker", help="Default speaker for a JSON list of strings.")
    parser.add_argument("--limit", type=int, help="Generate only the first N lines.")
    parser.add_argument(
        "--only",
        help="Regenerate only these segment indices, e.g. '7,12' (implies overwrite for them).",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Regenerate existing segments."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print the plan without loading TTS.",
    )
    parser.add_argument("--model-id", help="Overrides the Qwen model id.")
    parser.add_argument(
        "--device", help="Overrides the Qwen device, for example mps or cpu."
    )
    parser.add_argument("--dtype", help="Overrides the Qwen torch dtype.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        tts, characters = load_config(args.config)
        backend = args.backend or tts.get("provider", "qwen")
        if backend not in ("qwen", "qwen_clone"):
            raise ValueError(f"unsupported TTS backend: {backend}")
        if args.limit is not None and args.limit < 1:
            raise ValueError("--limit must be at least 1")
        only = parse_only(args.only)
        aliases = tts.get(
            "speaker_aliases", {"host_a": "host_maksim", "host_b": "host_anna"}
        )
        pronunciation = load_pronunciation()
        lines = load_script(
            args.script,
            characters,
            aliases,
            args.speaker or tts.get("default_speaker", "host_maksim"),
            int(tts.get("max_chars_per_line", 500)),
            args.limit,
            pronunciation,
        )
        print(f"validated {len(lines)} lines; backend={backend}; output={args.output}")
        if args.dry_run:
            speakers = sorted({line["speaker"] for line in lines})
            print(f"speakers: {', '.join(speakers)}")
            return 0

        require_canonical_approval(args.script, args.validation_report)
        args.output.mkdir(parents=True, exist_ok=True)
        if backend == "qwen_clone":
            model_id = args.model_id or tts.get(
                "clone_model_id", DEFAULT_QWEN_CLONE_MODEL
            )
            results = synthesize_qwen_clone(
                lines,
                characters,
                args.output,
                args.overwrite,
                model_id,
                args.device or tts.get("clone_device") or tts.get("device", "mps"),
                args.dtype or tts.get("clone_dtype") or tts.get("dtype", "float16"),
                bool(tts.get("clone_x_vector_only", False)),
                generation_kwargs(tts),
                only,
            )
        else:
            model_id = args.model_id or tts.get("model_id", DEFAULT_QWEN_MODEL)
            results = synthesize_qwen(
                lines,
                characters,
                args.output,
                args.overwrite,
                model_id,
                args.device or tts.get("device", "mps"),
                args.dtype or tts.get("dtype", "float16"),
                generation_kwargs(tts),
                only,
            )

        manifest = {
            "script": str(args.script.resolve()),
            "backend": backend,
            "model": model_id,
            "generation": generation_kwargs(tts),
            "items": results,
        }
        (args.output / "audio_manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(
            f"ready: {len(results)} segments and {args.output / 'audio_manifest.json'}"
        )
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
