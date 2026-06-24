"""Article content extractor."""

import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import re

from podcast.infrastructure import ensure_dir, load_yaml
from podcast.schemas import article_schema
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, Spinner, Text

logger = logging.getLogger('podcast.research.extractor')
console = Console()


class ArticleExtractor:
    """Extracts article content from collected news."""
    
    def __init__(self):
        self.extracted_articles = []
        
    def extract_article(
        self,
        source_item: Dict,
        url: str,
        date: str
    ) -> Optional[Dict]:
        """
        Extract article content from a single source item.
        
        Extract order:
        1. structured source content
        2. RSS full content
        3. trafilatura for web pages
        4. BeautifulSoup fallback
        """
        source_id = source_item.get('source_id')
        title = source_item.get('title', 'Unknown')
        
        try:
            console.print(f"  Extracting from {title}...")
            
            # Step 1: Try structured content (if source provides it)
            if source_item.get('structured_content'):
                text = source_item['structured_content']
                if text:
                    logger.info(f"Extracted {title} from structured content")
                    return self._create_article_result(
                        source_id=source_id,
                        url=url,
                        title=title,
                        text=text,
                        method="structured_content"
                    )
            
            # Step 2: Try RSS content (if applicable)
            if source_item.get('rss_content'):
                text = source_item['rss_content']
                if text:
                    logger.info(f"Extracted {title} from RSS content")
                    return self._create_article_result(
                        source_id=source_id,
                        url=url,
                        title=title,
                        text=text,
                        method="rss_content"
                    )
            
            # Step 3: Use trafilatura for web pages
            try:
                import trafilatura
                
                text = trafilatura.extract(
                    url,
                    include_tags=["p", "div", "li", "span"],
                    embed=False,
                    clean=True,
                )
                
                if text and len(text.strip()) > 100:
                    logger.info(f"Extracted {title} using trafilatura")
                    return self._create_article_result(
                        source_id=source_id,
                        url=url,
                        title=title,
                        text=text,
                        method="trafilatura"
                    )
                    
            except ImportError:
                logger.warning("trafilatura not installed, skipping")
            
            # Step 4: BeautifulSoup fallback
            try:
                import bs4
                import httpx
                
                response = httpx.get(url, timeout=30)
                if response.status_code == 200:
                    soup = bs4.BeautifulSoup(response.text, 'html.parser')
                    
                    # Extract main article content
                    text_elements = soup.find_all(['p', 'div'], class_=re.compile(r'content|article|main'), recursive=True)
                    if text_elements:
                        text = ''.join([e.get_text(strip=True) for e in text_elements])
                        if text and len(text.strip()) > 100:
                            logger.info(f"Extracted {title} using BeautifulSoup")
                            return self._create_article_result(
                                source_id=source_id,
                                url=url,
                                title=title,
                                text=text,
                                method="beautifysoup"
                            )
                            
            except Exception as e:
                logger.warning(f"BeautifulSoup fallback failed: {e}")
            
            # Extraction failed
            return None
            
        except Exception as e:
            logger.error(f"Extraction error for {title}: {e}")
            return None
    
    def _create_article_result(
        self,
        source_id: str,
        url: str,
        title: str,
        text: str,
        method: str
    ) -> Dict:
        """Create article result dictionary."""
        return {
            "source_id": source_id,
            "url": url,
            "title": title,
            "published_at": source_item.get('published_at'),
            "extraction": {
                "status": "success",
                "method": method,
                "text": text,
                "word_count": len(text.split()),
                "language": None  # Will be detected by TTS model
            },
            "metadata": {
                "discovered_at": datetime.now().isoformat(),
                "original_url": url,
                "title_snippet": title[:100]
            }
        }
    
    def batch_extract(
        self,
        sources: List[Dict],
        output_dir: Path,
        date: str,
        version: str
    ) -> List[Dict]:
        """Extract articles from all collected sources."""
        logger.info(f"Extracting articles from {len(sources)} sources")
        
        for source_item in sources:
            url = source_item.get('url')
            if url:
                result = self.extract_article(source_item, url, date)
                if result:
                    self.extracted_articles.append(result)
        
        # Save individual article JSON files
        ensure_dir(output_dir, strict=False)
        
        articles_dir = output_dir / "articles"
        for article in self.extracted_articles:
            article_file = articles_dir / f"{article['source_id']}.json"
            article_file.write_text(
                article_schema.dumps_json(article, indent=2, ensure_ascii=False)
            )
        
        logger.info(f"Extracted {len(self.extracted_articles)} articles")
        
        return self.extracted_articles
