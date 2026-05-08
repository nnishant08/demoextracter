# Demo Intelligence Extractor

A pipeline for analyzing SaaS product demo videos and producing structured product intelligence reports.

## Architecture

- `src/ingest.py` — Video download (yt-dlp), keyframe extraction (ffmpeg scene detection), audio extraction
- `src/transcribe.py` — Audio → timestamped transcript (faster-whisper)
- `src/scene_analyzer.py` — Per-scene multimodal analysis via Claude vision API
- `src/synthesizer.py` — Cross-scene synthesis into structured report via Claude
- `src/output_formatter.py` — Generate Markdown report, Mermaid diagram, YAML catalogues
- `src/main.py` — CLI entry point (Click)

## Running

```bash
# Single video
python -m src.main analyze --url "https://youtube.com/watch?v=..." --output output/

# Local file
python -m src.main analyze --file /path/to/video.mp4 --output output/

# Batch
python -m src.main batch --urls urls.txt --output output/

# Re-synthesize
python -m src.main synthesize --scenes output/raw_scenes.json --output output/
```

## Setup

```bash
# Install system deps
brew install ffmpeg yt-dlp    # macOS
# sudo apt-get install ffmpeg && pip install yt-dlp  # Linux

# Install Python deps
pip install -r requirements.txt

# Set API key
export ANTHROPIC_API_KEY="sk-..."
```

## Dependencies

ffmpeg and yt-dlp must be on PATH. Python deps in requirements.txt. Requires ANTHROPIC_API_KEY env var.

## Config

See `config.yaml` for scene detection thresholds, whisper model size, Claude model selection, and output formats.
