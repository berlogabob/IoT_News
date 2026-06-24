"""Research pipeline modules."""

from pathlib import Path
import json
import logging
from typing import Dict, List, Optional
from datetime import datetime

logger = logging.getLogger('podcast.research')


def create_stage_folders(date: str, version: str) -> None:
    """Create stage directories for a run."""
    from podcast.cli import RUNS_DIR
    
    run_dir = RUNS_DIR / date / version
    
    # Create directories
    research_dir = run_dir / "research"
    editorial_dir = run_dir / "editorial"
    audio_dir = run_dir / "audio"
    archive_dir = run_dir / "archive"
    
    research_dir.mkdir(exist_ok=True)
    editorial_dir.mkdir(exist_ok=True)
    audio_dir.mkdir(exist_ok=True)
    archive_dir.mkdir(exist_ok=True)
    
    logger.info(f"Created stage folders for {date}/{version}")


def save_sources(date: str, version: str, sources_data: Dict) -> None:
    """Save collected sources."""
    from podcast.cli import RUNS_DIR
    
    sources_file = RUNS_DIR / date / version / "research" / "sources.json"
    sources_file.write_text(
        json.dumps(sources_data, indent=2, ensure_ascii=False)
    )
    logger.info(f"Saved {len(sources_data.get('items', []))} sources")


def load_sources(date: str, version: str) -> Dict:
    """Load collected sources."""
    sources_file = RUNS_DIR / date / version / "research" / "sources.json"
    
    if not sources_file.exists():
        raise FileNotFoundError(f"sources.json not found for {date}/{version}")
    
    return json.loads(sources_file.read_text(encoding='utf-8'))


def extract_text(url: str, source_type: str) -> Dict:
    """Extract text from a URL."""
    # TODO: Implement actual extraction with trafilatura/beautifulsoup
    raise NotImplementedError("Article extraction not yet implemented")


def save_extracted_article(source_id: str, url: str, text: str, word_count: int) -> None:
    """Save extracted article."""
    from podcast.cli import RUNS_DIR
    
    output_dir = RUNS_DIR / date / version / "research" / "articles"
    output_dir.mkdir(exist_ok=True)
    
    article_id = f"{source_id}_{url.replace(' ', '_').replace('http://', '')[:20]}"
    article_file = output_dir / f"{article_id}.json"
    
    article_data = {
        "source_id": source_id,
        "url": url,
        "title": source_id,  # TODO: use actual title
        "published_at": None,
        "extraction": {
            "status": "success",
            "method": "trafilatura",
            "text": text,
            "word_count": word_count,
            "language": "ru"
        }
    }
    
    article_file.write_text(
        json.dumps(article_data, indent=2, ensure_ascii=False)
    )


def rank_news(items: List[Dict], topics: List[str]) -> List[Dict]:
    """Rank news by relevance and novelty."""
    # TODO: Implement ranking logic
    return items


def create_summaries(url: str, text: str, source_id: str) -> Dict:
    """Create Russian summary."""
    # TODO: Implement LLM-based summarization
    raise NotImplementedError("Summarization not yet implemented")
