"""Podcast infrastructure module with base functions."""

import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime, timezone

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, Spinner, Text

logger = logging.getLogger('podcast.infrastructure')
console = Console()

# ============================================================================
# Run context and state management
# ============================================================================

def get_run_directory(date: str, version: str) -> Path:
    """Get the directory path for a specific run date and version."""
    runs_dir = get_project_root() / "data" / "runs" / date
    ensure_dir(runs_dir, strict=False)
    return runs_dir / version

def get_project_root() -> Path:
    """Get the root directory of the project."""
    return Path(__file__).parent.parent.parent

def get_source_config(path: Path = None) -> Dict:
    """Load sources configuration."""
    config_path = path or get_project_root() / "config" / "sources.yaml"
    return load_yaml(config_path)

def get_topic_config(path: Path = None) -> Dict:
    """Load topics configuration."""
    config_path = path or get_project_root() / "config" / "topics.yaml"
    return load_yaml(config_path)

def get_character_config(path: Path = None) -> Dict:
    """Load characters configuration."""
    config_path = path or get_project_root() / "config" / "characters.yaml"
    return load_yaml(config_path)

def get_llm_config(path: Path = None) -> Dict:
    """Load LLM configuration."""
    config_path = path or get_project_root() / "config" / "llm.yaml"
    return load_yaml(config_path)

def get_tts_config(path: Path = None) -> Dict:
    """Load TTS configuration."""
    config_path = path or get_project_root() / "config" / "audio.yaml"
    return load_yaml(config_path)

# ============================================================================
# State management
# ============================================================================

class RunContext:
    """Context for managing a podcast episode run."""
    
    def __init__(
        self,
        news_date: str,
        version: str,
        tts_provider: str = "qwen"
    ):
        self.news_date = news_date
        self.version = version
        self.tts_provider = tts_provider
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.status = "init"  # init, collect, extract, rank, summarize, verify, plan, script, validate, tts, archive
        self.completed_stages = []
        self.failed_stages = []
        
    def to_dict(self) -> Dict:
        """Convert context to dictionary."""
        return {
            "run_id": f"{self.news_date}--{self.version}",
            "news_date": self.news_date,
            "version": self.version,
            "status": self.status,
            "completed_stages": self.completed_stages,
            "failed_stages": self.failed_stages,
            "tts_provider": self.tts_provider,
            "created_at": self.created_at,
            "tts_model": self.tts_provider
        }

# ============================================================================
# File utilities
# ============================================================================

def ensure_dir(path: Path, strict: bool = False) -> Path:
    """Ensure directory exists, creating if needed."""
    from pathlib import Path
    path = Path(path)
    
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created directory: {path}")
    
    return path

def save_json(
    path: Path,
    data: Dict,
    indent: int = 2,
    ensure_ascii: bool = False
) -> Path:
    """Save data to JSON file."""
    ensure_dir(path, strict=False)
    path.write_text(
        json.dumps(
            data,
            indent=indent,
            ensure_ascii=ensure_ascii,
            sort_keys=False
        )
    )
    return path

def load_json(path: Path) -> Dict:
    """Load JSON data from file."""
    from jsonschema import validate as json_validate
    from podcast.schemas.models import SourcesDocumentModel
    
    data = json.loads(path.read_text(encoding='utf-8'))
    
    if isinstance(data, dict) and 'items' in data:
        # Use schema validation
        model = SourcesDocumentModel(**data)
    else:
        # Generic validation
        try:
            json_validate(data, AnySchema)
        except Exception as e:
            logger.warning(f"JSON validation failed: {e}")
    
    return data

# ============================================================================
# Progress decorators
# ============================================================================

def progress_decorator(func):
    """Decorator for async progress tracking."""
    def inner(*args, **kwargs):
        console.print(f"\n[bold]Running: {func.__name__}[/bold]")
        
        with Progress(
            Spinner(),
            Text("[progress.percentage]{task.percentage}:%"),
            Text("[progress.bar]{task.description}")
        ) as progress:
            task = progress.add_task("Processing...", total=None)
            
            result = func(*args, **kwargs)
            progress.update(task, completed=1)
            
            return result
    
    return inner
