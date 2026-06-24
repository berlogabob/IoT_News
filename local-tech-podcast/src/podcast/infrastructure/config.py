"""Configuration management for the podcast pipeline."""

from pathlib import Path
from typing import Optional

from podcast.infrastructure import ensure_dir, load_yaml, save_yaml
from podcast.infrastructure import get_project_root


def get_config_dir() -> Path:
    """Get the configuration directory."""
    return get_project_root() / "config"


def load_config(path: Optional[Path] = None) -> dict:
    """
    Load configuration from a YAML file.
    
    Args:
        path: Path to YAML config file. If None, loads from default config_dir
        
    Returns:
        Configuration dictionary
    """
    config_dir = get_config_dir()
    if path is None:
        path = config_dir
    
    return load_yaml(path, strict=False)


def save_config(path: Path, data: dict) -> None:
    """
    Save configuration to a YAML file.
    
    Args:
        path: Path to save the configuration
        data: Configuration dictionary
    """
    ensure_dir(path, strict=False)
    save_yaml(path, data)


def get_tts_config() -> dict:
    """Get TTS configuration."""
    return load_yaml(get_project_root() / "config" / "audio.yaml")


def get_source_config() -> dict:
    """Get source configuration."""
    return load_yaml(get_project_root() / "config" / "sources.yaml")


def get_topic_config() -> dict:
    """Get topic configuration."""
    return load_yaml(get_project_root() / "config" / "topics.yaml")


def get_characters_config() -> dict:
    """Get characters configuration."""
    return load_yaml(get_project_root() / "config" / "characters.yaml")


def get_episode_config() -> dict:
    """Get episode configuration."""
    return load_yaml(get_project_root() / "config" / "pipeline.yaml")


def get_audio_config() -> dict:
    """Get audio configuration."""
    return load_yaml(get_project_root() / "config" / "audio.yaml")


def get_llm_config() -> dict:
    """Get LLM configuration."""
    return load_yaml(get_project_root() / "config" / "llm.yaml")
