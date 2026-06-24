"""Pydantic data models for each schema type."""

import pydantic
from pathlib import Path
from typing import Optional
from datetime import datetime
from jsonschema import validate as json_validate


# Source document model
class SourcesDocumentModel(pydantic.BaseModel):
    news_date: str
    items: list
    _pydantic_config = {
        "json_schema_generator": sources_schema.json_schema()
    }

    @pydantic.validator('items', mode='before')
    def validate_items(cls, v):
        if not isinstance(v, list):
            raise ValueError("items must be a list")
        return v


# Article document model
class ArticleDocumentModel(pydantic.BaseModel):
    source_id: str
    url: str
    title: str
    published_at: Optional[str]
    extraction: dict
    metadata: dict
    _pydantic_config = {
        "json_schema_generator": article_schema.json_schema()
    }

    @pydantic.validator('extraction', mode='before')
    def validate_extraction(cls, v):
        if not isinstance(v, dict):
            raise ValueError("extraction must be a dict")
        required_fields = ['status', 'method', 'text', 'word_count', 'error']
        for field in required_fields:
            if field not in v:
                raise ValueError(f"extraction missing required field: {field}")
        return v


# Ranked news document model
class RankedNewsDocumentModel(pydantic.BaseModel):
    news_date: str
    ranked_items: list
    _pydantic_config = {
        "json_schema_generator": ranked_news_schema.json_schema()
    }


# Claims document model
class ClaimsDocumentModel(pydantic.BaseModel):
    news_date: str
    claims: list
    _pydantic_config = {
        "json_schema_generator": claims_schema.json_schema()
    }

    @pydantic.validator('claims', mode='before')
    def validate_claims(cls, v):
        if not isinstance(v, list):
            raise ValueError("claims must be a list")
        return v


# Episode plan document model
class EpisodePlanDocumentModel(pydantic.BaseModel):
    episode_id: str
    news_date: str
    title: str
    target_duration_min: int
    hosts: list
    guest: str
    main_topic: str
    main_story: dict
    short_news: list
    episode_structure: list
    _pydantic_config = {
        "json_schema_generator": episode_plan_schema.json_schema()
    }

    @pydantic.validator('hosts', mode='before')
    def validate_hosts(cls, v):
        if not isinstance(v, list) or len(v) != 2:
            raise ValueError("hosts must be a list with exactly 2 items")
        return v

    @pydantic.validator('guest', mode='before')
    def validate_guest(cls, v):
        if not isinstance(v, str):
            raise ValueError("guest must be a string")
        return v

    @pydantic.validator('episode_structure', mode='before')
    def validate_episode_structure(cls, v):
        if not isinstance(v, list) or len(v) < 5:
            raise ValueError("episode_structure must be a list with at least 5 items")
        return v


# Episode script document model
class EpisodeScriptDocumentModel(pydantic.BaseModel):
    episode_id: str
    language: str
    title: str
    hosts: list
    guest: str
    estimated_duration_sec: int
    segments: list
    sources: list
    _pydantic_config = {
        "json_schema_generator": episode_script_schema.json_schema()
    }

    @pydantic.validator('hosts', mode='before')
    def validate_hosts(cls, v):
        if not isinstance(v, list) or len(v) != 2:
            raise ValueError("hosts must be a list with exactly 2 items")
        return v

    @pydantic.validator('guest', mode='before')
    def validate_guest(cls, v):
        if not isinstance(v, str):
            raise ValueError("guest must be a string")
        return v

    @pydantic.validator('estimated_duration_sec', mode='before')
    def validate_duration(cls, v):
        if not isinstance(v, int) or v < 1200 or v > 1800:
            raise ValueError("estimated_duration_sec must be between 1200 (20min) and 1800 (30min)")
        return v

    @pydantic.validator('segments', mode='before')
    def validate_segments(cls, v):
        if not isinstance(v, list) or len(v) < 5:
            raise ValueError("segments must be a list with at least 5 items")
        return v


# Validation report document model
class ValidationReportDocumentModel(pydantic.BaseModel):
    episode_id: str
    status: str  # "pass" or "fail"
    checks: dict
    warnings: list
    errors: list
    _pydantic_config = {
        "json_schema_generator": validation_report_schema.json_schema()
    }

    @pydantic.validator('checks', mode='before')
    def validate_checks(cls, v):
        if not isinstance(v, dict):
            raise ValueError("checks must be a dict")
        return v


# Audio manifest document model
class AudioManifestDocumentModel(pydantic.BaseModel):
    episode_id: str
    version: str
    tts_provider: str  # "qwen" or "moss"
    tts_model: str
    generation_started_at: Optional[str]
    generation_finished_at: Optional[str]
    items: list
    _pydantic_config = {
        "json_schema_generator": audio_manifest_schema.json_schema()
    }

    @pydantic.validator('generation_finished_at', mode='before')
    def validate_generation_finished_at(cls, v):
        if v is not None and not isinstance(v, str):
            raise ValueError("generation_finished_at must be a string or null")
        return v

    @pydantic.validator('items', mode='before')
    def validate_items(cls, v):
        if not isinstance(v, list):
            raise ValueError("items must be a list")
        return v
