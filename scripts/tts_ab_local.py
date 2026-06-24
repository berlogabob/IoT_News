#!/usr/bin/env python3
"""Run local TTS A/B candidates against the approved ten-line script."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCRIPT = ROOT / "examples" / "tts_ab" / "episode_script.json"
DEFAULT_CONFIG = ROOT / "config" / "characters.yaml"


def lines(script_path: Path) -> list[dict]:
    data = json.loads(script_path.read_text(encoding="utf-8"))
    return [line for segment in data["segments"] for line in segment["lines"]]


def ref_for(characters: dict, speaker: str) -> tuple[str, str]:
    character = characters[speaker]
    ref = character.get("voice_ref")
    if ref:
        path = ROOT / ref
    else:
        wavs = sorted((ROOT / character["voice_ref_dir"]).glob("*.wav"))
        if not wavs:
            raise RuntimeError(f"no reference wav for {speaker}")
        path = wavs[0]
    if not path.exists() or path.stat().st_size == 0:
        raise RuntimeError(f"reference wav missing for {speaker}: {path}")
    return str(path), " ".join(str(character.get("reference_text", "")).split())


def run_omnivoice(items: list[dict], characters: dict, output: Path) -> list[dict]:
    import soundfile as sf
    import torch
    from omnivoice import OmniVoice

    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="mps", dtype=torch.float16)
    manifest = []
    for index, item in enumerate(items):
        ref_wav, ref_text = ref_for(characters, item["speaker"])
        path = output / f"{index:03d}_{item['speaker']}.wav"
        if not path.exists() or path.stat().st_size == 0:
            audio = model.generate(text=item["text"], ref_audio=ref_wav, ref_text=ref_text)
            sf.write(path, audio[0], 24000)
        manifest.append({**item, "path": str(path), "voice": ref_wav})
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", choices=("omnivoice",))
    parser.add_argument("--script", type=Path, default=DEFAULT_SCRIPT)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    characters = yaml.safe_load(args.config.read_text(encoding="utf-8"))["characters"]
    args.output.mkdir(parents=True, exist_ok=True)
    items = lines(args.script)
    manifest = run_omnivoice(items, characters, args.output)
    (args.output / "audio_manifest.json").write_text(
        json.dumps(
            {"candidate": args.candidate, "script": str(args.script), "items": manifest},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"ready: {len(manifest)} files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
