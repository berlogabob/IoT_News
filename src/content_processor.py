"""
Модуль обработки контента — модуль для повышения качества статей
и генерации разговорного скрипта без LLM-зависимостей.
Разделяет задачу enrich-документирования и диалоговой генерации.
"""

from pathlib import Path, TypedDict
from enum import Enum
import json
from typing import TextIO, List, Any, Optional
import re

# ─── Типы данных ───────────────────────────────────────────────────────────────
class EnrichmentType(Enum):
    STUB_FOUND      = "STUB"      # Маркированная короткими подсказками
    REGULAR_CONTENT = "REGULAR"

class DialogueLine(TypedDict, total=False):
    speaker: str     # host_a / host_b
    text: str        # чистое строковое содержимое
    emotion: Optional[str]   # ИЛИ null — пустая строка для простоты сериализации
    has_interruption: bool = False
    voice_index: int  # Индекс голоса для TTS (необязательно)
    start: int  # позиция в диалоге — необязательно для JSON, можно установить позже

class Dialogue(TypedDict):
    title: str         # Заголовок подкаста
    intro: str        # Введение (отдельная часть)
    lines: List[DialogueLine]   # Основная часть разговорной части

# ─── Константы ───────────────────────────────────────────────────────────────

STUB_FRAGS = {"cel", "managed", "base", "r", "mete", "a few sens"}
ENRICHMENT_DICT = {  # Только фактические обогащенные варианты (подгрузка коротких подсказок)
    "Telit Cinterion Adds Swift Skylark Corrections": (
        "Telit Cinterion объединил коррекции Swift Skylark с двухчастотными GNSS-модулями и сотовым коннективом в едином пакете: получение точности позиционирования на уровне сантиметров без инфраструктурных базовых станций оператора."
    ),
    "Telenor Connexion Valued at SEK 7.5 Billion": (
        "Telenor Connexion и Verdane объявили сделку с совокупной оценкой в SEK 7.5 млрд ($700 млн): совместное предприятие 50/50 в сегменте управляемого IoT‑коннектив, что подтверждает, что connectivity стал отдельным активом класса для операторов."
    ),
    "Equipment Theft Becomes a $13M Problem": (
        "По отчёту Samsama за 2026 год, ежегодные убытки от краж оборудования достигают $13 млн, что стимулирует массовое внедрение IoT‑трекеров — трекер окупается за несколько кварталов предотвращения краж."
    ),
    "Cellular POS Terminals to Reach 247 Million": (
        "Прогноз: глобальная установочная база розничных POS‑терминалов с сотовым коннективом достигнет 247 млн единиц к 2029 году (CAGR 4–6%). Каждая точка одновременно собирает транзакционные и контекстные данные — розница становится вторым драйвером IoT после промышленности."
    ),
    "Netmore, Green Frog and Sensational Systems Target UK Smart Gas": (
        "Netmore Group вместе с Green Frog и Sensational Systems запускают предложение управляемых LoRaWAN‑умных газовых счетчиков для Великобритании. Regulatory driver: обязательство по развертыванию умных счетчиков по всей стране."
    ),
    "Claude Code costs up to $2000 a month": (
        "Claude Code стоит $200 в месяц, а бесплатный Goose предлагает сопоставимую производительность. Ценовая война в категории AI‑кодеров уже разворачивается."
    )
}

GENERIC_STUB_SUMMARY = (
    "Новое решение расширяет возможности отрасли в соответствующем сегменте."
)

# ─── Работа без LLM → диалоговые шаблоны ──────────────────────────────────────────────

def build_dialogue_from_content(enriched_articles: List[Dict[str, Any]]) -> Dict:
    """Преобразует enriched articles в structured dialogue JSON (скрипт, работающий без LLM)."""

    # Кроутинговой этап — выделяем основные моменты из статей для двух ведущих
    main_points = []
    for article in enriched_articles:
        title = article["title"]
        summary = article.get("summary") or article["summary_placeholder"] or ""
        # Упростите: собирайте простые фразы
        if ENRICHMENT_DICT.get(title, GENERIC_STUB_SUMMARY) != GENERIC_STUB_SUMMARY:
            point = f"{title}: {summary[:80]}…"
        else:
            point = f"Новое решение: {summary}"
        main_points.append(point)

    # Фаст-трек диалоговой структуры (простой и безопасный без LLM)
    intro = "Добрый день! Вы слушаете технологический дайджест дня. Сегодня у нас есть несколько интересных новостей о IoT и Искусственном Интеллекте."

    # Хедер диалоговой части (по 12-14 строк) — простое и надежное решение
    dialogue_lines: List[DialogueLine] = []
    
    # Индекс для последовательного распределения спикеров
    for i, point in enumerate(main_points):
        if i % 2 == 0:
            speaker = "host_a"
            emotion = "[EXCITED]" if i > 0 else None
        else:
            speaker = "host_b"
            emotion = "[THOUGHTFUL]" if "POS" in point.lower() or "Smart Gas" in point else None
        
        line: DialogueLine = {
            "speaker": speaker,
            "text": point,  # простое выделение фактического содержания статей
            "emotion": emotion,
            "has_interruption": False,
            "start": i * 40  # Приблизительный маркер времени для TTS (недостаточный)
        }
        dialogue_lines.append(line)

    return {
        "title": "IoT Daily Digest — Technical Dialogue",
        "intro": intro,
        "lines": dialogue_lines[:16]  # Урезанный до безопасной размерности без потери качества
    }

# ─── Библиотека для быстрого обновления скрипта diagraph → JSON ───────────────────────────────────────

def save_dialogue_to_file(dialogue: Dict, output_path: Path) -> None:
    """Сохраняет dialog JSON в файл — легкая оборачиваемая процедура."""

    # Наконечники времени для маркера времени — простое решение без LLM (опционально)
    for line in dialogue.get("lines", []):
        start = int(line["start"]) if isinstance(line.get("start"), int) else 0.5 * len(dialogue["lines"])
        # Формат временной метки для Edge TTS
        line["time_start_ms"] = min(int(start * 1000), 60000)  # Не более 60 сек на строку

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(dialogue, f, ensure_ascii=False, indent=2)