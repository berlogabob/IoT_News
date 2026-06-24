"""Research pipeline modules - collector."""

from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

from podcast.infrastructure import ensure_dir, load_yaml, get_project_root
from podcast.schemas import sources_schema
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, Spinner, Text

logger = logging.getLogger('podcast.research.collector')
console = Console()

SOURCES_CONFIG_PATH = get_project_root() / "config" / "sources.yaml"


class SourceCollector:
    """Collects news from configured sources."""
    
    def __init__(self, config_path: Path = None):
        self.config_path = config_path or SOURCES_CONFIG_PATH
        self.config = load_yaml(config_path)
        self.collected_items = []
        
    def get_enabled_sources(self) -> List[Dict]:
        """Get list of enabled sources."""
        sources = self.config.get('sources', [])
        return [s for s in sources if s.get('enabled', False)]
    
    def collect_from_arxiv(self, date: str, topics: List[str] = None) -> List[Dict]:
        """Placeholder - implement actual ArXiv collection."""
        logger.info("ArXiv collection placeholder")
        return []
    
    def collect_from_rss(self, feeds: List[str], date: str) -> List[Dict]:
        """Placeholder - implement RSS feed collection."""
        logger.info("RSS collection placeholder")
        return []
    
    def collect_from_web(self, url: str, date: str) -> Optional[Dict]:
        """Placeholder - implement web scraping."""
        logger.info("Web scraping placeholder")
        return None
    
    def run_collection(self, date: str, topics: List[str] = None) -> List[Dict]:
        """Run full collection process."""
        sources = self.get_enabled_sources()
        
        collected = []
        console.print(f"\n[bold]Collecting sources for {date}[/bold]")
        
        for source in sources:
            source_id = source['id']
            source_type = source['type']
            
            console.print(f"  Collecting from: {source_id}")
            
            try:
                if source_type == 'arxiv':
                    items = self.collect_from_arxiv(date, topics)
                elif source_type == 'rss':
                    items = self.collect_from_rss(source.get('feeds', []), date)
                elif source_type == 'web_or_api':
                    pass
                else:
                    logger.warning(f"Unknown source type: {source_type}")
                    continue
                
                collected.extend(items)
                
            except Exception as e:
                logger.error(f"Collection failed for {source_id}: {e}")
                continue
        
        self.collected_items = collected
        
        return collected
    
    def save_results(self, output_dir: Path, date: str, version: str) -> None:
        """Save collected data."""
        ensure_dir(output_dir, strict=False)
        
        if self.collected_items:
            sources_data = {
                "news_date": date,
                "items": self.collected_items
            }
            sources_file = output_dir / "sources.json"
            
            try:
                sources_file.write_text(
                    sources_schema.dumps_json(sources_data, indent=2, ensure_ascii=False)
                )
                logger.info(f"Saved {len(self.collected_items)} items to sources.json")
            except Exception as e:
                raise Exception(f"Failed to save sources: {e}")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.save_results(get_project_root() / "data" / "runs" / f"{date}/", date, "v1")
