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


ARCHIVE = load_module("archive_episode", ROOT / "scripts" / "archive_episode.py")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def make_run(root: Path, with_source_image: bool = True) -> Path:
    run = root / "data" / "runs" / "2026-06-22" / "test_v1"
    source_image = root / "source.png"
    image_urls = []
    if with_source_image:
        source_image.write_bytes(b"png")
        image_urls = [source_image.as_uri()]
    write_json(
        run / "run.json",
        {
            "date": "2026-06-22",
            "version": "test_v1",
            "backend": "qwen",
            "snapshot": {"tts_provider": "qwen", "tts_model": "qwen-model"},
            "stages": {
                stage: {"status": "complete"}
                for stage in ("collect", "report", "script", "tts", "merge")
            },
        },
    )
    write_json(
        run / "editorial" / "episode_script.json",
        {
            "episode_id": "2026-06-22--test_v1",
            "language": "ru",
            "title": "Episode Title",
            "hosts": ["host_maksim", "host_anna"],
            "guest": "expert_ai",
            "sources": [
                {
                    "source_id": "article_001",
                    "title": "Visible Source",
                    "url": "https://example.com/source",
                }
            ],
            "segments": [],
        },
    )
    fingerprint = ARCHIVE.news_memory.fingerprint(
        {"title": "Visible Source", "link": "https://example.com/source"}
    )
    write_json(
        run / "editorial" / "episode_content.json",
        {
            "episode_id": "2026-06-22--test_v1",
            "news_date": "2026-06-22",
            "title": "Episode Title",
            "summary_200_words": "Short episode summary.",
            "tags": ["ai"],
            "cover": {
                "placeholder": "vault/Assets/covers/placeholder.svg",
                "prompt": "cover prompt",
                "source_images": image_urls,
                "downloaded_source_images": [],
            },
            "items": [
                {
                    "source_id": "article_001",
                    "fingerprint": fingerprint,
                    "title_key": "visible source",
                    "topic_key": "visible source",
                    "title": "Visible Source",
                    "url": "https://example.com/source",
                    "source": "Example",
                    "category": "ai",
                    "proof_links": [
                        {
                            "title": "Visible Source",
                            "url": "https://example.com/source",
                            "source": "Example",
                        }
                    ],
                    "tags": ["ai"],
                    "entities": [],
                    "memory_status": "new",
                    "previous_episode_ids": [],
                    "short_summary": "Short episode summary.",
                    "cleaned_text": "Cleaned text.",
                    "tts_text": "Cleaned text.",
                    "image_candidates": image_urls,
                }
            ],
        },
    )
    write_json(
        run / "editorial" / "validation_report.json",
        {"valid": True, "approved": True},
    )
    write_json(
        run / "audio" / "speech" / "audio_manifest.json",
        {"model": "qwen-model", "items": [{"path": "001.wav"}]},
    )
    write_json(
        run / "research" / "ranked_news.json",
        [
            {
                "article_id": "article_001",
                "title": "Visible Source",
                "link": "https://example.com/source",
                "category": "ai",
                "source": "Example",
            }
        ],
    )
    (run / "research" / "report.md").parent.mkdir(parents=True, exist_ok=True)
    (run / "research" / "report.md").write_text("report", encoding="utf-8")
    (run / "audio").mkdir(parents=True, exist_ok=True)
    (run / "audio" / "episode.mp3").write_bytes(b"mp3")
    (run / "audio" / "speech" / "001.wav").write_bytes(b"wav")
    return run


class ArchiveEpisodeTests(unittest.TestCase):
    def test_archive_writes_vault_note_with_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = make_run(root)
            output = ARCHIVE.archive_run(run, root / "vault", root / "memory.sqlite")
            text = output.read_text(encoding="utf-8")

            self.assertIn("Visible Source", text)
            self.assertIn("https://example.com/source", text)
            self.assertTrue((run / "archive" / "episode_metadata.json").exists())
            self.assertTrue((run / "archive" / "episode_annotation.json").exists())
            self.assertTrue((run / "archive" / "telegram.md").exists())
            self.assertTrue((run / "archive" / "podcast_description.html").exists())
            self.assertTrue((run / "archive" / "cover.svg").exists())
            self.assertTrue((root / "vault" / "Assets" / "audio" / "2026-06-22--test_v1.mp3").exists())
            cover = root / "vault" / "Assets" / "covers" / "2026-06-22--test_v1.svg"
            self.assertTrue(cover.exists())
            self.assertIn("source_images", (run / "archive" / "cover.svg").read_text(encoding="utf-8"))
            annotation = json.loads((run / "archive" / "episode_annotation.json").read_text(encoding="utf-8"))
            self.assertEqual(annotation["cover_image"], str(cover))
            self.assertTrue(list((root / "vault" / "Assets" / "source_images" / "2026-06-22--test_v1").glob("*")))
            self.assertFalse(list((root / "vault").glob("**/*.wav")))

    def test_archive_generates_placeholder_based_cover_without_source_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = make_run(root, with_source_image=False)
            ARCHIVE.archive_run(run, root / "vault", root / "memory.sqlite")

            content = json.loads((run / "archive" / "episode_content.json").read_text(encoding="utf-8"))
            self.assertEqual(content["cover"]["cover_source"], "placeholder")
            self.assertTrue((run / "archive" / "cover.svg").exists())
            self.assertTrue((root / "vault" / "Assets" / "covers" / "2026-06-22--test_v1.svg").exists())

    def test_archive_is_repeatable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = make_run(root)

            first = ARCHIVE.archive_run(run, root / "vault", root / "memory.sqlite")
            second = ARCHIVE.archive_run(run, root / "vault", root / "memory.sqlite")

            self.assertEqual(first, second)
            self.assertTrue(second.exists())

    def test_missing_artifact_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            (run / "audio" / "episode.mp3").unlink()

            with self.assertRaises(ValueError):
                ARCHIVE.archive_run(run, Path(tmp) / "vault", Path(tmp) / "memory.sqlite")


if __name__ == "__main__":
    unittest.main()
