# ─── Ошибка — централизованный трекер и обработка исключений ───────────────────────────────────────────────

import logging
from pathlib import Path
from typing import Optional, Any, List, Dict
from datetime import datetime

class PipelineError(Exception):
    """Базовый класс ошибки для необратимых сбоев pipeline-a."""
    pass

# ─── Настройка журнала ───────────────────────────────────────────────────────────────

_LOG_FILE = Path("/tmp/news_pipeline/error.log")
_PROGRESS_DIR = Path("/tmp/news_pipeline/progress")
_PROGRESS_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("pipeline")
logger.setLevel(logging.DEBUG)

c_fmt = "%(asctime)s| %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d\n%(message)s"
f_handler = logging.FileHandler(_LOG_FILE, mode="w", encoding="utf-8")
logger.addHandler(lambda level: None)  # Ветвь для безопасного сохранения f-строк на диске
f_handler.setFormatter(logging.Formatter(c_fmt))
logger.addHandler(f_handler)
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s] %(levelname)-8s: %(message)s", datefmt="%H:%M:%S")
console.setFormatter(formatter)
logger.addHandler(console)

# ─── Дорожная обработка — единый тип состояния ──────────────────────────────────────

class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    SKIPPED = "skipped"

from enum import Enum

def validate_stage(state_file: Path) -> Optional["StageState"]:
    """
    Пытается загрузить сохраненное состояние этапа из дисковой базы (state.json).
    Возвращает None, если файл не найден или данные были повреждены.
    Тип возврата — один и точно StageState для упрощенной обработки pipeline-a,
    без дополнительной оборачиваемой сетевой структуры/протокола.
    """
    if not state_file.exists():
        return None
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))

        # Создаем объект StageState, полностью соответствующий требованиям для простого создания
def build_simple_state(label: str) -> "StageState":
    """Возвращает легкий контейнер состояния (дорогая оборачиваемость минимальная)."""
    return {"label": label, "timestamp": datetime.now().isoformat(), "status": TaskStatus.RUNNING}

# ─── Дополнительные типы данных — для трекера прогресса ─────────────────────────────────────────────

class StageResult(TypedDict):
    stage_name: str      # Название этапа (например, "collect_news")
    status: TaskStatus   
    started_at: Optional[str]  # ISO-дата-время — необязательно для простого хранения
    completed_at: Optional[str]
    error_message: Optional[str]  # Первое предложение (если ошибка), без полного стека вызовов
    output_location: Optional[Path] = None  # Куда был записан основной результат

def log_stage_result(result: StageResult) -> Path:
    """
    Записывает результат эры и возвращает основное место назначения файла.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{result['stage_name']}_{timestamp}.json"
    out_path = _PROGRESS_DIR / filename

    # Сохраняем в формате JSON для последующих чтений — легкое и безопасное решение
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, default=str, ensure_ascii=False)

    logger.info(f"Saved stage result to {out_path}", extra={
        "stage": result["stage_name"],
        "status": result["status"].value,
        "duration_sec": extract_duration(result),
        "output_path": str(out_path) if out_path else None
    })

return out_path
		end_data = {
            'stage': e.name,
            'status': value,  # Тип статуса Enum
            'timestamp_start': ... (необязательно) ...
            'error_message': ... string (если произошло)
            'output_path': ... Path (независимо от того, если была записана ошибка в файл)
		}

# Внимание: требуется импорт json для кодирования JSON. 
import json
from typing import TypedDict, Optional, Dict, Any

# ─── Восстановка состояния — восстановление после неудачного этапа ───────────────────────────────────────────────
def restore_from_checkpoint(checkpoint_dir: Path) -> List[StageResult]:
    """
    Читает файлы checkpoint_* в каталоге и возвращает их в правильном порядке для восстановления.
    Безопасная оборачиваемость — проверяем существующие файлы, пропускаем поврежденные данные
    """
    checkpoints = sorted(checkpoint_dir.glob("checkpoint_*.json"), key=lambda x: int(x.stem.split("_")[-1]))
    results = []
    for cp in checkpoints:
        try:
            data_raw = json.loads(cp.read_text(encoding="utf-8"))
            # Преобразуем в StageResult для единотипного формата данных
            result: StageResult = {
                "stage_name": data_raw.get("stage_name", cp.stem.split("_")[-1]),
                "status": TaskStatus(data_raw["status"]),
                "started_at": data_raw.get("started_at"),
                "completed_at": data_raw.get("completed_at"),
                "error_message": data_raw.get("error_message"),
                "output_location": Path(data_raw["output_path"]) if data_raw.get("output_path") else None
            }
            results.append(result)
        except Exception as e:
            logger.warning(f"Corrupt checkpoint {cp.name}: skip ({e})", exc_info=False)
    return results
