# IoT News Project Structure Refactoring

## Overview
This document outlines the refactored architecture for the IoT News daily digest pipeline. The project is now divided into smaller, focused modules with clear error handling and traceable paths.

## Module Breakdown

### 1. Data Collection Module (`news_collector.py`)
**Purpose**: Fetch and clean news from RSS feeds
- `src/news_collector/sources.py` - Define RSS sources and configurations
- `src/news_collector/fetcher.py` - Handle HTTP requests, rate limiting, retries
- `src/news_collector/cleaner.py` - Remove HTML tags, normalize content
- `src/errors/network_errors.py` - Network-specific error handling

### 2. Content Processing Module (`content_processor.py`)
**Purpose**: Enrich raw articles with context and generate structured dialogue
- `src/content_processor/enricher.py` - Apply domain-specific knowledge enhancement
- `src/content_processor/dialog_generator.py` - Create conversational scripts without LLM dependency
- `src/errors/content_errors.py` - Content processing errors

### 3. Audio Synthesis Module (`audio_synthesizer.py`)
**Purpose**: Convert text to speech and merge audio segments
- `src/audio_synthesizer/edge_client.py` - Edge TTS API client with retries
- `src/audio_synthesizer/synthesizer.py` - Text-to-speech orchestration
- `src/audio_merger/merger.py` - Combine MP3 segments with fallback logic

### 4. Pipeline Controller (`main_controller.py`)
**Purpose**: Orchestrate the entire workflow, manage errors and recovery
- `src/main_controller/pipeline.py` - Main orchestration flow
- `src/state_tracker/progress_tracker.py` - Monitor pipeline progress
- `src/state_tracker/persistence.py` - Save states between executions

## Error Handling Design

### Error Categories
1. **Network Errors** (Timeouts, rate limits, connection failures)
2. **Content Validation** (Missing fields, corrupted data)
3. **Audio Processing** (Synthesis failures, file corruption)
4. **System Resources** (Disk space, memory pressure)

### Fallback Strategies
- **Data Collection**: Retry mechanisms with exponential backoff<br>
- **Content Generation**: Rule-based fallbacks when AI/LLM unavailable<br>- **Audio Synthesis**: Text-to-speech fallbacks for unsupported regions<br>
- **Pipeline Recovery**: Checkpoint restoration on failure

## File Structure Summary
```
src/
├── news_collector/           # News gathering and cleaning
│   ├── sources.py
│   ├── fetcher.py           
│   └── cleaner.py
├── content_processor/        # Content enhancement and dialogue generation
│   ├── enricher.py
│   └── dialog_generator.py
├── audio_synthesizer/         # Text-to-speech capabilities
│   └── edge_client.py
├── audio_merger/              # Audio file merging
│   └── merger.py
├── main_controller/           # Overall workflow control
│   └── pipeline.py
├── errors/                    # Error handling utilities
│   ├── network_errors.py     
│   ├── content_errors.py
│   └── resource_errors.py
└── state_tracker/             # State management and recovery
    ├── progress_tracker.py
    └── persistence.py
```

## Key Improvements
- **Small, focused files** - Each module < 100 lines
- **Clear responsibilities** - No mixed concerns
- **Traceable dependencies** - Import graph shows clear flow
- **Comprehensive error handling** - Designed for production reliability
- **Configurable integration points** - Easy to swap implementations