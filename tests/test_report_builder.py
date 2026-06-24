import importlib.util
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "report_builder", ROOT / "scripts" / "report_builder.py"
)
REPORT_BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORT_BUILDER)
FIXTURE = Path(__file__).parent / "fixtures" / "raw_articles.json"


class ReportBuilderTests(unittest.TestCase):
    def test_empty_collection_writes_empty_list(self):
        sources = [
            {
                "id": "empty",
                "label": "Empty",
                "url": "https://example.com/feed",
                "category": "iot",
                "limit": 5,
                "timeout_sec": 1,
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "raw.json"
            with patch.object(REPORT_BUILDER, "fetch_feed", return_value=[]):
                self.assertEqual(REPORT_BUILDER.collect_articles(sources, output), [])
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), [])

    def test_collection_deduplicates_normalized_titles(self):
        sources = [
            {
                "id": "one",
                "label": "One",
                "url": "https://example.com/one",
                "category": "ai",
                "limit": 5,
                "timeout_sec": 1,
            },
            {
                "id": "two",
                "label": "Two",
                "url": "https://example.com/two",
                "category": "ai",
                "limit": 5,
                "timeout_sec": 1,
            },
        ]
        first = [{"title": "Same title", "summary": "x", "link": "", "source": "One"}]
        second = [
            {"title": " SAME   TITLE ", "summary": "y", "link": "", "source": "Two"}
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "raw.json"
            with patch.object(
                REPORT_BUILDER, "fetch_feed", side_effect=[first, second]
            ):
                articles = REPORT_BUILDER.collect_articles(sources, output)
        self.assertEqual([article["source"] for article in articles], ["One"])

    def test_entry_image_urls_extracts_rss_media(self):
        entry = {
            "media_thumbnail": [{"url": "https://example.com/thumb.jpg"}],
            "media_content": [{"url": "https://example.com/content.png"}],
            "links": [
                {
                    "href": "https://example.com/enclosure.webp",
                    "type": "image/webp",
                }
            ],
        }

        self.assertEqual(
            REPORT_BUILDER.entry_image_urls(entry),
            [
                "https://example.com/thumb.jpg",
                "https://example.com/content.png",
                "https://example.com/enclosure.webp",
            ],
        )

    def test_ranking_and_report_are_deterministic(self):
        raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
        first = REPORT_BUILDER.rank_articles(raw)
        second = REPORT_BUILDER.rank_articles(raw)
        self.assertEqual(first, second)
        self.assertEqual([article["rank"] for article in first], [1, 2])
        self.assertEqual(
            [article["article_id"] for article in first],
            ["article_001", "article_002"],
        )
        self.assertEqual(
            [article["source_id"] for article in first],
            ["venturebeat_ai", "iot_business_news"],
        )

        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.md"
            REPORT_BUILDER.build_and_write_report(
                first, report, report_date=date(2026, 6, 22)
            )
            text = report.read_text(encoding="utf-8")
        self.assertIn("# 22 June 2026", text)
        self.assertIn("*Источник: IoT Business News*", text)
        self.assertNotIn("https://example.com/duplicate", text)
        self.assertNotIn("Unknown short item", text)


if __name__ == "__main__":
    unittest.main()
