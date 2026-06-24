import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PODCAST_GENERATOR = load_module(
    "podcast_generator_for_stability", ROOT / "scripts" / "podcast_generator.py"
)
REVIEW = load_module(
    "review_episode_audio", ROOT / "scripts" / "review_episode_audio.py"
)
APPLY = load_module(
    "apply_pronunciation_fixes", ROOT / "scripts" / "apply_pronunciation_fixes.py"
)


class StabilityLayerTests(unittest.TestCase):
    def test_pronunciation_yaml_loads_and_replaces_terms(self):
        terms = PODCAST_GENERATOR.load_pronunciation(
            ROOT / "config" / "pronunciation.yaml"
        )
        text = PODCAST_GENERATOR.clean_text("AI управляет IoT API.", terms)
        self.assertIn("Эй-Ай", text)
        self.assertIn("Ай-О-Ти", text)
        self.assertIn("Эй-Пи-Ай", text)

    def test_unknown_acronym_suggests_without_mutating_config(self):
        lines = [{"line_id": "line_001", "text": "MQTT помогает IoT устройствам."}]
        suggestions = REVIEW.pronunciation_suggestions(
            lines, {"text": "эм кью ти ти помогает устройствам", "segments": []}, {"IoT": "Ай-О-Ти"}
        )
        self.assertTrue(
            any(item["reason"] == "unknown_acronym" for item in suggestions)
        )
        self.assertTrue(
            any(item["source_text"] == "MQTT" for item in suggestions)
        )

    def test_expected_dictionary_terms_map_to_line_ids(self):
        lines = [{"line_id": "line_007", "text": "Сегодня AI выходит в прод."}]
        suggestions = REVIEW.pronunciation_suggestions(
            lines, {"text": "сегодня выходит в прод", "segments": []}, {"AI": "Эй-Ай"}
        )
        self.assertIn(
            {
                "source_text": "AI",
                "suggested_spoken": "Эй-Ай",
                "reason": "missing_in_transcript",
                "line_ids": ["line_007"],
            },
            suggestions,
        )

    def test_silencedetect_parser(self):
        stderr = """
        [silencedetect @ x] silence_start: 1.25
        [silencedetect @ x] silence_end: 3.75 | silence_duration: 2.5
        [silencedetect @ x] silence_start: 5.0
        [silencedetect @ x] silence_end: 5.5 | silence_duration: 0.5
        """
        self.assertEqual(
            REVIEW.parse_silences(stderr, 2.0),
            [{"start_sec": 1.25, "end_sec": 3.75, "duration_sec": 2.5}],
        )

    def test_apply_fixes_updates_script_and_deletes_only_changed_wavs(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            script_path = run_dir / "editorial" / "episode_script.json"
            speech_dir = run_dir / "audio" / "speech"
            script_path.parent.mkdir(parents=True)
            speech_dir.mkdir(parents=True)
            wav_1 = speech_dir / "000_host.wav"
            wav_2 = speech_dir / "001_host.wav"
            wav_1.write_bytes(b"wav1")
            wav_2.write_bytes(b"wav2")
            script = {
                "segments": [
                    {
                        "lines": [
                            {"line_id": "line_001", "text": "AI для датчиков."},
                            {"line_id": "line_002", "text": "Обычная строка."},
                        ]
                    }
                ]
            }
            script_path.write_text(
                json.dumps(script, ensure_ascii=False), encoding="utf-8"
            )
            (speech_dir / "audio_manifest.json").write_text(
                json.dumps(
                    {
                        "items": [
                            {"line_id": "line_001", "path": str(wav_1)},
                            {"line_id": "line_002", "path": str(wav_2)},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            dictionary = run_dir / "pronunciation.yaml"
            dictionary.write_text("terms:\n  AI: Эй-Ай\n", encoding="utf-8")

            result = APPLY.apply_run(run_dir, dictionary, dry_run=False)

            updated = json.loads(script_path.read_text(encoding="utf-8"))
            text = updated["segments"][0]["lines"][0]["text"]
            self.assertEqual(text, "Эй-Ай для датчиков.")
            self.assertEqual(result["changed_line_ids"], ["line_001"])
            self.assertFalse(wav_1.exists())
            self.assertTrue(wav_2.exists())


if __name__ == "__main__":
    unittest.main()
