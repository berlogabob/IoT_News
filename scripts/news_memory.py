#!/usr/bin/env python3
"""Tiny SQLite memory for already-covered news."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "news_memory.sqlite"
WORD_RE = re.compile(r"[0-9A-Za-zА-Яа-яЁё]+")
TOPIC_DROP_RE = re.compile(
    r"\b(?:20\d{2}|\d+(?:\.\d+)?|million|billion|thousand|usd|dollars?|"
    r"months?|years?|first|new|raises?|secures?|launches?|rolls?|costs?)\b",
    re.IGNORECASE,
)


def connect(path: Path = DEFAULT_DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    init_db(conn)
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        create table if not exists covered_articles (
            fingerprint text primary key,
            canonical_url text,
            title_key text not null,
            topic_key text not null,
            title text not null,
            cleaned_text text not null,
            episode_id text not null,
            news_date text not null,
            vault_note text not null
        )
        """
    )
    conn.execute(
        "create index if not exists covered_articles_title on covered_articles(title_key)"
    )
    conn.execute(
        "create index if not exists covered_articles_topic on covered_articles(topic_key)"
    )
    conn.commit()


def title_key(title: str) -> str:
    return " ".join(WORD_RE.findall(str(title).casefold()))


def canonical_url(url: str) -> str:
    if not url:
        return ""
    parts = urlsplit(str(url).strip())
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
    ]
    path = parts.path.rstrip("/") or parts.path
    return urlunsplit(
        (
            parts.scheme.lower(),
            parts.netloc.lower(),
            path,
            urlencode(query),
            "",
        )
    )


def fingerprint(article: dict) -> str:
    base = canonical_url(article.get("link") or article.get("url") or "")
    if not base:
        base = title_key(article.get("title", ""))
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


def topic_key(title: str) -> str:
    text = title_key(title)
    text = TOPIC_DROP_RE.sub(" ", text)
    return " ".join(text.split())


def classify(conn: sqlite3.Connection, article: dict) -> dict:
    fp = fingerprint(article)
    tk = title_key(article.get("title", ""))
    topic = topic_key(article.get("title", ""))
    exact = conn.execute(
        "select episode_id from covered_articles where fingerprint = ? or title_key = ?",
        (fp, tk),
    ).fetchone()
    if exact:
        return {
            "fingerprint": fp,
            "title_key": tk,
            "topic_key": topic,
            "memory_status": "repeat",
            "previous_episode_ids": [exact["episode_id"]],
        }
    rows = conn.execute(
        "select distinct episode_id from covered_articles where topic_key = ?",
        (topic,),
    ).fetchall()
    if rows:
        return {
            "fingerprint": fp,
            "title_key": tk,
            "topic_key": topic,
            "memory_status": "follow_up",
            "previous_episode_ids": [row["episode_id"] for row in rows],
        }
    return {
        "fingerprint": fp,
        "title_key": tk,
        "topic_key": topic,
        "memory_status": "new",
        "previous_episode_ids": [],
    }


def mark_covered(
    conn: sqlite3.Connection,
    items: list[dict],
    episode_id: str,
    news_date: str,
    vault_note: str,
) -> None:
    for item in items:
        conn.execute(
            """
            insert or replace into covered_articles (
                fingerprint, canonical_url, title_key, topic_key, title,
                cleaned_text, episode_id, news_date, vault_note
            ) values (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["fingerprint"],
                canonical_url(item.get("url", "")),
                item.get("title_key") or title_key(item.get("title", "")),
                item.get("topic_key") or topic_key(item.get("title", "")),
                item.get("title", ""),
                item.get("cleaned_text", ""),
                episode_id,
                news_date,
                vault_note,
            ),
        )
    conn.commit()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    init = subparsers.add_parser("init")
    init.add_argument("--db", type=Path, default=DEFAULT_DB)
    mark = subparsers.add_parser("mark-covered")
    mark.add_argument("--db", type=Path, default=DEFAULT_DB)
    mark.add_argument("--content", type=Path, required=True)
    mark.add_argument("--episode-id", required=True)
    mark.add_argument("--news-date", required=True)
    mark.add_argument("--vault-note", required=True)
    rebuild = subparsers.add_parser("rebuild")
    rebuild.add_argument("--db", type=Path, default=DEFAULT_DB)
    rebuild.add_argument("--runs", type=Path, default=ROOT / "data" / "runs")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    conn = connect(args.db)
    if args.command == "init":
        print(args.db)
        return 0
    if args.command == "mark-covered":
        content = json.loads(args.content.read_text(encoding="utf-8"))
        mark_covered(
            conn,
            content.get("items", []),
            args.episode_id,
            args.news_date,
            args.vault_note,
        )
        return 0
    if args.command == "rebuild":
        count = 0
        for content_path in sorted(args.runs.glob("*/*/editorial/episode_content.json")):
            content = json.loads(content_path.read_text(encoding="utf-8"))
            run_dir = content_path.parents[1]
            episode_id = content.get("episode_id") or run_dir.name
            news_date = content.get("news_date") or run_dir.parent.name
            mark_covered(
                conn,
                content.get("items", []),
                episode_id,
                news_date,
                str(run_dir / "archive" / "episode.md"),
            )
            count += len(content.get("items", []))
        print(f"rebuilt {count} articles")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
