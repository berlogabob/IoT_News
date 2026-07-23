#!/usr/bin/env python3
"""Build a canonical episode script from ranked news."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import jsonschema
import yaml


ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import news_memory

DEFAULT_CONFIG = ROOT / "config" / "pipeline.yaml"
DEFAULT_SCHEMA = ROOT / "schemas" / "episode_script.schema.json"
DEFAULT_CONTENT_SCHEMA = ROOT / "schemas" / "episode_content.schema.json"
DEFAULT_MEMORY_DB = ROOT / "data" / "news_memory.sqlite"
LATIN_RE = re.compile(r"[A-Za-z]")
CYRILLIC_RE = re.compile(r"[А-Яа-яЁё]")
MONEY_RE = re.compile(
    r"\$(?P<amount>[0-9]+(?:\.[0-9]+)?)\s*(?P<suffix>million|billion|thousand|[MBK])?\b",
    re.IGNORECASE,
)

SPOKEN_NAMES = {
    "AI": "эй-ай",
    "AWS": "эй-дабл-ю-эс",
    "Google": "Гугл",
    "Railway": "Рейлвей",
    "Claude Code": "Клод Код",
    "Claude": "Клод",
    "Goose": "Гус",
    "Listen Labs": "Лисен Лэбс",
    "Salesforce": "Сейлсфорс",
    "Slackbot": "Слэкбот",
    "Microsoft": "Майкрософт",
    "Anthropic": "Антропик",
    "Docker": "Докер",
    "Python": "Пайтон",
    "Linux": "Линукс",
    "GitHub": "Гит-Хаб",
    "OpenAI": "Опен-Эй-Ай",
    "IoT": "ай-о-ти",
}

CATEGORY_LABELS = {
    "ai": "искусственного интеллекта",
    "iot": "интернета вещей",
}


def load_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise ValueError(f"config not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("pipeline config must be a mapping")
    return data


def load_ranked(path: Path) -> list[dict]:
    try:
        articles = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"ranked input not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"invalid ranked JSON at line {exc.lineno}: {exc.msg}"
        ) from exc
    if not isinstance(articles, list) or not articles:
        raise ValueError("ranked input must be a non-empty JSON list")
    required = {"article_id", "title", "summary", "link", "category"}
    if any(
        not isinstance(article, dict) or required - article.keys()
        for article in articles
    ):
        raise ValueError(
            "each ranked article must contain article_id, title, summary, link, and category"
        )
    return articles


def source_articles(articles: list[dict], limit: int) -> list[dict]:
    usable = [article for article in articles if article.get("link")][:limit]
    if not usable:
        raise ValueError("ranked input has no articles with source links")
    return usable


def select_speakers(config: dict, articles: list[dict]) -> tuple[list[str], str]:
    episode = config.get("episode", {})
    hosts = episode.get("hosts")
    if not isinstance(hosts, list) or len(hosts) != 2 or len(set(hosts)) != 2:
        raise ValueError("episode.hosts must contain two unique speaker IDs")
    category = articles[0].get("category")
    guest = episode.get("guest_by_category", {}).get(
        category, episode.get("default_guest")
    )
    if not isinstance(guest, str) or not guest or guest in hosts:
        raise ValueError("episode guest configuration is invalid")
    return hosts, guest


def sources_for(articles: list[dict]) -> list[dict]:
    return [
        {
            "source_id": article.get("article_id") or article["source_id"],
            "title": article["title"].strip(),
            "url": (article.get("link") or article.get("url") or "").strip(),
        }
        for article in articles
    ]


def russian_letter_ratio(text: str) -> float:
    latin = len(LATIN_RE.findall(text))
    cyrillic = len(CYRILLIC_RE.findall(text))
    total = latin + cyrillic
    return cyrillic / total if total else 1.0


def spoken_entities(article: dict, limit: int = 3) -> list[str]:
    haystack = f"{article.get('title', '')} {article.get('summary', '')}"
    found = []
    for raw, spoken in sorted(SPOKEN_NAMES.items(), key=lambda item: -len(item[0])):
        if re.search(rf"\b{re.escape(raw)}\b", haystack, re.IGNORECASE):
            if spoken not in found:
                found.append(spoken)
        if len(found) >= limit:
            break
    return found


def money_context(article: dict) -> str:
    haystack = f"{article.get('title', '')} {article.get('summary', '')}"
    match = MONEY_RE.search(haystack)
    if not match:
        return ""
    if not match.group("suffix"):
        return ""
    amount = match.group("amount")
    suffix = {
        "m": "миллионов",
        "million": "миллионов",
        "b": "миллиардов",
        "billion": "миллиардов",
        "k": "тысяч",
        "thousand": "тысяч",
    }.get((match.group("suffix") or "").lower(), "")
    return f"В новости упоминается сумма: {amount} {suffix} долларов."


def russian_fallback_line(article: dict) -> str:
    category = CATEGORY_LABELS.get(article.get("category"), "технологий")
    entities = spoken_entities(article)
    entity_text = f"Главные участники: {', '.join(entities)}. " if entities else ""
    money = money_context(article)
    if money:
        money += " "
    return (
        f"Новость из сферы {category}. "
        f"{entity_text}{money}"
        "Суть для слушателя: компании ускоряют продукты и инфраструктуру, "
        "потому что рынок требует больше автоматизации и меньше ручной работы."
    )


def words(text: str, limit: int) -> str:
    return " ".join(str(text).split()[:limit])


def content_item(article: dict, memory: dict) -> dict:
    source_summary = words(article.get("summary", ""), 900)
    cleaned = russian_fallback_line(article)
    previous = memory["previous_episode_ids"]
    tts_text = cleaned
    if memory["memory_status"] == "follow_up" and previous:
        tts_text = f"Это продолжение темы из выпуска {previous[-1]}. {cleaned}"
    tags = [tag for tag in {article.get("category", ""), article.get("source_id", "")} if tag]
    return {
        "source_id": article["article_id"],
        "fingerprint": memory["fingerprint"],
        "title_key": memory["title_key"],
        "topic_key": memory["topic_key"],
        "title": article["title"].strip(),
        "url": article.get("link", "").strip(),
        "source": article.get("source", ""),
        "category": article.get("category", ""),
        "proof_links": [
            {
                "title": article["title"].strip(),
                "url": article.get("link", "").strip(),
                "source": article.get("source", ""),
            }
        ],
        "tags": tags,
        "entities": spoken_entities(article),
        "memory_status": memory["memory_status"],
        "previous_episode_ids": previous,
        "short_summary": words(cleaned, 200),
        "cleaned_text": cleaned,
        "source_summary": source_summary,
        "tts_text": tts_text,
        "image_candidates": list(article.get("image_urls", []) or []),
    }


def fit_line(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def build_episode_content(
    articles: list[dict],
    config: dict,
    episode_id: str,
    news_date: str,
    db_path: Path | None,
) -> dict:
    max_items = int(config.get("episode", {}).get("article_count", 5))
    kept = []
    skipped_repeats = []
    conn = news_memory.connect(db_path) if db_path else None
    for article in articles:
        memory = news_memory.classify(conn, article) if conn else {
            "fingerprint": news_memory.fingerprint(article),
            "title_key": news_memory.title_key(article.get("title", "")),
            "topic_key": news_memory.topic_key(article.get("title", "")),
            "memory_status": "new",
            "previous_episode_ids": [],
        }
        if memory["memory_status"] == "repeat":
            skipped_repeats.append(
                {
                    "source_id": article["article_id"],
                    "title": article["title"],
                    "previous_episode_ids": memory["previous_episode_ids"],
                }
            )
            continue
        kept.append(content_item(article, memory))
        if len(kept) >= max_items:
            break
    base = {
        "episode_id": episode_id,
        "news_date": news_date,
        "title": "Ежедневный обзор IoT и AI",
        "skipped_repeat_count": len(skipped_repeats),
        "skipped_repeats": skipped_repeats,
    }
    if not kept:
        return {
            **base,
            "status": "no_new_items",
            "summary_200_words": "Новых или существенно обновлённых новостей для выпуска нет.",
            "tags": [],
            "cover": {
                "placeholder": "vault/Assets/covers/placeholder.svg",
                "prompt": "No new IoT News episode cover placeholder.",
                "source_images": [],
                "downloaded_source_images": [],
            },
            "items": [],
        }
    tags = sorted({tag for item in kept for tag in item["tags"]})
    source_images = []
    for item in kept:
        for url in item["image_candidates"]:
            if url not in source_images:
                source_images.append(url)
    summary = words(" ".join(item["short_summary"] for item in kept), 200)
    return {
        **base,
        "status": "ready",
        "summary_200_words": summary,
        "tags": tags,
        "cover": {
            "placeholder": "vault/Assets/covers/placeholder.svg",
            "prompt": (
                "Square podcast cover for a Russian IoT and AI news episode. "
                f"Topics: {', '.join(tags)}. Clean modern tech editorial style."
            ),
            "source_images": source_images[:3],
            "downloaded_source_images": [],
        },
        "items": kept,
    }


def deterministic_script(
    articles: list[dict], config: dict, episode_id: str, hosts: list[str], guest: str
) -> dict:
    max_lines = int(config.get("episode", {}).get("max_lines", 16))
    max_chars = int(config.get("episode", {}).get("max_chars_per_line", 500))
    selected = articles[: int(config.get("episode", {}).get("article_count", 5))]
    speakers = [hosts[0], hosts[1], guest]
    lines = [
        {
            "line_id": "line_001",
            "speaker": hosts[0],
            "text": "Здравствуйте. Это подробный выпуск новостей интернета вещей и искусственного интеллекта: спокойно разбираем, что произошло, почему это важно и где заканчивается маркетинг.",
            "pause_after_ms": 300,
            "source_ids": [],
        }
    ]
    per_article = max(1, (max_lines - 2) // max(1, len(selected)))
    templates = [
        "Первая деталь: {base} Здесь важно не название продукта само по себе, а то, какую рабочую привычку оно меняет для команд, разработчиков и пользователей.",
        "Контекст для слушателя: эта новость показывает, что рынок двигается от отдельных демонстраций к прикладным сценариям, где ценятся скорость внедрения, стоимость владения, контроль над данными и понятная ответственность.",
        "Практический вывод: если смотреть на это как на рабочий инструмент, главный вопрос не в громком анонсе, а в том, насколько стабильно решение выдержит реальную нагрузку, интеграции, безопасность и поддержку.",
        "Риск тоже понятен: вокруг таких запусков легко перепутать маркетинговый эффект с продуктовой зрелостью. Поэтому полезно проверять, кто платит, кто внедряет и какая часть процесса действительно автоматизируется.",
        "Ещё один слой — влияние на инфраструктуру. Когда такие инструменты становятся массовыми, меняются требования к облакам, устройствам, каналам связи, журналированию действий и к тому, как команды объясняют решения внутри компании.",
        "Для пользователя это выглядит проще, чем есть на самом деле: нажал кнопку, получил результат. Но под капотом остаются данные, права доступа, качество исходной информации, стоимость ошибок и необходимость понятного отката.",
        "Поэтому я бы смотрел на метрики после запуска: сколько ручных шагов исчезло, насколько быстрее стала работа, не выросли ли риски безопасности и есть ли понятный экономический эффект, а не только красивая демонстрация.",
        "Если связать это с предыдущими новостями, виден общий сдвиг: инструменты всё чаще берут на себя не одну узкую операцию, а целый кусок рабочего процесса. Это удобно, но требует дисциплины в проверке результатов.",
        "Для рынка это означает ещё один шаг к нормализации искусственного интеллекта и интернета вещей как обычной инфраструктуры, а не отдельной экспериментальной витрины для презентаций.",
    ]
    line_no = 2
    for article in selected:
        text = article.get("tts_text") or russian_fallback_line(article)
        source_id = article.get("article_id") or article["source_id"]
        for template in templates[:per_article]:
            lines.append(
                {
                    "line_id": f"line_{line_no:03d}",
                    "speaker": speakers[(line_no - 2) % len(speakers)],
                    "text": fit_line(template.format(base=text), max_chars),
                    "pause_after_ms": 250,
                    "source_ids": [source_id],
                }
            )
            line_no += 1
    lines.append(
        {
            "line_id": f"line_{line_no:03d}",
            "speaker": hosts[1],
            "text": "На этом всё. Ссылки на источники, описание выпуска и материалы сохранены рядом с аудио. Спасибо, что слушаете IoT и AI дайджест.",
            "pause_after_ms": 0,
            "source_ids": [],
        }
    )
    return {
        "episode_id": episode_id,
        "language": "ru",
        "title": "Ежедневный обзор IoT и AI",
        "hosts": hosts,
        "guest": guest,
        "segments": [
            {"segment_id": "daily_digest", "title": "Главные новости", "lines": lines}
        ],
        "sources": sources_for(selected),
    }


def _json_content(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE)
    value = json.loads(content)
    if not isinstance(value, dict):
        raise ValueError("LLM response must be a JSON object")
    return value


def apply_llm_text(template: dict, candidate: dict, max_chars: int) -> dict:
    script = json.loads(json.dumps(template))
    if isinstance(candidate.get("title"), str) and candidate["title"].strip():
        script["title"] = candidate["title"].strip()
    candidate_lines = candidate.get("lines")
    if not isinstance(candidate_lines, list):
        raise ValueError("LLM response must contain a lines list")
    replacements = {
        line.get("line_id"): line.get("text", "").strip()
        for line in candidate_lines
        if isinstance(line, dict)
        and isinstance(line.get("line_id"), str)
        and isinstance(line.get("text"), str)
    }
    changed = 0
    for segment in script["segments"]:
        for line in segment["lines"]:
            text = replacements.get(line["line_id"])
            if text and len(text) <= max_chars:
                line["text"] = text
                changed += 1
    if not changed:
        raise ValueError("LLM response did not match any line IDs")
    return script


def llm_script(
    articles: list[dict],
    config: dict,
    episode_id: str,
    hosts: list[str],
    guest: str,
    template: dict,
) -> dict:
    llm = config.get("llm", {})
    endpoint = llm.get("base_url", "").rstrip("/") + "/chat/completions"
    compact_articles = [
        {
            "source_id": article.get("article_id") or article["source_id"],
            "title": article["title"],
            "summary": (article.get("source_summary") or article.get("cleaned_text") or article.get("summary", ""))[:1200],
            "url": article.get("link") or article.get("url"),
            "category": article["category"],
        }
        for article in articles
    ]
    max_chars = int(config["episode"].get("max_chars_per_line", 500))
    line_template = [
        {
            "line_id": line["line_id"],
            "speaker": line["speaker"],
            "text": line["text"],
            "source_ids": line["source_ids"],
        }
        for segment in template["segments"]
        for line in segment["lines"]
    ]
    payload = {
        "model": llm["model"],
        "temperature": llm.get("temperature", 0.65),
        "max_tokens": llm.get("max_tokens", 4000),
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Rewrite the supplied podcast lines as natural Russian dialogue. Preserve every "
                    "line_id, speaker, factual meaning, and source assignment. Return only JSON with "
                    'this shape: {"title": "...", "lines": [{"line_id": "...", '
                    '"text": "..."}]}. Do not return the full episode schema. Target a 15-20 minute episode.'
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "episode_id": episode_id,
                        "hosts": hosts,
                        "guest": guest,
                        "max_chars_per_line": max_chars,
                        "lines": line_template,
                        "articles": compact_articles,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=llm.get("timeout_sec", 240)) as response:
        result = json.loads(response.read())
    candidate = _json_content(result["choices"][0]["message"]["content"])
    return apply_llm_text(template, candidate, max_chars)


def validate_script(script: dict, schema: dict) -> None:
    jsonschema.Draft202012Validator(schema).validate(script)


def validate_content(content: dict, schema: dict) -> None:
    jsonschema.Draft202012Validator(schema).validate(content)


def semantic_errors(script: dict, config: dict, expected_guest: str) -> list[str]:
    errors = []
    expected_hosts = config["episode"]["hosts"]
    if script["hosts"] != expected_hosts:
        errors.append("hosts do not match episode configuration")
    if script["guest"] != expected_guest:
        errors.append("guest does not match the selected category")
    allowed_speakers = set(expected_hosts + [expected_guest])
    source_ids = {source["source_id"] for source in script["sources"]}
    segment_ids = [segment["segment_id"] for segment in script["segments"]]
    if len(segment_ids) != len(set(segment_ids)):
        errors.append("segment IDs must be unique")
    lines = [line for segment in script["segments"] for line in segment["lines"]]
    line_ids = [line["line_id"] for line in lines]
    if len(line_ids) != len(set(line_ids)):
        errors.append("line IDs must be unique")
    if len(lines) > int(config["episode"].get("max_lines", 16)):
        errors.append("script exceeds episode.max_lines")
    for index, line in enumerate(lines):
        if line["speaker"] not in allowed_speakers:
            errors.append(f"{line['line_id']} uses unknown speaker {line['speaker']}")
        if set(line["source_ids"]) - source_ids:
            errors.append(f"{line['line_id']} references unknown sources")
        if 0 < index < len(lines) - 1 and not line["source_ids"]:
            errors.append(f"{line['line_id']} has no source IDs")
        if not re.search(r"[А-Яа-яЁё]", line["text"]):
            errors.append(f"{line['line_id']} has no Russian text")
    return errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build a canonical podcast episode script."
    )
    parser.add_argument("--input", type=Path, required=True, help="Ranked news JSON.")
    parser.add_argument(
        "--output", type=Path, required=True, help="Episode script JSON."
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--content-schema", type=Path, default=DEFAULT_CONTENT_SCHEMA)
    parser.add_argument("--content-output", type=Path)
    parser.add_argument("--memory-db", type=Path, default=DEFAULT_MEMORY_DB)
    parser.add_argument("--news-date")
    parser.add_argument("--no-memory", action="store_true")
    parser.add_argument(
        "--validation-report",
        type=Path,
        help="Validation report path; defaults beside the output script.",
    )
    parser.add_argument(
        "--episode-id",
        help="Stable episode identifier; defaults to the input parent name.",
    )
    parser.add_argument(
        "--offline", action="store_true", help="Use deterministic fallback without LLM."
    )
    parser.add_argument(
        "--approve", action="store_true", help="Record explicit approval for TTS."
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        config = load_yaml(args.config)
        schema = json.loads(args.schema.read_text(encoding="utf-8"))
        content_schema = json.loads(args.content_schema.read_text(encoding="utf-8"))
        ranked = load_ranked(args.input)
        episode_id = args.episode_id or args.input.parent.name or "episode"
        news_date = args.news_date or episode_id.split("--", 1)[0]
        memory_config = config.get("memory", {})
        use_memory = memory_config.get("enabled", True) and not args.no_memory
        db_path = args.memory_db if use_memory else None
        articles = source_articles(ranked, len(ranked))
        content = build_episode_content(articles, config, episode_id, news_date, db_path)
        validate_content(content, content_schema)
        content_output = args.content_output or args.output.with_name("episode_content.json")
        content_output.parent.mkdir(parents=True, exist_ok=True)
        content_output.write_text(
            json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        if content["status"] == "no_new_items":
            report_path = args.validation_report or args.output.with_name(
                "validation_report.json"
            )
            report = {
                "script": None,
                "schema": str(args.schema.resolve()),
                "content": str(content_output.resolve()),
                "valid": True,
                "approval_required": False,
                "approved": False,
                "publishable": False,
                "reason": "no_new_or_follow_up_articles",
                "errors": [],
            }
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            print(f"no publishable news: {content_output}")
            print(f"validation: valid=True, publishable=False: {report_path}")
            return 0
        articles = content["items"]
        hosts, guest = select_speakers(config, articles)
        fallback = deterministic_script(articles, config, episode_id, hosts, guest)
        generator = "deterministic fallback"
        if args.offline:
            script = fallback
        else:
            try:
                script = llm_script(
                    articles, config, episode_id, hosts, guest, fallback
                )
                validate_script(script, schema)
                generator = "local LLM"
            except (
                KeyError,
                OSError,
                URLError,
                ValueError,
                json.JSONDecodeError,
                jsonschema.ValidationError,
            ) as exc:
                if not config.get("llm", {}).get("deterministic_fallback", True):
                    raise RuntimeError(f"local LLM failed: {exc}") from exc
                print(
                    f"warning: local LLM failed, using deterministic fallback: {exc}",
                    file=sys.stderr,
                )
                script = fallback
        validate_script(script, schema)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        errors = semantic_errors(script, config, guest)
        approval_required = config.get("review", {}).get("required_before_tts", True)
        valid = not errors
        approved = valid and (args.approve or not approval_required)
        report_path = args.validation_report or args.output.with_name(
            "validation_report.json"
        )
        report = {
            "script": str(args.output.resolve()),
            "schema": str(args.schema.resolve()),
            "generator": generator,
            "valid": valid,
            "approval_required": approval_required,
            "approved": approved,
            "publishable": True,
            "errors": errors,
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        if errors:
            raise RuntimeError("script validation failed: " + "; ".join(errors))
        print(f"script ready via {generator}: {args.output}")
        print(f"validation: valid={valid}, approved={approved}: {report_path}")
        return 0
    except (
        json.JSONDecodeError,
        jsonschema.SchemaError,
        jsonschema.ValidationError,
        OSError,
        RuntimeError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
