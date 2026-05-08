"""CLI entry point for the Demo Intelligence Extractor."""

import json
import sys
from pathlib import Path

import click
import yaml

from .ingest import ingest
from .transcribe import transcribe, save_transcript, load_transcript
from .scene_analyzer import assemble_scenes, analyze_all_scenes
from .synthesizer import synthesize
from .output_formatter import generate_all_outputs


def load_config(config_path: str | None) -> dict:
    """Load configuration from YAML file, with defaults."""
    defaults = {
        "extraction": {
            "scene_detection_threshold": 0.3,
            "fallback_fps": 0.2,
            "max_frames": 60,
            "target_scenes_min": 8,
            "target_scenes_max": 25,
        },
        "transcription": {
            "model": "base",
            "language": None,
        },
        "analysis": {
            "model": "claude-sonnet-4-20250514",
            "synthesis_model": "claude-sonnet-4-20250514",
            "max_frames_per_scene": 3,
            "batch_scenes": 5,
        },
        "output": {
            "formats": ["markdown", "yaml", "mermaid", "json"],
        },
    }

    if config_path:
        path = Path(config_path)
        if path.exists():
            with open(path) as f:
                user_config = yaml.safe_load(f) or {}
            # Merge user config over defaults
            for key, val in user_config.items():
                if isinstance(val, dict) and key in defaults:
                    defaults[key].update(val)
                else:
                    defaults[key] = val

    return defaults


@click.group()
def cli():
    """Demo Intelligence Extractor — Analyze SaaS demo videos into structured product intelligence."""
    pass


@cli.command()
@click.option("--url", default=None, help="URL of the video to analyze (YouTube, etc.)")
@click.option("--file", "file_path", default=None, help="Path to a local video file")
@click.option("--output", "output_dir", default="output/", help="Output directory for results")
@click.option("--config", "config_path", default=None, help="Path to config.yaml")
@click.option("--skip-transcription", is_flag=True, help="Skip transcription (use existing)")
@click.option("--skip-analysis", is_flag=True, help="Skip scene analysis (use existing)")
def analyze(url, file_path, output_dir, config_path, skip_transcription, skip_analysis):
    """Analyze a demo video end-to-end."""
    if not url and not file_path:
        click.echo("Error: Provide either --url or --file.", err=True)
        sys.exit(1)

    config = load_config(config_path)
    output_path = Path(output_dir)
    tmp_dir = Path("tmp")

    print("=" * 60)
    print("DEMO INTELLIGENCE EXTRACTOR")
    print("=" * 60)

    # Step 1: Ingest
    print("\n[1/5] VIDEO INGESTION")
    ingestion = ingest(url, file_path, tmp_dir, config)
    metadata = ingestion["metadata"]
    print(f"  Title: {metadata.get('title', 'Unknown')}")
    print(f"  Duration: {metadata.get('duration', 0):.0f}s")
    print(f"  Frames extracted: {len(ingestion['frames'])}")

    # Step 2: Transcribe
    print("\n[2/5] TRANSCRIPTION")
    transcript_path = tmp_dir / "transcript.json"
    if skip_transcription and transcript_path.exists():
        print("  Skipping transcription (using existing)...")
        transcript_segments = load_transcript(transcript_path)
    else:
        transcript_segments = transcribe(Path(ingestion["audio_path"]), config)
        save_transcript(transcript_segments, transcript_path)

    if not transcript_segments:
        print("  WARNING: Empty transcript. Analysis will rely on visual content only.")

    # Step 3: Assemble scenes
    print("\n[3/5] SCENE ASSEMBLY")
    ext_cfg = config.get("extraction", {})
    scenes = assemble_scenes(
        ingestion["frames"],
        transcript_segments,
        target_min=ext_cfg.get("target_scenes_min", 8),
        target_max=ext_cfg.get("target_scenes_max", 25),
    )
    print(f"  Assembled {len(scenes)} scenes.")

    # Step 4: Per-scene analysis
    print("\n[4/5] SCENE ANALYSIS")
    raw_scenes_path = output_path / "raw_scenes.json"
    if skip_analysis and raw_scenes_path.exists():
        print("  Skipping analysis (using existing)...")
        with open(raw_scenes_path) as f:
            scene_analyses = json.load(f)
    else:
        scene_analyses = analyze_all_scenes(scenes, config)

    # Step 5: Synthesis & output
    print("\n[5/5] SYNTHESIS & OUTPUT")
    synthesis = synthesize(scene_analyses, metadata, config)
    outputs = generate_all_outputs(synthesis, scene_analyses, metadata, output_path)

    print("\n" + "=" * 60)
    print("ANALYSIS COMPLETE")
    print("=" * 60)
    print(f"\n  Report:        {outputs['report']}")
    print(f"  Workflow:      {outputs['mermaid']}")
    print(f"  Capabilities:  {outputs['capabilities']}")
    print(f"  Personas:      {outputs['personas']}")
    print(f"  Raw Scenes:    {outputs['raw_scenes']}")


@cli.command()
@click.option("--urls", required=True, help="Path to text file with one URL per line")
@click.option("--output", "output_dir", default="output/", help="Base output directory")
@click.option("--config", "config_path", default=None, help="Path to config.yaml")
def batch(urls, output_dir, config_path):
    """Analyze multiple videos from a URL list file."""
    urls_file = Path(urls)
    if not urls_file.exists():
        click.echo(f"Error: URLs file not found: {urls}", err=True)
        sys.exit(1)

    url_list = [
        line.strip() for line in urls_file.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    if not url_list:
        click.echo("Error: No URLs found in file.", err=True)
        sys.exit(1)

    print(f"Batch mode: {len(url_list)} videos to analyze.\n")

    for i, url in enumerate(url_list, 1):
        print(f"\n{'='*60}")
        print(f"VIDEO {i}/{len(url_list)}: {url}")
        print(f"{'='*60}")

        # Create per-video output directory
        video_id = f"video_{i:03d}"
        video_output = Path(output_dir) / video_id

        try:
            # Use click's invoke to run the analyze command
            ctx = click.Context(analyze)
            ctx.invoke(
                analyze,
                url=url,
                file_path=None,
                output_dir=str(video_output),
                config_path=config_path,
                skip_transcription=False,
                skip_analysis=False,
            )
        except Exception as e:
            print(f"  ERROR processing {url}: {e}")
            continue

    print(f"\nBatch complete. Results in {output_dir}/")


@cli.command(name="synthesize")
@click.option("--scenes", required=True, help="Path to raw_scenes.json from previous analysis")
@click.option("--output", "output_dir", default="output/", help="Output directory")
@click.option("--config", "config_path", default=None, help="Path to config.yaml")
@click.option("--title", default="Re-synthesized Demo", help="Video title for the report")
@click.option("--url", default="N/A", help="Original video URL")
@click.option("--duration", default=0, type=float, help="Video duration in seconds")
def synthesize_cmd(scenes, output_dir, config_path, title, url, duration):
    """Re-synthesize from existing scene analysis (skip re-extraction)."""
    scenes_path = Path(scenes)
    if not scenes_path.exists():
        click.echo(f"Error: Scenes file not found: {scenes}", err=True)
        sys.exit(1)

    config = load_config(config_path)
    output_path = Path(output_dir)

    with open(scenes_path) as f:
        scene_analyses = json.load(f)

    metadata = {"title": title, "url": url, "duration": duration}

    print(f"Re-synthesizing from {len(scene_analyses)} scenes...")
    synthesis = synthesize(scene_analyses, metadata, config)
    outputs = generate_all_outputs(synthesis, scene_analyses, metadata, output_path)

    print("\nRe-synthesis complete.")
    print(f"  Report: {outputs['report']}")


def main():
    cli()


if __name__ == "__main__":
    main()
