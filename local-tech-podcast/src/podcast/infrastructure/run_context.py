"""Run context and version management."""

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, TYPE_CHECKING
from dataclasses import dataclass, field, asdict

from podcast.infrastructure import ensure_dir, load_json, save_json, PathError


if TYPE_CHECKING:
    pass


@dataclass
class RunContext:
    """Context for a single run."""
    
    news_date: str  # YYYY-MM-DD
    version: str
    episode_id: str
    status: str = "initialized"
    completed_stages: List[str] = field(default_factory=list)
    failed_stage: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    tts_provider: Optional[str] = None
    tts_model: Optional[str] = None
    config_hash: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {k: v for k, v in asdict(self).items() if v is not None}
    
    @classmethod
    def from_dict(cls, data: dict) -> "RunContext":
        """Create from dictionary."""
        if "news_date" not in data or "version" not in data:
            raise PathError("RunContext requires 'news_date' and 'version'")
        
        return cls(
            news_date=data.get("news_date", ""),
            version=data.get("version", ""),
            episode_id=data.get("episode_id", ""),
            status=data.get("status", "initialized"),
            completed_stages=data.get("completed_stages", []),
            failed_stage=data.get("failed_stage"),
            started_at=data.get("started_at"),
            finished_at=data.get("finished_at"),
            tts_provider=data.get("tts_provider"),
            tts_model=data.get("tts_model"),
            config_hash=data.get("config_hash"),
        )


def get_run_directory(news_date: str, version: str) -> Path:
    """Get the run directory path."""
    from podcast.infrastructure import get_project_root
    return get_project_root() / "data" / "runs" / news_date / version


def get_or_create_run_context(news_date: str, version: str) -> RunContext:
    """Get or create a RunContext for a run."""
    run_dir = get_run_directory(news_date, version)
    run_file = run_dir / "run.json"
    
    # Check if run exists
    if run_file.exists():
        data = load_json(run_file)
        return RunContext.from_dict(data)
    
    # Create new run
    episode_id = f"{news_date}--{version}"
    context = RunContext(
        news_date=news_date,
        version=version,
        episode_id=episode_id,
        status="initialized",
        completed_stages=["init"],
        started_at=datetime.now().isoformat(),
    )
    
    context.to_dict()
    
    return context


def get_all_runs() -> List[Dict]:
    """Get all completed runs."""
    from podcast.infrastructure import get_project_root
    
    runs_dir = get_project_root() / "data" / "runs"
    all_runs = []
    
    if not runs_dir.exists():
        return all_runs
    
    for run_dir in runs_dir.iterdir():
        if run_dir.is_dir():
            run_file = run_dir / "run.json"
            if run_file.exists():
                all_runs.append({
                    "date": run_dir.name,
                    "version": run_dir.name.split("_")[-1],
                    "status": load_json(run_file).get("status"),
                })
    
    return all_runs


def list_runs_for_date(news_date: str) -> List[Dict]:
    """List all runs for a specific date."""
    from podcast.infrastructure import get_project_root
    
    runs_dir = get_project_root() / "data" / "runs" / news_date
    all_runs = []
    
    if not runs_dir.exists():
        return all_runs
    
    for run_dir in runs_dir.iterdir():
        if run_dir.is_dir():
            run_file = run_dir / "run.json"
            if run_file.exists():
                run_data = load_json(run_file)
                all_runs.append({
                    "version": run_dir.name.split("_")[-1],
                    "status": run_data.get("status"),
                    "completed_stages": run_data.get("completed_stages", []),
                })
    
    return all_runs


def get_stages() -> List[str]:
    """Get all valid stages."""
    return [
        "init", "collect", "extract", "rank", "summarize", "verify",
        "plan", "script", "validate-script", "tts", "assemble", "master", "archive"
    ]
