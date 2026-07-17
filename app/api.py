"""FastAPI trigger surface so n8n / cron / a browser can kick off the pipeline.

Start it with::

    uv run uvicorn app.api:app --host 127.0.0.1 --port 5000

Endpoints:
  GET  /health              - liveness check
  POST /transcript          - {"video": "<id|url>"} -> transcript text
  POST /run                 - run the full pipeline (returns artifact paths)
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import pipeline as pipeline_mod
from . import youtube as youtube_mod

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="YT -> Reel Pipeline")


class TranscriptRequest(BaseModel):
    video: str  # video id or URL


class RunRequest(BaseModel):
    channel: str | None = None
    video: str | None = None
    post: bool = False
    background: str | None = None  # "thumbnail" | "pollinations"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/transcript")
def transcript(req: TranscriptRequest) -> dict:
    video = youtube_mod.video_ref_from_id(req.video)
    result = youtube_mod.get_transcript(video)
    return {"video_id": video.video_id, "source": result.source, "transcript": result.text}


@app.post("/run")
def run(req: RunRequest) -> dict:
    result = pipeline_mod.run(
        channel=req.channel,
        video_id=req.video,
        post=req.post,
        background_mode=req.background,
    )
    return {
        "title": result.script.title,
        "reel_path": str(result.reel_path),
        "caption_path": str(result.caption_path),
        "caption": result.script.instagram_caption,
        "posted": result.posted,
        "voiceover_degraded": result.voiceover_degraded,
    }


@app.get("/reel/{name}")
def reel(name: str) -> FileResponse:
    """Download a produced reel by file name (e.g. why-the-ocean-is-salty.mp4)."""
    from .config import settings

    path = settings.ensure_output_dir() / name
    return FileResponse(str(path), media_type="video/mp4", filename=name)
