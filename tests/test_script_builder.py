import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import jsonschema
import yaml


ROOT = Path(__file__).resolve().parent.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCRIPT_BUILDER = load_module("script_builder", ROOT / "scripts" / "script_builder.py")
PODCAST_GENERATOR = load_module(
    "podcast_generator", ROOT / "scripts" / "podcast_generator.py"
)


class ScriptBuilderTests(unittest.TestCase):
    def setUp(self):
        self.config = yaml.safe_load(
            (ROOT / "config" / "pipeline.yaml").read_text(encoding="utf-8")
        )
        self.schema = json.loads(
            (ROOT / "schemas" / "episode_script.schema.json").read_text(
                encoding="utf-8"
            )
        )
        self.articles = [
            {
                "article_id": "article_001",
                "title": "Edge AI update",
                "summary": "A useful edge artificial intelligence update with enough context for a spoken news line.",
                "link": "https://example.com/edge-ai",
                "category": "ai",
            },
            {
                "article_id": "article_002",
                "title": "IoT sensor update",
                "summary": "A practical sensor update with enough context for a second spoken news line.",
                "link": "https://example.com/iot",
                "category": "iot",
            },
        ]
        self.hosts, self.guest = SCRIPT_BUILDER.select_speakers(
            self.config, self.articles
        )
        self.script = SCRIPT_BUILDER.deterministic_script(
            self.articles, self.config, "test-episode", self.hosts, self.guest
        )

    def test_fallback_is_canonical(self):
        SCRIPT_BUILDER.validate_script(self.script, self.schema)
        self.assertEqual(self.script["hosts"], ["host_maksim", "host_anna"])
        self.assertEqual(self.script["guest"], "expert_ai")
        self.assertEqual(
            SCRIPT_BUILDER.semantic_errors(self.script, self.config, self.guest),
            [],
        )

    def test_fallback_keeps_spoken_lines_russian_first(self):
        lines = [
            line
            for segment in self.script["segments"]
            for line in segment["lines"]
            if line["source_ids"]
        ]
        self.assertGreaterEqual(len(lines), 10)
        for line in lines:
            self.assertGreaterEqual(
                SCRIPT_BUILDER.russian_letter_ratio(line["text"]), 0.8
            )
            self.assertNotIn(self.articles[0]["summary"], line["text"])

    def test_money_context_handles_words(self):
        self.assertEqual(
            SCRIPT_BUILDER.money_context({"title": "$180 billion market", "summary": ""}),
            "В новости упоминается сумма: 180 миллиардов долларов.",
        )

    def test_episode_content_validates_and_feeds_script(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "memory.sqlite"
            content = SCRIPT_BUILDER.build_episode_content(
                self.articles, self.config, "episode-1", "2026-06-22", db
            )
            schema = json.loads(
                (ROOT / "schemas" / "episode_content.schema.json").read_text(
                    encoding="utf-8"
                )
            )

            SCRIPT_BUILDER.validate_content(content, schema)
            self.assertEqual(content["items"][0]["memory_status"], "new")
            script = SCRIPT_BUILDER.deterministic_script(
                content["items"], self.config, "episode-1", self.hosts, self.guest
            )
            self.assertEqual(script["sources"][0]["source_id"], "article_001")

    def test_episode_content_can_record_no_new_items(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "memory.sqlite"
            conn = SCRIPT_BUILDER.news_memory.connect(db)
            existing = []
            for article in self.articles:
                memory = SCRIPT_BUILDER.news_memory.classify(conn, article)
                existing.append(
                    {
                        **memory,
                        "title": article["title"],
                        "url": article["link"],
                        "cleaned_text": "covered",
                    }
                )
            SCRIPT_BUILDER.news_memory.mark_covered(
                conn, existing, "episode-old", "2026-06-21", "note"
            )

            content = SCRIPT_BUILDER.build_episode_content(
                self.articles, self.config, "episode-new", "2026-06-22", db
            )
            schema = json.loads(
                (ROOT / "schemas" / "episode_content.schema.json").read_text(
                    encoding="utf-8"
                )
            )

            SCRIPT_BUILDER.validate_content(content, schema)
            self.assertEqual(content["status"], "no_new_items")
            self.assertEqual(content["items"], [])
            self.assertEqual(content["skipped_repeat_count"], 2)

    def test_malformed_llm_response_is_rejected(self):
        with self.assertRaises(json.JSONDecodeError):
            SCRIPT_BUILDER._json_content("not json")
        with self.assertRaises(ValueError):
            SCRIPT_BUILDER.apply_llm_text(self.script, {"title": "Missing lines"}, 500)

    def test_unknown_speaker_and_unsupported_claim_are_rejected(self):
        script = json.loads(json.dumps(self.script))
        lines = script["segments"][0]["lines"]
        lines[1]["speaker"] = "unknown"
        lines[1]["source_ids"] = ["missing"]
        errors = SCRIPT_BUILDER.semantic_errors(script, self.config, self.guest)
        self.assertTrue(any("unknown speaker" in error for error in errors))
        self.assertTrue(any("unknown sources" in error for error in errors))

    def test_oversized_line_is_rejected_by_schema(self):
        script = json.loads(json.dumps(self.script))
        script["segments"][0]["lines"][0]["text"] = "я" * 501
        with self.assertRaises(jsonschema.ValidationError):
            SCRIPT_BUILDER.validate_script(script, self.schema)

    def test_tts_requires_matching_explicit_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            script_path = directory / "episode_script.json"
            report_path = directory / "validation_report.json"
            script_path.write_text(
                json.dumps(self.script, ensure_ascii=False), encoding="utf-8"
            )
            report = {
                "script": str(script_path.resolve()),
                "valid": True,
                "approved": False,
            }
            report_path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaises(ValueError):
                PODCAST_GENERATOR.require_canonical_approval(script_path, report_path)
            report["approved"] = True
            report_path.write_text(json.dumps(report), encoding="utf-8")
            PODCAST_GENERATOR.require_canonical_approval(script_path, report_path)
            report["script"] = "episode_script.json"
            report_path.write_text(json.dumps(report), encoding="utf-8")
            PODCAST_GENERATOR.require_canonical_approval(script_path, report_path)

    def test_zero_byte_audio_is_not_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "segment.mp3"
            self.assertFalse(PODCAST_GENERATOR.output_complete(path))
            path.write_bytes(b"")
            self.assertFalse(PODCAST_GENERATOR.output_complete(path))
            path.write_bytes(b"audio")
            self.assertTrue(PODCAST_GENERATOR.output_complete(path))

    def test_tts_generation_kwargs_are_passed_from_config(self):
        kwargs = PODCAST_GENERATOR.generation_kwargs(
            {
                "generation": {
                    "do_sample": False,
                    "temperature": 0.2,
                    "ignored": "nope",
                }
            }
        )
        self.assertEqual(kwargs, {"temperature": 0.2, "do_sample": False})
        with self.assertRaises(ValueError):
            PODCAST_GENERATOR.generation_kwargs({"generation": []})

    def test_voice_seed_is_explicit_or_stable_fallback(self):
        self.assertEqual(
            PODCAST_GENERATOR.voice_seed("host_maksim", {"voice_seed": 1101}), 1101
        )
        self.assertEqual(
            PODCAST_GENERATOR.voice_seed("new_speaker", {}),
            PODCAST_GENERATOR.voice_seed("new_speaker", {}),
        )

    def test_seed_torch_seeds_available_backends(self):
        class Cuda:
            def __init__(self):
                self.seed = None

            def is_available(self):
                return True

            def manual_seed_all(self, seed):
                self.seed = seed

        class Mps:
            def __init__(self):
                self.seed = None

            def manual_seed(self, seed):
                self.seed = seed

        class Torch:
            def __init__(self):
                self.seed = None
                self.cuda = Cuda()
                self.mps = Mps()

            def manual_seed(self, seed):
                self.seed = seed

        torch = Torch()
        PODCAST_GENERATOR.seed_torch(torch, 42)
        self.assertEqual(torch.seed, 42)
        self.assertEqual(torch.cuda.seed, 42)
        self.assertEqual(torch.mps.seed, 42)

    def test_voice_ref_uses_explicit_file_or_first_wav(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            ref_dir = directory / "refs"
            ref_dir.mkdir()
            (ref_dir / "b.wav").write_bytes(b"wav")
            (ref_dir / "a.wav").write_bytes(b"wav")

            self.assertEqual(
                PODCAST_GENERATOR.voice_ref({"voice_ref": str(ref_dir / "b.wav")}),
                ref_dir / "b.wav",
            )
            old_root = PODCAST_GENERATOR.PROJECT_ROOT
            PODCAST_GENERATOR.PROJECT_ROOT = directory
            try:
                self.assertEqual(
                    PODCAST_GENERATOR.voice_ref({"voice_ref_dir": "refs"}),
                    ref_dir / "a.wav",
                )
            finally:
                PODCAST_GENERATOR.PROJECT_ROOT = old_root


if __name__ == "__main__":
    unittest.main()
