"""Logging configuration for the podcast pipeline."""

import sys
import logging
from pathlib import Path
from typing import Optional

# Add parent directory for imports
_parent_path = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_parent_path))


class Logger:
    """Simple logger wrapper."""
    
    def __init__(self, name: str = "pipeline"):
        self.name = name
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)
    
    def info(self, msg: str, **kwargs):
        """Log info message."""
        self.logger.info(f"[{self.name}] {msg}", **kwargs)
    
    def success(self, msg: str, **kwargs):
        """Log success message."""
        self.logger.info(f"[{self.name}] ✓ {msg}", **kwargs)
    
    def error(self, msg: str, **kwargs):
        """Log error message."""
        self.logger.error(f"[{self.name}] ✗ {msg}", **kwargs)
    
    def warn(self, msg: str, **kwargs):
        """Log warning message."""
        self.logger.warning(f"[{self.name}] ⚠ {msg}", **kwargs)


class StagedLogger(Logger):
    """Logger for individual pipeline stages."""
    
    def __init__(self, stage_id: str, name: str = None):
        self.stage_id = stage_id
        super().__init__(name or stage_id)
    
    def debug(self, msg: str, **kwargs):
        """Log debug message."""
        self.logger.debug(f"[{self.stage_id}] {msg}", **kwargs)
    
    def start(self):
        """Mark stage start."""
        self.info(f"Starting stage: {self.stage_id}")
    
    def end(self):
        """Mark stage end."""
        self.info(f"Completed stage: {self.stage_id}")


def setup_logging(
    log_file: Optional[Path] = None,
    level: int = logging.INFO,
    console: bool = True,
    file: bool = False
) -> Logger:
    """
    Setup logging configuration.
    
    Args:
        log_file: Path to log file (optional)
        level: Log level
        console: Enable console logging
        file: Enable file logging
    
    Returns:
        Logger instance
    """
    logger = logging.getLogger('podcast.pipeline')
    logger.setLevel(level)
    
    # Clear existing handlers
    logger.handlers = []
    
    # Console handler
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    # File handler
    if file and log_file:
        # Ensure parent directory exists
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        file_handler.setFormatter(console_formatter)
        logger.addHandler(file_handler)
    
    return Logger("pipeline")


def initialize_pipeline_logger() -> Logger:
    """Initialize the main pipeline logger."""
    return setup_logging()


# Default logger instance
default_logger = setup_logging()
