import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MEMORY = load_module("news_memory", ROOT / "scripts" / "news_memory.py")


def article(title, url):
    return {"title": title, "link": url}


def item(article):
    return {
        "fingerprint": MEMORY.fingerprint(article),
        "title_key": MEMORY.title_key(article["title"]),
        "topic_key": MEMORY.topic_key(article["title"]),
        "title": article["title"],
        "url": article["link"],
        "cleaned_text": "clean",
    }


class NewsMemoryTests(unittest.TestCase):
    def test_repeated_url_or_title_is_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "memory.sqlite"
            conn = MEMORY.connect(db)
            first = article("Same Title", "https://example.com/a?utm_source=x")
            MEMORY.mark_covered(conn, [item(first)], "episode-1", "2026-06-22", "note")

            self.assertEqual(
                MEMORY.classify(conn, article("Different", "https://example.com/a"))[
                    "memory_status"
                ],
                "repeat",
            )
            self.assertEqual(
                MEMORY.classify(conn, article(" same   title ", "https://example.com/b"))[
                    "memory_status"
                ],
                "repeat",
            )

    def test_same_topic_new_url_is_follow_up(self):
        with tempfile.TemporaryDirectory() as directory:
            conn = MEMORY.connect(Path(directory) / "memory.sqlite")
            first = article("Railway raises $100 million", "https://example.com/a")
            MEMORY.mark_covered(conn, [item(first)], "episode-1", "2026-06-22", "note")

            result = MEMORY.classify(
                conn, article("Railway raises $200 million", "https://example.com/b")
            )

            self.assertEqual(result["memory_status"], "follow_up")
            self.assertEqual(result["previous_episode_ids"], ["episode-1"])

    def test_new_article_is_new(self):
        with tempfile.TemporaryDirectory() as directory:
            conn = MEMORY.connect(Path(directory) / "memory.sqlite")
            self.assertEqual(
                MEMORY.classify(conn, article("Fresh topic", "https://example.com/fresh"))[
                    "memory_status"
                ],
                "new",
            )


if __name__ == "__main__":
    unittest.main()
