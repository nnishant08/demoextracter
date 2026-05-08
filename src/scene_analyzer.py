"""Per-scene multimodal analysis using Claude vision API."""

import base64
import json
from pathlib import Path

import anthropic


SCENE_ANALYSIS_PROMPT = """You are analyzing a single scene from a SaaS product demo video. You are given:
- One or more screenshots from this scene
- The presenter's narration during this scene
- The timestamp range

Your job is to extract precise product intelligence from what is SHOWN and SAID.

<scene_context>
Scene {scene_id} of {total_scenes}
Timestamp: {timestamp_start} → {timestamp_end}
Narration: "{transcript}"
</scene_context>

Analyze the screenshot(s) and narration together. Return a JSON object with:

{{
  "screen_identified": "Name of the screen/module/page shown (e.g., 'HR Agent Workspace', 'Incident List View', 'Admin Console > Integrations')",
  "product_area": "The product module or area (e.g., 'HRSD', 'ITSM', 'Platform Admin')",

  "persona": {{
    "role": "The role of the person performing the action (infer from narration + UI context)",
    "goal": "What this persona is trying to accomplish in this scene"
  }},

  "action_performed": "Specific action being demonstrated (e.g., 'Creating a new case from the employee portal', 'Configuring an approval workflow')",

  "capabilities_demonstrated": [
    {{
      "name": "Short capability name",
      "description": "What the product can do, based on what was shown",
      "evidence_type": "shown | narrated_only | both",
      "detail": "Specific details observed (field names, options, behaviors)"
    }}
  ],

  "navigation_from": "Previous screen/state if discernible, else null",
  "navigation_to": "Where the demo navigates next if shown, else null",

  "integrations_observed": [
    {{
      "system": "Name of external system",
      "type": "Type of integration (notification, data sync, SSO, API, etc.)",
      "context": "How it appeared in the demo"
    }}
  ],

  "data_elements": ["Key data fields, entities, or records visible on screen"],

  "ui_patterns": ["Notable UI patterns: drag-and-drop, inline editing, modal dialogs, dashboards, etc."],

  "confidence": "high | medium | low — how clearly could you identify what's happening"
}}

RULES:
- Only report what you can SEE in the screenshot or HEAR in the narration. Do not hallucinate features.
- Distinguish between "shown" (visible on screen) vs "narrated_only" (presenter claims it but it's not visible).
- If the screenshot is a loading screen, transition, or non-informative, return minimal data and mark confidence as "low".
- Be specific about UI elements — "three-column workspace with left nav, center list, and right detail pane" is better than "a workspace".
- Identify the persona from cues like: narration ("as a manager…"), UI role indicators, workspace context.

Return ONLY the JSON object. No markdown formatting, no code fences."""


def _encode_image(image_path: str) -> str:
    """Read an image file and return base64-encoded string."""
    with open(image_path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")


def _get_media_type(path: str) -> str:
    """Determine media type from file extension."""
    ext = Path(path).suffix.lower()
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(ext, "image/png")


def assemble_scenes(
    frames: list[dict],
    transcript_segments: list[dict],
    target_min: int = 8,
    target_max: int = 25,
) -> list[dict]:
    """
    Pair frames with transcript segments to create scenes.

    Each scene has:
      - scene_id (1-indexed)
      - timestamp_start, timestamp_end
      - frames: list of frame paths
      - transcript: combined narration text
    """
    if not frames:
        return []

    # Sort frames by timestamp
    frames = sorted(frames, key=lambda f: f["timestamp"])

    # Build initial scenes — one per frame
    raw_scenes = []
    for i, frame in enumerate(frames):
        ts_start = frame["timestamp"]
        ts_end = frames[i + 1]["timestamp"] if i + 1 < len(frames) else ts_start + 30

        # Find overlapping transcript segments
        scene_text_parts = []
        for seg in transcript_segments:
            if seg["end"] > ts_start and seg["start"] < ts_end:
                scene_text_parts.append(seg["text"])

        raw_scenes.append({
            "timestamp_start": ts_start,
            "timestamp_end": ts_end,
            "frames": [frame["path"]],
            "transcript": " ".join(scene_text_parts),
        })

    # Merge scenes if we have too many
    scenes = raw_scenes
    while len(scenes) > target_max:
        # Find the pair of adjacent scenes with smallest combined duration
        best_idx = 0
        best_dur = float("inf")
        for i in range(len(scenes) - 1):
            dur = scenes[i + 1]["timestamp_end"] - scenes[i]["timestamp_start"]
            if dur < best_dur:
                best_dur = dur
                best_idx = i
        # Merge
        merged = {
            "timestamp_start": scenes[best_idx]["timestamp_start"],
            "timestamp_end": scenes[best_idx + 1]["timestamp_end"],
            "frames": scenes[best_idx]["frames"] + scenes[best_idx + 1]["frames"],
            "transcript": (scenes[best_idx]["transcript"] + " " +
                           scenes[best_idx + 1]["transcript"]).strip(),
        }
        scenes = scenes[:best_idx] + [merged] + scenes[best_idx + 2:]

    # Number scenes
    for i, scene in enumerate(scenes):
        scene["scene_id"] = i + 1

    return scenes


def analyze_scene(
    scene: dict,
    total_scenes: int,
    client: anthropic.Anthropic,
    model: str,
    max_frames: int = 3,
) -> dict:
    """Analyze a single scene using Claude's vision API."""

    # Build message content with images + prompt
    content = []

    # Add frames (up to max_frames)
    frame_paths = scene["frames"][:max_frames]
    for frame_path in frame_paths:
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": _get_media_type(frame_path),
                "data": _encode_image(frame_path),
            },
        })

    # Format timestamps
    ts_start = _format_time(scene["timestamp_start"])
    ts_end = _format_time(scene["timestamp_end"])

    # Add the analysis prompt
    prompt = SCENE_ANALYSIS_PROMPT.format(
        scene_id=scene["scene_id"],
        total_scenes=total_scenes,
        timestamp_start=ts_start,
        timestamp_end=ts_end,
        transcript=scene.get("transcript", "(no narration)"),
    )
    content.append({"type": "text", "text": prompt})

    response = client.messages.create(
        model=model,
        max_tokens=2000,
        messages=[{"role": "user", "content": content}],
    )

    # Parse JSON response
    raw_text = response.content[0].text.strip()
    # Strip any markdown code fences if present
    if raw_text.startswith("```"):
        lines = raw_text.split("\n")
        raw_text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    try:
        analysis = json.loads(raw_text)
    except json.JSONDecodeError:
        analysis = {
            "screen_identified": "Parse error",
            "raw_response": raw_text,
            "confidence": "low",
        }

    # Attach scene metadata
    analysis["scene_id"] = scene["scene_id"]
    analysis["timestamp_start"] = scene["timestamp_start"]
    analysis["timestamp_end"] = scene["timestamp_end"]

    return analysis


def analyze_all_scenes(
    scenes: list[dict],
    config: dict,
) -> list[dict]:
    """Analyze all scenes and return list of analysis results."""
    analysis_cfg = config.get("analysis", {})
    model = analysis_cfg.get("model", "claude-sonnet-4-20250514")
    max_frames = analysis_cfg.get("max_frames_per_scene", 3)

    client = anthropic.Anthropic()
    total = len(scenes)
    results = []

    for scene in scenes:
        print(f"  Analyzing scene {scene['scene_id']}/{total} "
              f"[{_format_time(scene['timestamp_start'])} → "
              f"{_format_time(scene['timestamp_end'])}]...")
        try:
            result = analyze_scene(scene, total, client, model, max_frames)
            results.append(result)
        except Exception as e:
            print(f"    ERROR analyzing scene {scene['scene_id']}: {e}")
            results.append({
                "scene_id": scene["scene_id"],
                "timestamp_start": scene["timestamp_start"],
                "timestamp_end": scene["timestamp_end"],
                "error": str(e),
                "confidence": "low",
            })

    return results


def _format_time(seconds: float) -> str:
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"
