"""Audio transcription: convert audio to timestamped transcript segments."""

import json
from pathlib import Path


def transcribe(audio_path: Path, config: dict) -> list[dict]:
    """
    Transcribe audio file to timestamped segments.
    Returns list of {"start": float, "end": float, "text": str}.
    """
    trans_cfg = config.get("transcription", {})
    model_size = trans_cfg.get("model", "base")
    language = trans_cfg.get("language", None)

    print(f"  Transcribing audio with faster-whisper (model={model_size})...")

    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, compute_type="int8")

    transcribe_kwargs = {"word_timestamps": True}
    if language:
        transcribe_kwargs["language"] = language

    segments_gen, info = model.transcribe(str(audio_path), **transcribe_kwargs)

    if info.language:
        print(f"  Detected language: {info.language} "
              f"(probability={info.language_probability:.2f})")

    transcript_segments = []
    for segment in segments_gen:
        text = segment.text.strip()
        if text:
            transcript_segments.append({
                "start": round(segment.start, 2),
                "end": round(segment.end, 2),
                "text": text,
            })

    print(f"  Transcribed {len(transcript_segments)} segments.")

    if not transcript_segments:
        print("  WARNING: No transcript segments produced. "
              "The audio may be silent or unintelligible.")

    return transcript_segments


def save_transcript(segments: list[dict], output_path: Path):
    """Save transcript segments to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(segments, f, indent=2)
    print(f"  Transcript saved to {output_path}")


def load_transcript(path: Path) -> list[dict]:
    """Load transcript segments from JSON."""
    with open(path) as f:
        return json.load(f)


def format_transcript_text(segments: list[dict]) -> str:
    """Format transcript segments into readable text with timestamps."""
    lines = []
    for seg in segments:
        start = _format_time(seg["start"])
        end = _format_time(seg["end"])
        lines.append(f"[{start} → {end}] {seg['text']}")
    return "\n".join(lines)


def _format_time(seconds: float) -> str:
    """Format seconds into MM:SS."""
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"
