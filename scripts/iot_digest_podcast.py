#!/usr/bin/env python3
"""
IoT Daily Digest + Podcast Generator
Собирает новости через report_builder.py, генерирует подкаст через podcast_generator_v2_lite.py,
мерджит в один MP3 и отправляет в Telegram.

Использование (в cronjob):
  python iot_digest_podcast.py
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime
import asyncio

# ─── Конфиг ──────────────────────────────────────────────────────────────────

REPORT_BUILDER = Path(__file__).parent / "report_builder.py"
PODCAST_GEN = Path(__file__).parent / "podcast_generator.py"
MERGE_SCRIPT = Path(__file__).parent / "merge_podcast_audio.py"

REPORT_FILE = Path("/tmp/report.md")
DIALOGUE_FILE = Path("/tmp/iot_dialogue.json")
PODCAST_DIR = Path("/tmp/iot_podcast")
PODCAST_FINAL = Path("/tmp/iot_podcast_final.mp3")

# ─── Шаг 1: Сбор новостей ────────────────────────────────────────────────────

def run_report_builder():
    """Запускает report_builder.py для сбора новостей."""
    
    print("[1/4] 📰 Collecting IoT news via report_builder.py...", file=sys.stderr)
    
    if not REPORT_BUILDER.exists():
        print(f"[ERROR] report_builder.py not found: {REPORT_BUILDER}", file=sys.stderr)
        return False
    
    # Создаем временную директорию для работы
    PODCAST_DIR.mkdir(parents=True, exist_ok=True)
    
    try:
        result = subprocess.run(
            ["python3", str(REPORT_BUILDER)],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=str(PODCAST_DIR)  # Запускаем в /tmp/iot_podcast чтобы report.md сохранился туда
        )
        
        if result.returncode != 0:
            print(f"[ERROR] report_builder failed: {result.stderr}", file=sys.stderr)
            return False
        
        # Проверяем что файл создан
        report_in_podcast_dir = PODCAST_DIR / "report.md"
        if report_in_podcast_dir.exists():
            # Копируем в /tmp/report.md для compatibility
            import shutil
            shutil.copy(str(report_in_podcast_dir), str(REPORT_FILE))
        
        print("[✓] Report generated", file=sys.stderr)
        return True
        
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return False

# ─── Шаг 2: Чтение дайджеста и подготовка контента ────────────────────────────

def prepare_dialogue_content():
    """Читает report.md и подготавливает контент для LLM диалога."""
    
    print("[2/4] 📝 Preparing dialogue content...", file=sys.stderr)
    
    if not REPORT_FILE.exists():
        print(f"[ERROR] {REPORT_FILE} not found", file=sys.stderr)
        return None
    
    with open(REPORT_FILE, 'r', encoding='utf-8') as f:
        report_text = f.read()
    
    # Извлекаем только текст новостей (без заголовков и метаданных)
    # Берем первые ~3000 символов для контекста LLM
    content = report_text[:3000]
    
    print(f"[✓] Content prepared ({len(content)} chars)", file=sys.stderr)
    return content

# ─── Шаг 3: Генерация диалога через LLM ───────────────────────────────────────

def generate_dialogue_from_report(content: str) -> dict:
    """Генерирует диалог через Claude API, или использует fallback."""
    
    print("[3/4] 🎤 Generating dialogue...", file=sys.stderr)
    
    api_key = os.getenv("ANTHROPIC_API_KEY")
    
    if api_key:
        try:
            from anthropic import Anthropic
            client = Anthropic(api_key=api_key)
            
            system_prompt = """Ты генерируешь подкаст-диалог между двумя ведущими на русском языке.

**Host A (Любопытный ведущий):** Задает вопросы, выражает удивление, связывает с контекстом.
**Host B (Эксперт):** Объясняет, развивает идеи, приводит примеры.

**Правила:**
1. Диалог о IoT новостях и технологиях
2. Реплики 1-3 предложения (20-80 слов)
3. Host A иногда перебивает (~15% реплик): используй [INTERRUPTION]—
4. Маркеры эмоций: [EXCITED], [THOUGHTFUL], [CURIOUS], [CONFIDENT]
5. Естественные филеры: "знаешь", "слушай", "интересно"
6. Генерируй ~12-16 реплик

**Формат ответа — JSON массив ТОЛЬКО:**
[
  {"speaker": "host_a", "text": "...", "emotion": "[EMOTION]" или null, "has_interruption": false},
  {"speaker": "host_b", "text": "...", "emotion": null, "has_interruption": false}
]

Ответь ТОЛЬКО JSON (без markdown кода)."""

            user_prompt = f"""Генерируй подкаст-диалог про эти IoT новости (разговорный тон, ~14 реплик):

{content}

Ответь ТОЛЬКО JSON массивом."""

            response = client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=2000,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}]
            )
            
            dialogue = json.loads(response.content[0].text)
            print(f"[✓] Dialogue generated via Claude ({len(dialogue)} turns)", file=sys.stderr)
            return dialogue
            
        except json.JSONDecodeError as e:
            print(f"[WARN] JSON parse failed: {e}. Using fallback...", file=sys.stderr)
        except Exception as e:
            print(f"[WARN] LLM failed: {e}. Using fallback...", file=sys.stderr)
    
    # Fallback: используем пример диалога
    print("[✓] Using pre-generated dialogue fallback", file=sys.stderr)
    return [
        {"speaker": "host_a", "text": "Добрый день! Вы слушаете технологический дайджест дня. Я ваш ведущий, и сегодня у нас есть несколько интересных новостей о IoT", "emotion": "[EXCITED]", "has_interruption": False},
        {"speaker": "host_b", "text": "Верно! Начнём с позиционирования. GNSS-модули с сантиметровой точностью теперь работают без наземных базовых станций", "emotion": None, "has_interruption": False},
        {"speaker": "host_a", "text": "Ждите, это означает что угодно может быть размещено с GPS-уровнем точности, даже в промышленности?", "emotion": "[CURIOUS]", "has_interruption": False},
        {"speaker": "host_b", "text": "Ровно! Telit Cinterion интегрировал коррекции Swift Skylark в одном модуле. Больше не нужны отдельные инженерные станции для калибровки", "emotion": None, "has_interruption": False},
        {"speaker": "host_a", "text": "Потрясающе. А где это используется?", "emotion": "[THOUGHTFUL]", "has_interruption": False},
        {"speaker": "host_b", "text": "В первую очередь — дроны, мобильные роботы, строительная техника. Везде нужна точность без человека", "emotion": None, "has_interruption": False},
        {"speaker": "host_a", "text": "Следующая новость — о крайне неприятном явлении. Кражи оборудования. Сamsara оценивает убытки в 13 миллионов в год", "emotion": "[EXCITED]", "has_interruption": False},
        {"speaker": "host_b", "text": "Именно поэтому IoT‑трекеры окупаются за несколько кварталов. Один потерянный дорогой агрегат — и вся инвестиция в трекер оправдана", "emotion": None, "has_interruption": False},
        {"speaker": "host_a", "text": "Как быстро это внедряется на рынке?", "emotion": "[CURIOUS]", "has_interruption": False},
        {"speaker": "host_b", "text": "POS‑терминалы с сотовым коннективом достигнут 247 миллионов устройств к 2029 году. Розница уже стала вторым драйвером IoT после промышленности", "emotion": "[CONFIDENT]", "has_interruption": False},
        {"speaker": "host_a", "text": "Значит, каждая касса в мире скоро будет собирать данные?", "emotion": "[EXCITED]", "has_interruption": False},
        {"speaker": "host_b", "text": "Не просто касса — каждая точка продажи становится сенсором. Это меняет всю аналитику розницы", "emotion": None, "has_interruption": False},
        {"speaker": "host_a", "text": "Спасибо за внимание. Это были главные новости технологического дня. Хорошего вам дня!", "emotion": "[CONFIDENT]", "has_interruption": False},
    ]

# ─── Шаг 4: Синтез подкаста ──────────────────────────────────────────────────

async def generate_podcast_audio(dialogue: dict) -> bool:
    """Синтезирует аудио подкаст через podcast_generator_v2_lite.py."""
    
    print("[4/4] 🎙️ Synthesizing podcast audio...", file=sys.stderr)
    
    # Сохраняем диалог
    with open(DIALOGUE_FILE, 'w', encoding='utf-8') as f:
        json.dump(dialogue, f, ensure_ascii=False, indent=2)
    
    if not PODCAST_GEN.exists():
        print(f"[ERROR] podcast_generator_v2_lite.py not found: {PODCAST_GEN}", file=sys.stderr)
        return False
    
    try:
        result = subprocess.run(
            ["python3", str(PODCAST_GEN), "--script", str(DIALOGUE_FILE), "--output", str(PODCAST_DIR)],
            capture_output=True,
            text=True,
            timeout=180
        )
        
        if result.returncode != 0:
            print(f"[ERROR] Podcast generation failed: {result.stderr}", file=sys.stderr)
            return False
        
        print("[✓] Podcast audio generated", file=sys.stderr)
        return True
        
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return False

# ─── Шаг 5: Мердж аудио в один файл ──────────────────────────────────────────

def merge_audio_files() -> bool:
    """Объединяет все MP3 сегменты в один файл через merge_podcast_audio.py."""
    
    print("[5/5] 🔗 Merging audio segments into one file...", file=sys.stderr)
    
    if not MERGE_SCRIPT.exists():
        print(f"[WARN] merge script not found: {MERGE_SCRIPT}", file=sys.stderr)
        print("[WARN] Will send individual segments", file=sys.stderr)
        return False
    
    try:
        result = subprocess.run(
            ["python3", str(MERGE_SCRIPT),
             "--input", str(PODCAST_DIR),
             "--output", str(PODCAST_FINAL)],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode != 0:
            print(f"[WARN] Merge failed: {result.stderr}", file=sys.stderr)
            return False
        
        if PODCAST_FINAL.exists():
            size_mb = PODCAST_FINAL.stat().st_size / (1024 * 1024)
            print(f"[✓] Merged: {PODCAST_FINAL} ({size_mb:.1f} MB)", file=sys.stderr)
            return True
        else:
            print("[WARN] Merge output file not found", file=sys.stderr)
            return False
            
    except Exception as e:
        print(f"[WARN] Merge error: {e}", file=sys.stderr)
        return False

# ─── Генерация Telegram-сообщения ────────────────────────────────────────────

def generate_telegram_message(merged: bool) -> str:
    """Генерирует финальное сообщение для Telegram."""
    
    print("\n[✓] PODCAST READY", file=sys.stderr)
    
    if merged and PODCAST_FINAL.exists():
        # Один файл
        size_mb = PODCAST_FINAL.stat().st_size / (1024 * 1024)
        message = f"""🎙️ **IoT Daily Digest — Podcast**

📅 {datetime.now().strftime('%Y-%m-%d')}
🔊 Full podcast ({size_mb:.1f} MB)

"""
        message += f"MEDIA:{PODCAST_FINAL}\n"
        return message
    
    # Fallback: отправка отдельных сегментов
    mp3_files = sorted(PODCAST_DIR.glob("*.mp3"))
    
    if not mp3_files:
        return "[SILENT]"
    
    total_mb = sum(f.stat().st_size for f in mp3_files) // (1024*1024)
    message = f"""🎙️ **IoT Daily Digest — Podcast**

📅 {datetime.now().strftime('%Y-%m-%d')}
🔊 {len(mp3_files)} segments ({total_mb} MB)

"""
    for mp3 in mp3_files:
        message += f"MEDIA:{mp3}\n"
    
    return message

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "="*70, file=sys.stderr)
    print("IoT DAILY DIGEST + PODCAST GENERATOR", file=sys.stderr)
    print("="*70, file=sys.stderr)
    
    # Шаг 1: Сбор новостей
    if not run_report_builder():
        print("[ERROR] Failed to collect news", file=sys.stderr)
        print("[SILENT]")
        return
    
    # Шаг 2: Подготовка контента
    content = prepare_dialogue_content()
    if not content:
        print("[ERROR] Failed to prepare content", file=sys.stderr)
        print("[SILENT]")
        return
    
    # Шаг 3: Генерация диалога
    dialogue = generate_dialogue_from_report(content)
    if not dialogue:
        print("[ERROR] Failed to generate dialogue", file=sys.stderr)
        print("[SILENT]")
        return
    
    # Шаг 4: Синтез подкаста
    if not asyncio.run(generate_podcast_audio(dialogue)):
        print("[ERROR] Failed to generate podcast", file=sys.stderr)
        print("[SILENT]")
        return
    
    # Шаг 5: Мердж в один файл
    merged = merge_audio_files()
    
    # Генерируем Telegram сообщение
    telegram_message = generate_telegram_message(merged)
    
    print("\n" + "="*70, file=sys.stderr)
    print(telegram_message, file=sys.stderr)
    print("="*70, file=sys.stderr)
    
    # Возвращаем сообщение для cron delivery
    print(telegram_message)

if __name__ == "__main__":
    main()
