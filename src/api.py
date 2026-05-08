"""FastAPI server for Demo Intelligence Extractor."""

import json
import threading
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

import anthropic
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .search import search_demos
from .ingest import ingest
from .transcribe import transcribe, save_transcript
from .scene_analyzer import assemble_scenes, analyze_scene
from .synthesizer import synthesize
from .output_formatter import generate_all_outputs
from .main import load_config

app = FastAPI(title="Demo Intelligence Extractor")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job store
jobs: dict[str, dict] = {}

BASE_DIR = Path(__file__).parent.parent
CONFIG_PATH = BASE_DIR / "config.yaml"


# --- Request/Response models ---

class SearchRequest(BaseModel):
    product: str
    use_case: str
    max_results: int = 10


class AnalyzeRequest(BaseModel):
    url: str


# --- Endpoints ---

@app.post("/api/search")
def api_search(req: SearchRequest):
    """Search YouTube for demo videos."""
    try:
        results = search_demos(req.product, req.use_case, req.max_results)
        return {"videos": results, "query": f"{req.product} {req.use_case} demo"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze")
def api_analyze(req: AnalyzeRequest):
    """Start a new analysis job. Returns job_id immediately."""
    job_id = str(uuid.uuid4())[:8]
    jobs[job_id] = {
        "status": "running",
        "step": "queued",
        "step_number": 0,
        "total_steps": 5,
        "detail": "Starting analysis...",
        "scene_progress": None,
        "results": None,
        "error": None,
        "url": req.url,
    }

    thread = threading.Thread(target=_run_pipeline, args=(job_id, req.url), daemon=True)
    thread.start()

    return {"job_id": job_id}


@app.get("/api/status/{job_id}")
def api_status_sse(job_id: str):
    """Stream job progress via Server-Sent Events."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    def event_stream():
        last_sent = None
        while True:
            job = jobs.get(job_id)
            if not job:
                break

            # Build current state snapshot
            current = {
                "status": job["status"],
                "step": job["step"],
                "step_number": job["step_number"],
                "total_steps": job["total_steps"],
                "detail": job["detail"],
                "scene_progress": job["scene_progress"],
            }

            if job["status"] == "error":
                current["error"] = job["error"]

            current_json = json.dumps(current)

            # Only send if state changed
            if current_json != last_sent:
                yield f"data: {current_json}\n\n"
                last_sent = current_json

            if job["status"] in ("complete", "error"):
                break

            time.sleep(0.5)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/results/{job_id}")
def api_results(job_id: str):
    """Get analysis results for a completed job."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]
    if job["status"] == "error":
        raise HTTPException(status_code=500, detail=job["error"])
    if job["status"] != "complete":
        raise HTTPException(status_code=202, detail="Analysis still in progress")

    return job["results"]


# --- Pipeline worker ---

def _run_pipeline(job_id: str, url: str):
    """Run the full analysis pipeline in a background thread."""
    job = jobs[job_id]
    config = load_config(str(CONFIG_PATH) if CONFIG_PATH.exists() else None)

    tmp_dir = BASE_DIR / "tmp" / job_id
    output_dir = BASE_DIR / "output" / job_id

    try:
        # Step 1: Ingest
        job.update(step="ingestion", step_number=1, detail="Downloading video and extracting frames...")
        ingestion = ingest(url, None, tmp_dir, config)
        metadata = ingestion["metadata"]
        job["detail"] = f"Extracted {len(ingestion['frames'])} frames"

        # Step 2: Transcribe
        job.update(step="transcription", step_number=2, detail="Transcribing audio...")
        transcript_segments = transcribe(Path(ingestion["audio_path"]), config)
        save_transcript(transcript_segments, tmp_dir / "transcript.json")
        job["detail"] = f"Transcribed {len(transcript_segments)} segments"

        # Step 3: Scene Assembly
        job.update(step="assembly", step_number=3, detail="Assembling scenes...")
        ext_cfg = config.get("extraction", {})
        scenes = assemble_scenes(
            ingestion["frames"],
            transcript_segments,
            target_min=ext_cfg.get("target_scenes_min", 8),
            target_max=ext_cfg.get("target_scenes_max", 25),
        )
        job["detail"] = f"Assembled {len(scenes)} scenes"

        # Step 4: Scene Analysis (per-scene for progress tracking)
        job.update(step="analysis", step_number=4, detail="Analyzing scenes...")
        analysis_cfg = config.get("analysis", {})
        model = analysis_cfg.get("model", "claude-sonnet-4-20250514")
        max_frames = analysis_cfg.get("max_frames_per_scene", 3)
        client = anthropic.Anthropic()

        total_scenes = len(scenes)
        scene_analyses = []

        for scene in scenes:
            sid = scene["scene_id"]
            job["scene_progress"] = {"current": sid, "total": total_scenes}
            job["detail"] = f"Analyzing scene {sid}/{total_scenes}..."

            try:
                result = analyze_scene(scene, total_scenes, client, model, max_frames)
                scene_analyses.append(result)
            except Exception as e:
                scene_analyses.append({
                    "scene_id": sid,
                    "timestamp_start": scene["timestamp_start"],
                    "timestamp_end": scene["timestamp_end"],
                    "error": str(e),
                    "confidence": "low",
                })

        job["scene_progress"] = {"current": total_scenes, "total": total_scenes}

        # Step 5: Synthesis
        job.update(step="synthesis", step_number=5, detail="Synthesizing final report...")
        synthesis = synthesize(scene_analyses, metadata, config)
        outputs = generate_all_outputs(synthesis, scene_analyses, metadata, output_dir)

        # Read generated files for the API response
        report_md = Path(outputs["report"]).read_text()
        mermaid_text = Path(outputs["mermaid"]).read_text()
        capabilities_text = Path(outputs["capabilities"]).read_text()
        personas_text = Path(outputs["personas"]).read_text()

        job["results"] = {
            "metadata": metadata,
            "synthesis": synthesis,
            "report_markdown": report_md,
            "workflow_mermaid": mermaid_text,
            "capabilities_yaml": capabilities_text,
            "personas_yaml": personas_text,
            "scene_count": total_scenes,
            "output_dir": str(output_dir),
        }
        job.update(status="complete", step="done", detail="Analysis complete!")

    except Exception as e:
        job.update(status="error", error=str(e), detail=f"Error: {e}")
