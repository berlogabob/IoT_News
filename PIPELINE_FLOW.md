# IoT News Pipeline Flow

## Overview
This document shows the refactored data processing pipeline broken down into clear, traceable steps with error handling at each stage.

## Processing Stages

### Stage 1: Data Collection (`src/news_collector.py`)
**Responsibility**: Gather news articles from RSS feeds
```python
from src.news_collector.sources import get_rss_urls
from src.news_collector.fetcher import fetch_articles_from_feeds
from src.news_collector.cleaner import clean_article_content

def collect_raw_articles():
    # Fetch articles with error handling and retries
    sources = get_rss_urls()
    raw_articles = []
    for source in sources:
        try:
            articles = fetch_articles_from_feeds(source, max_entries=20)
            raw_articles.extend(clean_article_content(articles))
        except NetworkError as e:
            log_error(f"Failed to fetch from {source}: {e}")
            continue
    return raw_articles
```

### Stage 2: Content Processing (`src/content_processor.py`)
**Responsibility**: Enhance content quality and generate structured dialogue
```python
from src.content_processor.enricher import enrich_article_with_context
from src.content_processor.validator import validate_content_quality
from src.content_processor.dialog_generator import create_dialog_script

def process_and_generate(raw_articles):
    # Step 1: Content enrichment
    enriched = []
    for article in raw_articles:
        try:
            validated_article = validate_content_quality(article)
            enriched_article = enrich_article_with_context(validated_article)
            enriched.append(enriched_article)
        except (ValidationError, EnrichmentError) as e:
            log_error(f"Failed to process article: {e}")
            continue
    
    # Step 2: Dialogue generation
    try:
        script = create_dialog_script(enriched)
        return script.save_to_file("generated_dialogue.json")
    except GenerationError as e:
        raise PipelineError("Failed to generate dialogue script", cause=e)
```

### Stage 3: Audio Production (`src/audio_producer.py`)
**Responsibility**: Convert text-based scripts to audio with error recovery
```python
from src.audio_producer.dialog_reader import load_dialog_script
from src.audio_producer.edge_client import EdgeTTSClient
from src.audio_merger.merger import merge_audio_files

def produce_podcast(script_path="generated_dialogue.json"):
    # Step 1: Load and validate dialogue
    try:
        dialogue = load_dialog_script(script_path)
    except FileNotFoundError as e:
        raise PipelineError("Dialogue script not found", cause=e)
    
    # Step 2: Generate audio segments with error handling
    client = EdgeTTSClient()
    output_dir = "output/audio_segments"
    
    try:
        client.ensure_output_directory(output_dir)
        for idx, line in enumerate(dialogue.lines):
            try:
                audio_path = f"{output_dir}/segment_{idx:03d}.mp3"
                client.synthesize_text(line.text, audio_path, voice=line.voice)
            except TTSGenerationError as e:
                log_error(f"Failed to synthesize segment {idx}: {e}")
                continue
    
    # Step 3: Merge completed segments
    try:
        merged_file = merge_audio_files(output_dir, "output/podcast_final.mp3")
        return ensure_file_integrity(merged_file)
    except GenerationError as e:
        raise PipelineError("Audio merging failed", cause=e)
```

## Error Recovery Strategy

### Stage 1: Collection Errors
- **Network Timeout**: Retry with exponential backoff (max 3 retries)
- **Invalid RSS Feed**: Skip and log, continue processing other sources
- **Empty Result Set**: Use fallback news source or report "No content gathered"

### Stage 2: Processing Errors
- **Content Validation Failure**: Drop article without halting pipeline
- **Dialog Generation Error**: Use template with manual conversation structure
- **File Write Failure**: Attempt alternate location before failing

### Stage 3: Audio Errors
- **TTS Synthesis Failure**: Skip problematic segment, mark for manual replacement
- **Voice Unavailable**: Switch to backup voice configuration
- **Merge Failure**: Check disk space, attempt cleanup before retrying

## Integration Point (`src/main.py`)
```python
from src.news_collector import collect_raw_articles
from src.content_processor import process_and_generate  
from src.audio_producer import produce_podcast

def main_pipeline():
    """Main execution flow with comprehensive error handling"""
    try:
        print("Stage 1: Collecting news articles...")
        raw_articles = collect_raw_articles()
        if not raw_articles:
            raise PipelineError("No articles collected from any source")
            
        print("Stage 2: Processing content and generating dialogue...")
        script_path = process_and_generate(raw_articles)
        
        print("Stage 3: Producing audio podcast...")
        output_file = produce_podcast(script_path)
        
        print("✓ Pipeline completed successfully!")
        return output_file
        
    except (PipelineError, NetworkError, FileNotFoundError) as e:
        log_error(f"Pipeline failed: {e}")
        send_alert_to_support(f"Podcast generation interrupted: {e}")
        cleanup_temp_files()
        return None
    except Exception as e:
        log_unexpected_error(e)
```

## Traceable Path Summary
1. **Raw Article Flow**: `RSS URLs` → `HTTP Requests` → `HTML Parsing` → `Cleaned Articles`
2. **Enrichment Flow**: `Article Objects` → `Quality Validation` → `Context Enrichment` → `Dialogue Script`
3. **Audio Flow**: `Text Scripts` → `Edge TTS API Calls` → `MP3 Segments` → `Merged Audio File`

## Key Improvements
- **Granular error handling** at each stage
- **Clear failure recovery** mechanisms
- **Traceable execution paths**
- **Configurable fallbacks**
- **Isolated module dependencies**