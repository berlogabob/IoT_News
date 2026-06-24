import gc
import os
from pathlib import Path

os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

import numpy as np
import soundfile as sf
import torch
import yaml
from qwen_tts import Qwen3TTSModel


# --- Configuration ---
BASE_DIR = Path(__file__).resolve().parent
CHARACTER_CONFIG_PATH = BASE_DIR / "characters.yaml"
OUTPUT_DIR = BASE_DIR / "data" / "voice_refs"
MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
NUM_VARIATIONS = 10


def load_character_config(path: Path) -> dict:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except FileNotFoundError:
        raise SystemExit(f"ERROR: Configuration file not found: {path}")
    except yaml.YAMLError as e:
        raise SystemExit(f"ERROR: Failed to parse YAML file: {e}")

    characters = data.get("characters")
    if not isinstance(characters, dict) or not characters:
        raise SystemExit("ERROR: YAML must contain non-empty 'characters' mapping.")

    return data


def normalize_text(value: str) -> str:
    return " ".join(str(value or "").split())


def to_numpy_audio(wav):
    if isinstance(wav, torch.Tensor):
        wav = wav.detach().cpu().numpy()
    return np.asarray(wav, dtype=np.float32)


def trim_leading_noise(wav, sr, threshold=0.015, padding_ms=30, max_trim_ms=700):
    """Remove low-level leading breath/noise without cutting too far."""
    wav = to_numpy_audio(wav)

    if wav.ndim > 1:
        energy = np.max(np.abs(wav), axis=1)
    else:
        energy = np.abs(wav)

    above = np.flatnonzero(energy > threshold)
    if len(above) == 0:
        return wav

    max_trim = int(sr * max_trim_ms / 1000)
    padding = int(sr * padding_ms / 1000)
    start = max(0, int(above[0]) - padding)
    start = min(start, max_trim)

    return wav[start:]


def generate_voice(
    model: Qwen3TTSModel,
    text: str,
    language: str,
    instruct_prompt: str,
    output_filename: Path,
) -> bool:
    try:
        wavs, sr = model.generate_voice_design(
            text=text,
            language=language,
            instruct=instruct_prompt,
        )

        audio = trim_leading_noise(wavs[0], sr)
        sf.write(str(output_filename), audio, sr)

        print(f"SUCCESS: {output_filename}")
        return True

    except Exception as e:
        print(f"FAILURE: {output_filename}: {e}")
        return False


def main():
    print("--- Starting Voice Reference Generation ---")

    char_config = load_character_config(CHARACTER_CONFIG_PATH)
    characters = char_config["characters"]
    print(f"Loaded characters: {len(characters)}")

    print(f"Loading model: {MODEL_ID}")
    try:
        model = Qwen3TTSModel.from_pretrained(
            MODEL_ID,
            device_map="mps",
            dtype=torch.float16,
        )
    except Exception as e:
        raise SystemExit(f"FATAL ERROR: Failed to load TTS model: {e}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output root: {OUTPUT_DIR}")

    generated = 0
    failed = 0

    for speaker_id, config in characters.items():
        print(f"\n--- Processing character: {speaker_id} ---")

        voice_ref_dir = config.get("voice_ref_dir")
        if not voice_ref_dir:
            print(f"WARNING: 'voice_ref_dir' is not set for {speaker_id}. Skipping.")
            continue

        # Treat relative YAML paths as relative to this script directory.
        voice_ref_dir = Path(voice_ref_dir)
        if not voice_ref_dir.is_absolute():
            voice_ref_dir = BASE_DIR / voice_ref_dir

        voice_ref_dir.mkdir(parents=True, exist_ok=True)

        reference_text = normalize_text(config.get("reference_text"))
        voice_description = normalize_text(config.get("voice_description"))
        language = config.get("default_language", "Russian")

        if not reference_text:
            print(f"WARNING: empty reference_text for {speaker_id}. Skipping.")
            continue

        if not voice_description:
            print(f"WARNING: empty voice_description for {speaker_id}. Skipping.")
            continue

        for i in range(1, NUM_VARIATIONS + 1):
            output_filename = voice_ref_dir / f"{speaker_id}_v{i:02d}.wav"

            instruct_prompt = (
                f"{voice_description} "
                f"Чистая студийная запись без слышного дыхания перед первой фразой. "
                f"Без предыхания в начале, без шума, без длинной паузы. "
                f"Это вариация голоса номер {i}; сохраняй тот же персонаж, но с небольшой естественной разницей тембра."
            )

            print(f"Generating {speaker_id} variation {i}/{NUM_VARIATIONS}...")

            ok = generate_voice(
                model=model,
                text=reference_text,
                language=language,
                instruct_prompt=instruct_prompt,
                output_filename=output_filename,
            )

            if ok:
                generated += 1
            else:
                failed += 1

            gc.collect()
            if torch.backends.mps.is_available():
                torch.mps.empty_cache()

    print("\n--- Voice Generation Complete ---")
    print(f"Generated files: {generated}")
    print(f"Failed files: {failed}")
    print(f"Expected files: {len(characters) * NUM_VARIATIONS}")


if __name__ == "__main__":
    main()
