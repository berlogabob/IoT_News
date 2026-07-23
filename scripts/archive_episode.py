#!/usr/bin/env python3
"""Archive one completed IoT News run into a local Markdown vault."""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import PurePosixPath
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import news_memory

DEFAULT_DB = ROOT / "data" / "news_memory.sqlite"


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"missing artifact: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON artifact {path}: {exc}") from exc


def require_file(path: Path) -> Path:
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError(f"missing artifact: {path}")
    return path


def mp3_duration(path: Path) -> float | None:
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return round(float(result.stdout.strip()), 2)
    except (OSError, subprocess.CalledProcessError, ValueError):
        return None


def completed_run(state: dict) -> bool:
    return all(
        state.get("stages", {}).get(stage, {}).get("status") == "complete"
        for stage in ("collect", "report", "script", "tts", "merge")
    )


def load_archive_data(run_dir: Path) -> dict:
    state = read_json(run_dir / "run.json")
    if not completed_run(state):
        raise ValueError("run is not complete")
    script = read_json(run_dir / "editorial" / "episode_script.json")
    content_path = run_dir / "editorial" / "episode_content.json"
    content = read_json(content_path) if content_path.exists() else None
    validation = read_json(run_dir / "editorial" / "validation_report.json")
    manifest = read_json(run_dir / "audio" / "speech" / "audio_manifest.json")
    ranked = read_json(run_dir / "research" / "ranked_news.json")
    episode = next(
        (path for path in sorted((run_dir / "audio").glob("*.mp3")) if path.name != "episode.mp3"),
        run_dir / "audio" / "episode.mp3",
    )
    episode = require_file(episode)
    report = require_file(run_dir / "research" / "report.md")
    if not validation.get("valid") or not validation.get("approved"):
        raise ValueError("episode script is not approved")
    return {
        "state": state,
        "script": script,
        "content": content,
        "validation": validation,
        "manifest": manifest,
        "ranked": ranked,
        "episode": episode,
        "report": report,
    }


def source_list(script: dict, ranked: list[dict]) -> list[dict]:
    by_id = {article.get("article_id"): article for article in ranked}
    sources = []
    for source in script.get("sources", []):
        article = by_id.get(source.get("source_id"), {})
        sources.append(
            {
                "source_id": source.get("source_id"),
                "title": source.get("title") or article.get("title"),
                "url": source.get("url") or article.get("link"),
                "category": article.get("category"),
                "source": article.get("source"),
            }
        )
    return sources


def legacy_content(state: dict, script: dict, ranked: list[dict]) -> dict:
    by_id = {article.get("article_id"): article for article in ranked}
    items = []
    for source in script.get("sources", []):
        article = by_id.get(source.get("source_id"), {})
        memory = {
            "fingerprint": news_memory.fingerprint(article),
            "title_key": news_memory.title_key(article.get("title", "")),
            "topic_key": news_memory.topic_key(article.get("title", "")),
            "memory_status": "new",
            "previous_episode_ids": [],
        }
        title = source.get("title") or article.get("title", "")
        url = source.get("url") or article.get("link", "")
        cleaned = article.get("summary") or title
        items.append(
            {
                "source_id": source.get("source_id"),
                "fingerprint": memory["fingerprint"],
                "title_key": memory["title_key"],
                "topic_key": memory["topic_key"],
                "title": title,
                "url": url,
                "source": article.get("source", ""),
                "category": article.get("category", ""),
                "proof_links": [{"title": title, "url": url, "source": article.get("source", "")}],
                "tags": [tag for tag in [article.get("category", "")] if tag],
                "entities": [],
                "memory_status": "new",
                "previous_episode_ids": [],
                "short_summary": cleaned,
                "cleaned_text": cleaned,
                "tts_text": cleaned,
                "image_candidates": list(article.get("image_urls", []) or []),
            }
        )
    episode_id = script.get("episode_id") or f"{state['date']}--{state['version']}"
    return {
        "episode_id": episode_id,
        "news_date": state["date"],
        "title": script.get("title", "IoT News"),
        "summary_200_words": " ".join(item["short_summary"] for item in items)[:1200],
        "tags": sorted({tag for item in items for tag in item["tags"]}),
        "cover": {
            "placeholder": "vault/Assets/covers/placeholder.svg",
            "prompt": "IoT News podcast cover",
            "source_images": [],
        },
        "items": items,
    }


def build_metadata(run_dir: Path, data: dict) -> dict:
    state = data["state"]
    script = data["script"]
    manifest = data["manifest"]
    episode = data["episode"]
    content = data["content"] or legacy_content(state, script, data["ranked"])
    sources = source_list(script, data["ranked"])
    duration = mp3_duration(episode)
    return {
        "episode_id": script.get("episode_id") or f"{state['date']}--{state['version']}",
        "news_date": state["date"],
        "version": state["version"],
        "title": script.get("title"),
        "language": script.get("language"),
        "hosts": script.get("hosts", []),
        "guest": script.get("guest"),
        "tts_provider": state.get("snapshot", {}).get("tts_provider") or state.get("backend"),
        "tts_model": state.get("snapshot", {}).get("tts_model") or manifest.get("model"),
        "llm_model": state.get("snapshot", {}).get("llm_model"),
        "audio_file": str(episode),
        "duration_sec": duration,
        "segment_count": len(manifest.get("items", [])),
        "source_count": len(sources),
        "sources": sources,
        "summary_200_words": content.get("summary_200_words", ""),
        "tags": content.get("tags", []),
        "archived_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
    }


def ensure_placeholder_cover(vault_dir: Path) -> Path:
    path = vault_dir / "Assets" / "covers" / "placeholder.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="1400">'
            '<rect width="100%" height="100%" fill="#10231f"/>'
            '<text x="50%" y="50%" fill="#d8f3dc" font-size="96" '
            'text-anchor="middle">IoT News</text></svg>',
            encoding="utf-8",
        )
    return path


def wrap_text(value: str, width: int, max_lines: int) -> list[str]:
    words = value.replace("\n", " ").split()
    lines: list[str] = []
    line: list[str] = []
    for word in words:
        candidate = " ".join([*line, word])
        if len(candidate) <= width:
            line.append(word)
            continue
        if line:
            lines.append(" ".join(line))
        line = [word]
        if len(lines) == max_lines:
            break
    if line and len(lines) < max_lines:
        lines.append(" ".join(line))
    if len(lines) == max_lines and words:
        lines[-1] = lines[-1].rstrip(".,;:") + "..."
    return lines or [""]


def cover_href(cover_path: Path, image_path: str) -> str:
    return html.escape(
        os.path.relpath(Path(image_path), cover_path.parent),
        quote=True,
    )


def render_episode_cover_svg(
    metadata: dict,
    content: dict,
    cover_path: Path,
    source_images: list[str],
) -> str:
    title_lines = wrap_text(metadata["title"] or "IoT News", 23, 3)
    summary_lines = wrap_text(metadata.get("summary_200_words", ""), 58, 4)
    tags = " / ".join((metadata.get("tags") or ["IoT", "AI"])[:4])
    prompt = content.get("cover", {}).get("prompt", "")
    prompt_lines = wrap_text(prompt, 52, 2)
    image_panels = []
    if source_images:
        panel_width = 350
        for index, image_path in enumerate(source_images[:3]):
            x = 130 + index * 390
            href = cover_href(cover_path, image_path)
            image_panels.append(
                f"""
  <clipPath id="sourceClip{index}"><rect x="{x}" y="790" width="{panel_width}" height="300" rx="36"/></clipPath>
  <rect x="{x}" y="790" width="{panel_width}" height="300" rx="36" fill="#132d2a"/>
  <image href="{href}" x="{x}" y="790" width="{panel_width}" height="300" preserveAspectRatio="xMidYMid slice" clip-path="url(#sourceClip{index})" opacity="0.82"/>
  <rect x="{x}" y="790" width="{panel_width}" height="300" rx="36" fill="url(#panelShade)"/>
"""
            )
    else:
        for index, label in enumerate(("IoT", "AI", "NEWS")):
            x = 130 + index * 390
            image_panels.append(
                f"""
  <rect x="{x}" y="790" width="350" height="300" rx="36" fill="#14342f" stroke="#7ef7c4" stroke-opacity="0.28" stroke-width="2"/>
  <path d="M{x + 64} 936 H{x + 286} M{x + 175} 830 V1050 M{x + 84} 1016 L{x + 266} 856" stroke="#7ef7c4" stroke-opacity="0.22" stroke-width="10" stroke-linecap="round"/>
  <text x="{x + 175}" y="957" text-anchor="middle" class="panelText">{label}</text>
"""
            )
    title_svg = "\n".join(
        f'  <text x="92" y="{250 + i * 112}" class="title">{html.escape(line)}</text>'
        for i, line in enumerate(title_lines)
    )
    summary_svg = "\n".join(
        f'  <text x="96" y="{610 + i * 42}" class="summary">{html.escape(line)}</text>'
        for i, line in enumerate(summary_lines)
    )
    prompt_svg = "\n".join(
        f'  <text x="96" y="{1208 + i * 32}" class="prompt">{html.escape(line)}</text>'
        for i, line in enumerate(prompt_lines)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="1400" viewBox="0 0 1400 1400">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#071714"/>
      <stop offset="0.48" stop-color="#12352f"/>
      <stop offset="1" stop-color="#06110f"/>
    </linearGradient>
    <linearGradient id="panelShade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#00110e" stop-opacity="0"/>
      <stop offset="1" stop-color="#00110e" stop-opacity="0.52"/>
    </linearGradient>
    <style>
      .eyebrow {{ fill: #7ef7c4; font: 700 34px Georgia, serif; letter-spacing: 8px; }}
      .title {{ fill: #f4fff8; font: 800 94px Georgia, serif; letter-spacing: -3px; }}
      .summary {{ fill: #d8f3dc; font: 30px Georgia, serif; opacity: 0.9; }}
      .prompt {{ fill: #b7d9c7; font: 23px Georgia, serif; opacity: 0.75; }}
      .meta {{ fill: #10231f; font: 700 28px Georgia, serif; letter-spacing: 3px; }}
      .panelText {{ fill: #d8f3dc; font: 800 58px Georgia, serif; letter-spacing: 4px; }}
    </style>
  </defs>
  <rect width="1400" height="1400" fill="url(#bg)"/>
  <circle cx="1160" cy="210" r="310" fill="#7ef7c4" opacity="0.08"/>
  <circle cx="90" cy="1160" r="360" fill="#d8f3dc" opacity="0.06"/>
  <path d="M80 134 C350 84 560 164 820 112 C1030 70 1160 92 1324 52" stroke="#7ef7c4" stroke-opacity="0.22" stroke-width="4" fill="none"/>
  <text x="92" y="128" class="eyebrow">IOT NEWS</text>
{title_svg}
  <rect x="92" y="520" width="1216" height="4" rx="2" fill="#7ef7c4" opacity="0.45"/>
{summary_svg}
{''.join(image_panels)}
  <rect x="92" y="1134" width="1216" height="76" rx="38" fill="#d8f3dc"/>
  <text x="124" y="1183" class="meta">{html.escape(metadata["news_date"])} · {html.escape(tags)}</text>
{prompt_svg}
</svg>
"""


def write_episode_cover(
    metadata: dict,
    content: dict,
    vault_dir: Path,
    archive_dir: Path,
    source_images: list[str],
) -> Path:
    episode_id = metadata["episode_id"]
    vault_cover = vault_dir / "Assets" / "covers" / f"{episode_id}.svg"
    archive_cover = archive_dir / "cover.svg"
    vault_cover.parent.mkdir(parents=True, exist_ok=True)
    for target in (vault_cover, archive_cover):
        target.write_text(
            render_episode_cover_svg(metadata, content, target, source_images),
            encoding="utf-8",
        )
    content.setdefault("cover", {})
    content["cover"]["generated_cover"] = str(vault_cover)
    content["cover"]["archive_cover"] = str(archive_cover)
    content["cover"]["cover_source"] = "source_images" if source_images else "placeholder"
    return vault_cover


def copy_audio(episode: Path, vault_dir: Path, episode_id: str) -> Path:
    target = vault_dir / "Assets" / "audio" / f"{episode_id}.mp3"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(episode, target)
    return target


def image_suffix(url: str, content_type: str = "") -> str:
    suffix = PurePosixPath(url.split("?", 1)[0]).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        return suffix
    if "png" in content_type:
        return ".png"
    if "webp" in content_type:
        return ".webp"
    if "gif" in content_type:
        return ".gif"
    return ".jpg"


def download_source_images(content: dict, vault_dir: Path, episode_id: str) -> list[str]:
    urls = []
    for item in content.get("items", []):
        for url in item.get("image_candidates", []):
            if url not in urls:
                urls.append(url)
    output_dir = vault_dir / "Assets" / "source_images" / episode_id
    output_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for index, url in enumerate(urls[:3], 1):
        try:
            request = Request(url, headers={"User-Agent": "IoT-News-Archive/1.0"})
            with urlopen(request, timeout=20) as response:
                data = response.read()
                content_type = response.headers.get("Content-Type", "")
            if not data:
                continue
            target = output_dir / f"source_{index:02d}{image_suffix(url, content_type)}"
            target.write_bytes(data)
            saved.append(str(target))
        except OSError:
            continue
    return saved


def episode_markdown(metadata: dict, content: dict, audio_path: Path, cover_path: Path) -> str:
    sources = "\n".join(
        f"- [{source['source_id']}] [{source['title']}]({source['url']})"
        for source in metadata["sources"]
    )
    news_links = "\n".join(
        f"- [[{item['fingerprint']}|{item['title']}]] ({item['memory_status']})"
        for item in content.get("items", [])
    )
    duration = metadata["duration_sec"]
    duration_line = f"{duration} sec" if duration is not None else "unknown"
    return f"""# {metadata["title"]}

- Episode ID: `{metadata["episode_id"]}`
- Date: `{metadata["news_date"]}`
- Version: `{metadata["version"]}`
- Hosts: {", ".join(metadata["hosts"])}
- Guest: {metadata["guest"]}
- TTS: {metadata["tts_provider"]} / `{metadata["tts_model"]}`
- LLM: `{metadata["llm_model"]}`
- Duration: {duration_line}
- Segments: {metadata["segment_count"]}
- Audio: `{audio_path}`
- Cover: `{cover_path}`
- Tags: {", ".join(metadata["tags"])}

## Summary

{metadata["summary_200_words"]}

## News

{news_links}

## Sources

{sources}

## Run

Artifacts: `{metadata["run_dir"]}`
"""


def news_markdown(item: dict, episode_id: str) -> str:
    previous = ", ".join(f"[[{episode}]]" for episode in item["previous_episode_ids"]) or "none"
    sources = "\n".join(
        f"- [{link['title']}]({link['url']}) — {link['source']}"
        for link in item.get("proof_links", [])
    )
    return f"""# {item["title"]}

- Status: `{item["memory_status"]}`
- Episode: [[{episode_id}]]
- Previous: {previous}
- Tags: {", ".join(item["tags"])}

## Summary

{item["short_summary"]}

## Cleaned Text

{item["cleaned_text"]}

## Proof Links

{sources}
"""


def build_annotation(metadata: dict, content: dict, audio_path: Path, cover_path: Path) -> dict:
    links = [
        link
        for item in content.get("items", [])
        for link in item.get("proof_links", [])
    ]
    return {
        "episode_id": metadata["episode_id"],
        "title": metadata["title"],
        "subtitle": "Короткий выпуск о главных новостях IoT и AI",
        "summary_200_words": metadata["summary_200_words"],
        "short_description": metadata["summary_200_words"][:280],
        "audio_file": str(audio_path),
        "cover_image": str(cover_path),
        "duration_sec": metadata["duration_sec"],
        "pub_date": metadata["news_date"],
        "language": metadata["language"],
        "explicit": False,
        "hosts": metadata["hosts"],
        "guest": metadata["guest"],
        "tags": metadata["tags"],
        "source_links": links,
        "show_notes": "\n".join(f"- [{link['title']}]({link['url']})" for link in links),
    }


def telegram_markdown(annotation: dict) -> str:
    return f"""🎙️ {annotation["title"]}

{annotation["short_description"]}

{annotation["show_notes"]}

Аудио: {annotation["audio_file"]}
"""


def podcast_html(annotation: dict) -> str:
    notes = "".join(
        f'<li><a href="{html.escape(link["url"])}">{html.escape(link["title"])}</a></li>'
        for link in annotation["source_links"]
    )
    return (
        f"<p>{html.escape(annotation['summary_200_words'])}</p>"
        f"<ul>{notes}</ul>"
    )


def archive_run(run_dir: Path, vault_dir: Path, db_path: Path = DEFAULT_DB) -> Path:
    run_dir = run_dir.resolve()
    data = load_archive_data(run_dir)
    content = data["content"] or legacy_content(data["state"], data["script"], data["ranked"])
    metadata = build_metadata(run_dir, data)
    episode_id = metadata["episode_id"]
    archive_dir = run_dir / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    audio_path = copy_audio(data["episode"], vault_dir, episode_id)
    ensure_placeholder_cover(vault_dir)
    source_images = download_source_images(content, vault_dir, episode_id)
    content["cover"]["downloaded_source_images"] = source_images
    cover_path = write_episode_cover(metadata, content, vault_dir, archive_dir, source_images)
    metadata["audio_file"] = str(audio_path)
    metadata["cover_image"] = str(cover_path)
    (archive_dir / "episode_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (archive_dir / "episode_content.json").write_text(
        json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (archive_dir / "sources.json").write_text(
        json.dumps(metadata["sources"], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    annotation = build_annotation(metadata, content, audio_path, cover_path)
    (archive_dir / "episode_annotation.json").write_text(
        json.dumps(annotation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (archive_dir / "telegram.md").write_text(
        telegram_markdown(annotation), encoding="utf-8"
    )
    (archive_dir / "podcast_description.html").write_text(
        podcast_html(annotation), encoding="utf-8"
    )
    note = episode_markdown(metadata, content, audio_path, cover_path)
    (archive_dir / "episode.md").write_text(note, encoding="utf-8")
    episodes_dir = vault_dir / "Episodes"
    episodes_dir.mkdir(parents=True, exist_ok=True)
    output = episodes_dir / f"{episode_id}.md"
    output.write_text(note, encoding="utf-8")
    news_dir = vault_dir / "News"
    news_dir.mkdir(parents=True, exist_ok=True)
    for item in content.get("items", []):
        (news_dir / f"{item['fingerprint']}.md").write_text(
            news_markdown(item, episode_id), encoding="utf-8"
        )
    data_dir = vault_dir / "Data" / episode_id
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, value in {
        "episode_content.json": content,
        "episode_script.json": data["script"],
        "episode_metadata.json": metadata,
        "episode_annotation.json": annotation,
    }.items():
        (data_dir / name).write_text(
            json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    conn = news_memory.connect(db_path)
    news_memory.mark_covered(conn, content.get("items", []), episode_id, metadata["news_date"], str(output))
    return output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--vault", type=Path, default=ROOT / "vault")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    try:
        print(archive_run(args.run_dir, args.vault, args.db))
        return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
