#!/usr/bin/env python3
"""
Podcast Generator v2 LITE — генерация диалога и синтез звука (без зависимости от Anthropic API при синтезе).

Использование:
  # Только синтез готового диалога (JSON):
  python podcast_generator_v2_lite.py --script dialog_script.json --output /tmp/podcast/

Зависимости:
  pip install edge-tts
"""

import asyncio
import argparse
import os
import re
import json
from pathlib import Path
from typing import Optional, List, Dict, Tuple
import sys

import edge_tts

# ─── Конфигурация голосов ────────────────────────────────────────────────────

VOICES = {
    "host_a": "ru-RU-DmitryNeural",        # Мужской — любопытный ведущий
    "host_b": "ru-RU-SvetlanaNeural",      # Женский — эксперт-ведущая
}

# Маркеры эмоций (удаляются перед синтезом, не влияют на голос)
EMOTION_MARKERS = {
    "[EXCITED]": {"rate": "+15%", "pitch": "+5Hz"},
    "[THOUGHTFUL]": {"rate": "-10%", "pitch": "-3Hz"},
    "[UNCERTAIN]": {"rate": "-5%", "pitch": "-2Hz"},
    "[CONFIDENT]": {"rate": "+10%", "pitch": "+3Hz"},
    "[CURIOUS]": {"rate": "+0%", "pitch": "+2Hz"},
    "[EMPHATIC]": {"rate": "-5%", "pitch": "+5Hz"},
}

# Особые маркеры
SPECIAL_MARKERS = {
    "[ACRONYM:AI]": "ай-ай",           # долгое И
    "[ACRONYM:ML]": "эм-эл",
    "[ACRONYM:LLM]": "эл-эл-эм",
    "[ACRONYM:QC]": "кью-си",          # Quantum Computing
    "[PAUSE:SHORT]": "...",             # короткая пауза
    "[PAUSE:LONG]": ".....",            # длинная пауза
    "[INTERRUPTION]": "—",              # перебывание
}

# ─── Предобработка текста ────────────────────────────────────────────────────

TERM_DICT = {
    # ── Тех-термины и бренды ──
    "AI": "Эй-Ай", "ML": "Эм-Эл", "IoT": "Ай-О-Ти", "API": "Эй-Пи-Ай",
    "GPU": "Джи-Пи-Ю", "CPU": "Си-Пи-Ю", "RAM": "Рам", "SSD": "Эс-Эс-Ди",
    "USB": "Ю-Эс-Би", "Wi-Fi": "Вай-Фай", "5G": "Пять-Джи", "6G": "Шесть-Джи",
    "NFC": "Эн-Эф-Си", "QR": "Кью-Ар", "GPS": "Джи-Пи-Эс", "LED": "Лед",
    "VR": "Ви-Ар", "AR": "А-Ар", "SaaS": "Сас", "DevOps": "Дев-Опс",
    "Git": "Гит", "GitHub": "Гит-Хаб", "Python": "Пайтон",
    "Docker": "Докер", "Linux": "Линукс", "macOS": "Мак-О-Эс",
    "iOS": "Ай-О-Эс", "Android": "Андроид", "Windows": "Виндоус",
    "Chrome": "Хром", "Safari": "Сафари", "Edge": "Эдж",
    "SQL": "Эс-Кью-Эл", "HTML": "Эч-Ти-Эм-Эл", "CSS": "Си-Эс-Эс",
    "JSON": "Джей-сон", "URL": "Ю-Ар-Эл", "HTTP": "Эч-Ти-Ти-Пи",
    "HTTPS": "Эч-Ти-Ти-Пи-Эс", "SSH": "Эс-Эс-Эч", "VPN": "Ви-Пи-Эн",
    "DNS": "Ди-Эн-Эс", "IP": "Ай-Пи", "TCP": "Ти-Си-Пи",
    "LLM": "Эл-Эл-Эм", "ChatGPT": "Чат-Джи-Пи-Ти",
    "Claude": "Клод", "Gemini": "Джемини", "Grok": "Грок",
    "Llama": "Лама", "OpenAI": "Опен-Эй-Ай",
    "Google": "Гугл", "Qubit": "Кубит", "Qubits": "кубиты",
}

# ─── Предобработка текста ────────────────────────────────────────────────────

def preprocess_text(text: str) -> str:
    """Предобработка текста: замены, очистка, маркеры эмоций."""
    
    # 1. Замена технических терминов
    for eng, rus in TERM_DICT.items():
        # Используем граница слов \b для точности
        text = re.sub(r'\b' + re.escape(eng) + r'\b', rus, text, flags=re.IGNORECASE)
    
    # 2. Очистка: лишние пробелы
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text

def handle_special_markers(text: str) -> str:
    """Обрабатывает специальные маркеры ([ACRONYM:...], [PAUSE:...], и т.д.)."""
    
    # Замена [ACRONYM:X] на произнесение
    for marker, replacement in SPECIAL_MARKERS.items():
        if marker.startswith("[ACRONYM:"):
            text = text.replace(marker, replacement)
    
    # Паузы и перебивания убираем — Edge TTS не поддерживает SSML <break>
    text = text.replace("[PAUSE:SHORT]", "...")
    text = text.replace("[PAUSE:LONG]", ".....")
    text = text.replace("[INTERRUPTION]", "—")
    
    return text

# ─── Синтез звука ────────────────────────────────────────────────────────────

async def synthesize_speech(text: str, voice: str, output_path: Path) -> bool:
    """
    Синтезирует речь с Edge TTS и сохраняет в MP3.
    Полностью очищает текст от служебных маркеров.
    Edge TTS не поддерживает SSML — передаётся только чистый текст.
    """
    # 1. Удаляем все маркеры эмоций
    for emotion_marker in EMOTION_MARKERS:
        text = text.replace(emotion_marker, "")
    
    # 2. Удаляем любые оставшиеся [BRACKET] токены
    text = re.sub(r'\[[A-Z_:-]+\]', '', text)
    
    # 3. Предобработка (термины, пробелы)
    text = preprocess_text(text)
    
    # 4. Обработка специальных маркеров ([PAUSE], [ACRONYM], [INTERRUPTION])
    text = handle_special_markers(text)
    
    # 5. Финальная очистка
    text = re.sub(r'\s+', ' ', text).strip()
    
    if not text:
        print(f"  [SKIP] Empty text after cleaning → {output_path.name}", file=sys.stderr)
        return False
    
    try:
        print(f"  [TTS] {voice} → {output_path.name}", file=sys.stderr)
        
        communicate = edge_tts.Communicate(text, voice=voice)
        await communicate.save(str(output_path))
        
        file_size = output_path.stat().st_size / 1024
        print(f"  [✓] {file_size:.1f} KB", file=sys.stderr)
        return True
        
    except Exception as e:
        print(f"  [ERROR] Синтез не удался: {e}", file=sys.stderr)
        return False

async def process_dialogue(dialogue: List[Dict], output_dir: Path) -> None:
    """
    Процессирует диалог: синтезирует каждую реплику в MP3.
    Эмоциональные маркеры удаляются. Edge TTS не поддерживает SSML.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    tasks = []
    for idx, turn in enumerate(dialogue):
        speaker = turn.get("speaker", "host_a")
        text = turn.get("text", "")
        
        if not text:
            continue
        
        voice = VOICES[speaker]
        output_file = output_dir / f"part_{idx:03d}_{speaker}.mp3"
        
        # В синтез идёт ЧИСТЫЙ текст (без маркеров эмоций)
        tasks.append(synthesize_speech(text, voice, output_file))
    
    print(f"[TTS] Синтезирую {len(tasks)} реплик...", file=sys.stderr)
    results = await asyncio.gather(*tasks)
    
    success_count = sum(1 for r in results if r)
    print(f"\n[DONE] Синтезировано {success_count}/{len(tasks)} файлов", file=sys.stderr)

# ─── CLI ──────────────────────────────────────────────────────────────────────

def print_dialogue_preview(dialogue: List[Dict], max_lines: int = 10) -> None:
    """Выводит превью диалога в консоль."""
    print("\n" + "="*70, file=sys.stderr)
    print("ПРЕВЬЮ ДИАЛОГА:", file=sys.stderr)
    print("="*70, file=sys.stderr)
    
    for idx, turn in enumerate(dialogue[:max_lines]):
        speaker = turn.get("speaker", "?").upper()
        text = turn.get("text", "")[:80]
        emotion = turn.get("emotion", "")
        
        emotion_str = f" {emotion}" if emotion else ""
        print(f"{idx:2}. [{speaker}]{emotion_str}: {text}...", file=sys.stderr)
    
    if len(dialogue) > max_lines:
        print(f"... и еще {len(dialogue) - max_lines} реплик", file=sys.stderr)
    print("="*70 + "\n", file=sys.stderr)

def main():
    parser = argparse.ArgumentParser(
        description="Генератор подкаста с диалогом между ведущими (синтез звука)"
    )
    
    parser.add_argument(
        "--script",
        type=str,
        required=True,
        help="Путь к JSON скрипту диалога"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="/tmp/podcast",
        help="Директория для MP3 файлов (default: /tmp/podcast)"
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Показать превью диалога перед синтезом"
    )
    
    args = parser.parse_args()
    
    # Загрузка диалога
    print(f"[LOAD] Загружаю скрипт: {args.script}", file=sys.stderr)
    try:
        with open(args.script, 'r', encoding='utf-8') as f:
            dialogue = json.load(f)
    except FileNotFoundError:
        print(f"[ERROR] Файл не найден: {args.script}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"[ERROR] Некорректный JSON: {e}", file=sys.stderr)
        sys.exit(1)
    
    if not dialogue:
        print("[ERROR] Диалог пуст", file=sys.stderr)
        sys.exit(1)
    
    print(f"[OK] Загружено {len(dialogue)} реплик", file=sys.stderr)
    
    # Превью
    if args.preview:
        print_dialogue_preview(dialogue)
    
    # Синтезируем звук
    output_dir = Path(args.output)
    asyncio.run(process_dialogue(dialogue, output_dir))

if __name__ == "__main__":
    main()
