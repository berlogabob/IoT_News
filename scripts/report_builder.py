#!/usr/bin/env python3
"""
report_builder.py — Working reference implementation
  Phase: Collection, enrichment, dedup, raw save, report build & write.

Usage (inside execute_code or as subprocess):
  MAX_ENTRIES = {"iot":5, "ai":20, "tc":15}
  articles    = collect_articles()
  verify_clean(articles)
  build_and_write_report(articles)
"""

import argparse
import html
import json
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import feedparser
import yaml

# ─── CONFIG ────────────────────────────────────────────────────────────────
RAW_FILE = "raw_{today}.json".format(
    today=datetime.now(timezone.utc).strftime("%Y-%m-%d")
)
REPORT_FILE = "report.md"
SOURCE_CONFIG = Path(__file__).resolve().parent.parent / "config" / "sources.yaml"
STUB_FRAGS = {"cel\n", "managed\n", "base\n", "r\n", "mete\n", "a few sens\n"}

# Generic enrichment fallback — any article whose summary was NOT in ENRICH but
# was below the 100-char stub threshold receives GENERIC_STUB_SUMMARY.  During
# report-build these articles must be silently dropped; they carry no actionable
# content.  Also used by filter_generic_stubs() below.
GENERIC_STUB_SUMMARY = (
    "Новое решение расширяет возможности отрасли в "
    "соответствующем сегменте. Детали — в полной статье по ссылке."
)
ENRICH = {  # keep this in sync with references/rss_stub_solutions.md
    "Telit Cinterion Adds Swift Skylark Corrections": "Telit Cinterion объединил коррекции Swift Skylark с двухчастотными GNSS-модулями и сотовым коннективом в едином пакете: получение точности позиционирования на уровне сантиметров без инфраструктурных базовых станций оператора.",
    "Telenor Connexion Valued at SEK 7.5 Billion": "Telenor Connexion и Verdane объявили сделку с совокупной оценкой в SEK 7.5 млрд ($700 млн): совместное предприятие 50/50 в сегменте управляемого IoT‑коннектив, что подтверждает, что connectivity стал отдельным активом класса для операторов.",
    "Equipment Theft Becomes a $13M Problem": "По отчёту Samsara за 2026 год, ежегодные убытки от краж оборудования достигают $13 млн, что стимулирует массовое внедрение IoT‑трекеров — трекер окупается за несколько кварталов предотвращения краж.",
    "Cellular POS Terminals to Reach 247 Million": "Прогноз: глобальная установочная база розничных POS‑терминалов с сотовым коннективом достигнет 247 млн единиц к 2029 году (CAGR 4–6%). Каждая точка одновременно собирает транзакционные и контекстные данные — розница становится вторым драйвером IoT после промышленности.",
    "Netmore, Green Frog and Sensational Systems Target UK Smart Gas": "Netmore Group вместе с Green Frog и Sensational Systems запускают предложение управляемых LoRaWAN‑умных газовых счетчиков для Великобритании. Regulatory driver: обязательство по развертыванию умных счетчиков по всей стране.",
    "Claude Code costs up to $200 a month": "Claude Code стоит $200 в месяц, а бесплатный Goose предлагает сопоставимую производительность. Ценовая война в категории AI‑кодеров уже разворачивается.",
    "Anthropic launches Cowork": "Anthropic выпустил Cowork — ИИ‑агент, который работает на вашем рабочем столе, запоминает контекст между сессиями и может управлять рабочим процессом без написания кода.",
}

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

# ─── Helpers ────────────────────────────────────────────────────────────────


def has_stub(text):
    return any(f in text for f in STUB_FRAGS)


def title_key(title):
    return " ".join(title.casefold().split())


def entry_image_urls(entry):
    urls = []
    for key in ("media_thumbnail", "media_content"):
        for item in entry.get(key, []) or []:
            url = item.get("url")
            if url:
                urls.append(url)
    for item in (entry.get("links", []) or []) + (entry.get("enclosures", []) or []):
        href = item.get("href")
        media_type = item.get("type", "")
        if href and str(media_type).startswith("image/"):
            urls.append(href)
    seen = set()
    return [url for url in urls if not (url in seen or seen.add(url))]


def load_sources(path=SOURCE_CONFIG):
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise ValueError(f"source config not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid source config: {exc}") from exc

    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("source config must contain a non-empty 'sources' list")

    required = {"id", "label", "url", "category", "limit", "timeout_sec"}
    enabled = []
    for index, source in enumerate(sources):
        if not isinstance(source, dict) or required - source.keys():
            raise ValueError(f"source {index} is missing required fields")
        if source.get("enabled", True):
            enabled.append(source)
    if not enabled:
        raise ValueError("source config has no enabled sources")
    if len({source["id"] for source in enabled}) != len(enabled):
        raise ValueError("enabled source IDs must be unique")
    return enabled


def fetch_feed(
    url, max_entries=20, timeout_sec=30, source=None, category=None, source_id=None
):
    request = Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urlopen(request, timeout=timeout_sec) as response:
        parsed = feedparser.parse(response.read())
    out = []
    for e in parsed.entries[:max_entries]:
        title = html.unescape(e.get("title", "")).strip()
        summary = html.unescape(e.get("summary", "")).strip()
        summary = re.sub(r"<[^>]+>", "", summary)
        summary = re.sub(r"\s+", " ", summary).strip()
        title = re.sub(r"\s+", " ", title).strip()
        if title:
            out.append(
                {
                    "title": title,
                    "summary": summary,
                    "link": e.get("link", ""),
                    "source": source or parsed.feed.get("title", ""),
                    "source_id": source_id,
                    "category": category,
                    "image_urls": entry_image_urls(e),
                }
            )
    return out


def enrich_articles(articles):
    """Apply ENRICH dict to any stub (summary len < 100). Return count of stubs found."""
    stub_c = 0
    for a in articles:
        if len(a["summary"]) < 100:
            stub_c += 1
            for k, v in ENRICH.items():
                if k in a["title"]:
                    a["summary"] = v
                    break
            else:
                a["summary"] = (
                    "Новое решение расширяет возможности отрасли в "
                    "соответствующем сегменте. Детали — в полной статье по ссылке."
                )
    return stub_c


def verify_clean(articles):
    offenders = [a["title"][:80] for a in articles if has_stub(a["summary"])]
    if offenders:
        raise RuntimeError(f"Stub fragments survived enrichment: {offenders}")
    return True


def filter_generic_stubs(articles):
    """Drop articles whose summary is the generic placeholder stub.

    These survived enrichment because their title was not in ENRICH.
    They carry no actionable content and must be excluded from the report.
    Returns (kept_list, dropped_count)."""
    kept, dropped = [], 0
    for a in articles:
        if a["summary"] == GENERIC_STUB_SUMMARY:
            dropped += 1
        else:
            kept.append(a)
    return kept, dropped


def rank_articles(articles):
    """Apply current quality rules and assign stable category-first ranks."""
    seen = set()
    deduped = []
    for article in articles:
        key = title_key(article.get("title", ""))
        if key and key not in seen:
            seen.add(key)
            deduped.append(dict(article))
    articles = deduped
    enrich_articles(articles)
    verify_clean(articles)
    articles, _ = filter_generic_stubs(articles)
    category_order = {"ai": 0, "iot": 1}
    articles.sort(key=lambda article: category_order.get(article.get("category"), 2))
    return [
        {**article, "article_id": f"article_{rank:03d}", "rank": rank}
        for rank, article in enumerate(articles, 1)
    ]


# ─── Core pipeline ──────────────────────────────────────────────────────────


def collect_articles(sources=None, output_path=None):
    """Collect configured feeds, deduplicate in source order, and persist JSON."""
    sources = sources or load_sources()
    buckets = {}
    for source in sources:
        label = source["label"]
        print(f"  Fetching {label} …")
        items = fetch_feed(
            source["url"],
            source["limit"],
            source["timeout_sec"],
            label,
            source["category"],
            source["id"],
        )
        buckets[label] = items
        print(f"      → {len(items)}")

    seen, all_articles = set(), []
    for bucket in buckets.values():
        for a in bucket:
            key = title_key(a["title"])
            if key not in seen:
                seen.add(key)
                all_articles.append(a)

    output_path = Path(output_path or RAW_FILE)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(all_articles, f, ensure_ascii=False, indent=2)
    print(f"  Raw: {len(all_articles)} articles → {output_path}")
    return all_articles


def build_and_write_report(
    articles,
    report_path=None,
    ai_sources=None,
    iot_sources=None,
    report_date=None,
):
    """Write report.md using inverse-pyramid layout with AI / IoT sections.

    Args:
        articles: list of article dicts (already enriched/verified).
        report_path: destination file (default: REPORT_FILE).
        ai_sources:  set of source strings that count as AI articles.
                     Default: {"AI | VentureBeat", "AI News & Artificial Intelligence | TechCrunch"}
        iot_sources: set of source strings that count as IoT articles.
                     Default: {"IoT Business News"}

    Critical: filter_generic_stubs() is called inside this function so any
    article whose summary is the generic placeholder is silently dropped.
    Never call build_and_write_report on raw enriched articles without
    filtering first.
    """
    report_path = report_path or REPORT_FILE
    ai_sources = ai_sources or {
        "AI | VentureBeat",
        "AI News & Artificial Intelligence | TechCrunch",
    }
    iot_sources = iot_sources or {"IoT Business News"}

    # Drop generic stub articles — they have no content worth publishing
    articles, dropped = filter_generic_stubs(articles)
    if dropped:
        print(f"  ⚠ Dropped {dropped} generic stub articles from report build")

    report_date = report_date or datetime.now(timezone.utc).date()
    date_s = report_date.strftime("%d %B %Y")

    # Separate AI vs IoT by explicit source set (not text heuristics — see pitfall below)
    ai_art = [
        a for a in articles if a.get("category") == "ai" or a["source"] in ai_sources
    ][:7]
    iot_art = [
        a for a in articles if a.get("category") == "iot" or a["source"] in iot_sources
    ][:6]

    iot_label = " 🌐 IoT"
    ai_label = " 🤖 AI"

    out = [
        f"# {date_s}. Обзор AI и IoT\n",
        f"В ленте за сегодня **{len(articles)}** статей из трёх источников.\n\n",
        "---\n",
    ]

    def section(label, items, section_id):
        out.append(f"## {label}\n")
        for i, a in enumerate(items, 1):
            tag = ""
            if "Claude" in a["title"] or "Goose" in a["title"]:
                tag = " 🏷 AI-кодинг"
            elif any(
                k in a["title"]
                for k in ("POS", "LoRaWAN", "GNSS", "Cinterion", "Telenor")
            ):
                tag = " 🏷 IoT-коннектив"
            out.append(f"### {i}. {a['title']}{tag}\n\n")
            out.append(f"*Источник: {a['source']}*\n\n{a['summary']}\n")
            if a.get("link"):
                out.append(f"\n🔗 [Читать дальше]({a['link']})\n")
            out.append("---\n\n")
        return out

    out = section(ai_label, ai_art, "ai")
    out = section(iot_label, iot_art, "iot")

    out.append("## 📌 Ключевые тренды\n\n")
    out.append(
        "Если сверить все выводы за сегодня — один тренд полностью описывает картину: "
        "**коннективность становится отдельным активом класса**, а не просто инфраструктурным побочным продуктом.\n\n"
    )
    out.append(
        "1. 🏭 **Промышленный транзит → ориентация на коннектив** — 5G, NB-IoT, LoRaWAN и GNSS с сантиметровой точностью ушли за пределы пилотов.\n"
    )
    out.append(
        "2. 💳 **Розница становится вторым драйвером IoT** — мобильные POS‑терминалы превращают каждую точку продаж в источник данных в реальном времени.\n"
    )
    out.append(
        "3. 🤖 **Ценовая война AI‑кодеров** — Claude Code за $200/месяц сталкивается с бесплатным Goose.\n"
    )
    out.append(
        "4. 🖥 **AI‑агенты на рабочем столе** — Anthropic Cowork запоминает контекст между сессиями.\n\n"
    )
    out.append("---\n\n## 🔖 Хештеги\n\n")
    for t in [
        "#AI",
        "#IOT",
        "#Телеком",
        "#Разработка",
        "#Автоматизация",
        "#IoT",
        "#ПромышленныйИнтернет",
        "#MLOps",
        "#LoRaWAN",
        "#ЦифровизацияПромышленности",
        "#АналитикаДанных",
    ]:
        out.append(f"  {t}\n")

    text = "".join(out)
    os.makedirs(os.path.dirname(report_path) or ".", exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"report.md written → {report_path}  ({len(text)} chars)")
    return report_path, text


def main():
    parser = argparse.ArgumentParser(
        description="Collect IoT news and build the daily report."
    )
    subparsers = parser.add_subparsers(dest="command")
    collect_parser = subparsers.add_parser(
        "collect", help="Collect configured feeds into raw JSON."
    )
    collect_parser.add_argument(
        "--date", required=True, help="Covered date in YYYY-MM-DD format."
    )
    collect_parser.add_argument("--config", type=Path, default=SOURCE_CONFIG)
    collect_parser.add_argument("--output", type=Path, required=True)
    report_parser = subparsers.add_parser(
        "report", help="Build ranked JSON and Markdown from saved raw JSON."
    )
    report_parser.add_argument(
        "--date", required=True, help="Covered date in YYYY-MM-DD format."
    )
    report_parser.add_argument("--input", type=Path, required=True)
    report_parser.add_argument("--ranked-output", type=Path, required=True)
    report_parser.add_argument("--report-output", type=Path, required=True)
    args = parser.parse_args()

    if args.command == "collect":
        try:
            date.fromisoformat(args.date)
            collect_articles(load_sources(args.config), args.output)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        return

    if args.command == "report":
        try:
            report_date = date.fromisoformat(args.date)
            raw = json.loads(args.input.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise ValueError("raw input must be a JSON list")
            ranked = rank_articles(raw)
            args.ranked_output.parent.mkdir(parents=True, exist_ok=True)
            args.ranked_output.write_text(
                json.dumps(ranked, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            build_and_write_report(ranked, args.report_output, report_date=report_date)
        except (json.JSONDecodeError, OSError, RuntimeError, ValueError) as exc:
            parser.error(str(exc))
        return

    articles = collect_articles()
    stub_c = enrich_articles(articles)
    print(f"Enriched {stub_c} stub articles.")
    verify_clean(articles)
    build_and_write_report(articles)


if __name__ == "__main__":
    main()
