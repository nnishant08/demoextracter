"""YouTube search for demo videos using yt-dlp."""

import json
import subprocess


def search_demos(
    product: str,
    use_case: str,
    max_results: int = 10,
) -> list[dict]:
    """
    Search YouTube for product demo videos.
    Returns list of video metadata dicts.
    """
    query = f"{product} {use_case} demo"
    cmd = [
        "yt-dlp",
        "--dump-json",
        "--no-download",
        "--flat-playlist",
        f"ytsearch{max_results}:{query}",
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp search failed: {result.stderr}")

    videos = []
    for line in result.stdout.strip().split("\n"):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue

        duration = int(data.get("duration") or 0)

        # Filter to reasonable demo lengths (1–45 minutes)
        if duration < 60 or duration > 2700:
            continue

        video_id = data.get("id", "")
        videos.append({
            "title": data.get("title", "Untitled"),
            "url": data.get("url") or data.get("webpage_url") or f"https://www.youtube.com/watch?v={video_id}",
            "video_id": video_id,
            "thumbnail": data.get("thumbnail") or f"https://img.youtube.com/vi/{video_id}/mqdefault.jpg",
            "duration": duration,
            "duration_formatted": _format_duration(duration),
            "channel": data.get("channel") or data.get("uploader") or "Unknown",
            "view_count": data.get("view_count") or 0,
        })

    return videos


def _format_duration(seconds) -> str:
    seconds = int(seconds or 0)
    if seconds < 60:
        return f"{seconds}s"
    m = seconds // 60
    s = seconds % 60
    if m < 60:
        return f"{m}:{s:02d}"
    h = m // 60
    m = m % 60
    return f"{h}:{m:02d}:{s:02d}"
