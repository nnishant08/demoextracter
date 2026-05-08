"""Video ingestion: download, extract keyframes, and extract audio."""

import json
import re
import shutil
import subprocess
from pathlib import Path


def check_dependencies():
    """Verify ffmpeg and yt-dlp are available."""
    missing = []
    if not shutil.which("ffmpeg"):
        missing.append("ffmpeg")
    if not shutil.which("yt-dlp"):
        missing.append("yt-dlp")
    if missing:
        raise RuntimeError(
            f"Missing required tools: {', '.join(missing)}. "
            "Install them before running the pipeline."
        )


def download_video(url: str, output_dir: Path) -> Path:
    """Download video using yt-dlp. Returns path to downloaded file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "video.mp4"

    if output_path.exists():
        print(f"  Video already downloaded: {output_path}")
        return output_path

    cmd = [
        "yt-dlp",
        "-f", "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
        "--merge-output-format", "mp4",
        "-o", str(output_path),
        url,
    ]
    print(f"  Downloading video from {url}...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp failed:\n{result.stderr}")

    if not output_path.exists():
        # yt-dlp may have added an extension — find the file
        candidates = list(output_dir.glob("video.*"))
        if candidates:
            return candidates[0]
        raise RuntimeError("Download completed but video file not found.")

    return output_path


def get_video_duration(video_path: Path) -> float:
    """Get video duration in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed:\n{result.stderr}")
    return float(result.stdout.strip())


def extract_frames_scene_detect(
    video_path: Path,
    frames_dir: Path,
    threshold: float = 0.3,
) -> list[dict]:
    """Extract keyframes at scene changes. Returns list of {path, timestamp}."""
    frames_dir.mkdir(parents=True, exist_ok=True)

    # Clear existing frames
    for f in frames_dir.glob("frame_*.png"):
        f.unlink()

    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vf", f"select='gt(scene,{threshold})',showinfo",
        "-vsync", "vfr",
        "-frame_pts", "true",
        str(frames_dir / "frame_%04d.png"),
    ]
    print(f"  Extracting keyframes (scene threshold={threshold})...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    # Parse timestamps from ffmpeg showinfo output
    timestamps = []
    for line in result.stderr.split("\n"):
        match = re.search(r"pts_time:(\d+\.?\d*)", line)
        if match:
            timestamps.append(float(match.group(1)))

    # Build frame list
    frame_files = sorted(frames_dir.glob("frame_*.png"))
    frames = []
    for i, frame_path in enumerate(frame_files):
        ts = timestamps[i] if i < len(timestamps) else 0.0
        frames.append({"path": str(frame_path), "timestamp": ts})

    return frames


def extract_frames_uniform(
    video_path: Path,
    frames_dir: Path,
    fps: float = 0.2,
) -> list[dict]:
    """Extract frames at uniform intervals. Fallback when scene detection yields too few frames."""
    frames_dir.mkdir(parents=True, exist_ok=True)

    for f in frames_dir.glob("frame_*.png"):
        f.unlink()

    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vf", f"fps={fps}",
        str(frames_dir / "frame_%04d.png"),
    ]
    print(f"  Extracting frames at {fps} fps (uniform sampling)...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg frame extraction failed:\n{result.stderr}")

    frame_files = sorted(frames_dir.glob("frame_*.png"))
    interval = 1.0 / fps
    frames = []
    for i, frame_path in enumerate(frame_files):
        frames.append({"path": str(frame_path), "timestamp": i * interval})

    return frames


def extract_audio(video_path: Path, output_dir: Path) -> Path:
    """Extract audio as WAV for transcription."""
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_path = output_dir / "audio.wav"

    if audio_path.exists():
        print(f"  Audio already extracted: {audio_path}")
        return audio_path

    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le",
        "-ar", "16000", "-ac", "1",
        str(audio_path),
    ]
    print("  Extracting audio track...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg audio extraction failed:\n{result.stderr}")

    return audio_path


def get_video_metadata(url: str) -> dict:
    """Fetch video metadata (title, duration, etc.) using yt-dlp."""
    cmd = [
        "yt-dlp", "--dump-json", "--no-download", url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        return {"title": "Unknown", "duration": 0, "url": url}

    data = json.loads(result.stdout)
    return {
        "title": data.get("title", "Unknown"),
        "duration": data.get("duration", 0),
        "url": url,
        "uploader": data.get("uploader", "Unknown"),
        "upload_date": data.get("upload_date", "Unknown"),
    }


def ingest(
    url: str | None,
    file_path: str | None,
    tmp_dir: Path,
    config: dict,
) -> dict:
    """
    Full ingestion pipeline. Returns dict with:
      - video_path, audio_path, frames (list of {path, timestamp}), metadata
    """
    check_dependencies()

    frames_dir = tmp_dir / "frames"
    extraction_cfg = config.get("extraction", {})
    threshold = extraction_cfg.get("scene_detection_threshold", 0.3)
    fallback_fps = extraction_cfg.get("fallback_fps", 0.2)
    max_frames = extraction_cfg.get("max_frames", 60)
    target_min = extraction_cfg.get("target_scenes_min", 8)

    # Step 1: Get video file
    if url:
        metadata = get_video_metadata(url)
        video_path = download_video(url, tmp_dir)
    elif file_path:
        video_path = Path(file_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {file_path}")
        metadata = {
            "title": video_path.stem,
            "duration": get_video_duration(video_path),
            "url": str(video_path),
        }
    else:
        raise ValueError("Either url or file_path must be provided.")

    # Warn about long videos
    duration = metadata.get("duration", 0)
    if duration > 1800:
        print(f"  WARNING: Video is {duration/60:.0f} minutes long. "
              "This may incur significant API costs.")

    # Step 2: Extract frames
    frames = extract_frames_scene_detect(video_path, frames_dir, threshold)
    print(f"  Scene detection yielded {len(frames)} frames.")

    # Fallback if too few frames
    if len(frames) < target_min and duration > 60:
        print(f"  Too few frames ({len(frames)} < {target_min}), "
              "falling back to uniform sampling...")
        frames = extract_frames_uniform(video_path, frames_dir, fallback_fps)
        print(f"  Uniform sampling yielded {len(frames)} frames.")

    # If too many frames, increase threshold and retry
    if len(frames) > max_frames:
        higher_threshold = min(threshold + 0.2, 0.6)
        print(f"  Too many frames ({len(frames)} > {max_frames}), "
              f"retrying with threshold={higher_threshold}...")
        frames = extract_frames_scene_detect(video_path, frames_dir, higher_threshold)
        print(f"  Re-extraction yielded {len(frames)} frames.")

    # Hard cap
    if len(frames) > max_frames:
        print(f"  Capping at {max_frames} frames.")
        step = len(frames) / max_frames
        frames = [frames[int(i * step)] for i in range(max_frames)]

    # Step 3: Extract audio
    audio_path = extract_audio(video_path, tmp_dir)

    return {
        "video_path": str(video_path),
        "audio_path": str(audio_path),
        "frames": frames,
        "metadata": metadata,
    }
