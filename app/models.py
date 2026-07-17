"""Shared data structures passed between pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class VideoRef:
    """A YouTube video we picked to work from."""

    video_id: str
    title: str = ""
    url: str = ""
    thumbnail_url: str = ""
    channel: str = ""


@dataclass
class Transcript:
    """Raw text of what was said in the source video."""

    text: str
    source: str  # "captions" or "whisper"
    language: str = "en"


@dataclass
class ReelScript:
    """Structured highlights the LLM produced, ready to become a reel."""

    title: str
    hook: str
    key_points: list[str]
    narration: str
    caption: str
    hashtags: list[str] = field(default_factory=list)

    @property
    def instagram_caption(self) -> str:
        tags = " ".join(h if h.startswith("#") else f"#{h}" for h in self.hashtags)
        return f"{self.caption}\n\n{tags}".strip()


@dataclass
class WordTiming:
    """One spoken word with its start/end offset in the voiceover (seconds)."""

    word: str
    start: float
    end: float


@dataclass
class Voiceover:
    """Result of the TTS stage."""

    audio_path: Path | None  # None == silent fallback (network unavailable)
    duration: float
    timings: list[WordTiming]
    degraded: bool = False  # True when we couldn't reach the TTS service


@dataclass
class PipelineResult:
    video: VideoRef
    script: ReelScript
    reel_path: Path
    caption_path: Path
    posted: bool = False
    voiceover_degraded: bool = False
