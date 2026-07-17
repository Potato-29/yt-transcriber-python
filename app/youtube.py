"""Stage 1 - pick a source video and get its transcript.

Two responsibilities:
  * ``pick_random_video`` - enumerate a channel's recent uploads and choose one.
  * ``get_transcript``    - prefer YouTube's own captions (fast, free); fall
                            back to downloading the audio and running Groq
                            Whisper when captions are unavailable.

We use ``yt-dlp`` (robust, actively maintained) instead of pytube for anything
that talks to YouTube directly.
"""

from __future__ import annotations

import logging
import random
import tempfile
from pathlib import Path

from .config import settings
from .models import Transcript, VideoRef

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# Channel enumeration + random pick
# --------------------------------------------------------------------------
def _channel_videos_url(channel: str) -> str:
    """Turn a handle / id / url into a channel *videos* tab URL."""
    channel = channel.strip()
    if channel.startswith("http"):
        base = channel.rstrip("/")
    elif channel.startswith("@"):
        base = f"https://www.youtube.com/{channel}"
    elif channel.startswith("UC") and len(channel) == 24:
        base = f"https://www.youtube.com/channel/{channel}"
    else:
        base = f"https://www.youtube.com/@{channel}"
    if not base.endswith("/videos"):
        base = f"{base}/videos"
    return base


def list_channel_videos(channel: str, limit: int | None = None) -> list[VideoRef]:
    """Return recent uploads for a channel (metadata only, no download)."""
    import yt_dlp

    limit = limit or settings.channel_pool_size
    url = _channel_videos_url(channel)
    opts = {
        "quiet": True,
        "extract_flat": "in_playlist",  # metadata only, don't resolve streams
        "skip_download": True,
        "playlistend": limit,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)

    entries = info.get("entries") or []
    videos: list[VideoRef] = []
    for e in entries:
        vid = e.get("id")
        if not vid:
            continue
        videos.append(
            VideoRef(
                video_id=vid,
                title=e.get("title", ""),
                url=e.get("url") or f"https://www.youtube.com/watch?v={vid}",
                thumbnail_url=_best_thumbnail(e) or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                channel=info.get("title", channel),
            )
        )
    return videos


def _best_thumbnail(entry: dict) -> str | None:
    thumbs = entry.get("thumbnails") or []
    if thumbs:
        return thumbs[-1].get("url")
    return entry.get("thumbnail")


def pick_random_video(channel: str | None = None) -> VideoRef:
    """Pick one random recent video from the configured channel."""
    channel = channel or settings.youtube_channel
    if not channel:
        raise ValueError("No channel provided. Set YOUTUBE_CHANNEL or pass --channel.")
    videos = list_channel_videos(channel)
    if not videos:
        raise RuntimeError(f"No videos found for channel: {channel}")
    choice = random.choice(videos)
    log.info("Picked video %s - %s", choice.video_id, choice.title)
    return choice


def video_ref_from_id(video_id: str) -> VideoRef:
    """Build a VideoRef for an explicit video id/url (bypasses channel pick)."""
    video_id = _normalize_video_id(video_id)
    return VideoRef(
        video_id=video_id,
        url=f"https://www.youtube.com/watch?v={video_id}",
        thumbnail_url=f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
    )


def _normalize_video_id(value: str) -> str:
    value = value.strip()
    if "youtu.be/" in value:
        return value.split("youtu.be/")[1].split("?")[0].split("/")[0]
    if "watch?v=" in value:
        return value.split("watch?v=")[1].split("&")[0]
    if "shorts/" in value:
        return value.split("shorts/")[1].split("?")[0].split("/")[0]
    return value


# --------------------------------------------------------------------------
# Transcript: captions first, Whisper fallback
# --------------------------------------------------------------------------
def get_transcript(video: VideoRef) -> Transcript:
    """Best-effort transcript: YouTube captions, else Groq Whisper on audio."""
    text = _try_captions(video.video_id)
    if text:
        log.info("Transcript via captions (%d chars)", len(text))
        return Transcript(text=text, source="captions")

    log.info("No captions - falling back to audio download + Whisper")
    audio_path = download_audio(video.video_id)
    try:
        text = transcribe_with_whisper(audio_path)
    finally:
        audio_path.unlink(missing_ok=True)
    return Transcript(text=text, source="whisper")


def _try_captions(video_id: str) -> str | None:
    from youtube_transcript_api import YouTubeTranscriptApi

    try:
        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id, languages=["en", "en-US", "en-GB"])
        return " ".join(snippet.text for snippet in fetched if snippet.text).strip()
    except Exception as exc:  # captions disabled, blocked, or none in English
        log.warning("Caption fetch failed: %s", exc)
        return None


def download_audio(video_id: str, out_dir: Path | None = None) -> Path:
    """Download the audio-only stream for a video and return the file path."""
    import yt_dlp

    out_dir = out_dir or Path(tempfile.mkdtemp(prefix="yt-audio-"))
    out_tmpl = str(out_dir / f"{video_id}.%(ext)s")
    opts = {
        "quiet": True,
        "format": "bestaudio/best",
        "outtmpl": out_tmpl,
        # Downmix/convert to a compact m4a Groq Whisper accepts.
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "m4a", "preferredquality": "128"}
        ],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([f"https://www.youtube.com/watch?v={video_id}"])

    for ext in ("m4a", "mp3", "webm", "opus"):
        candidate = out_dir / f"{video_id}.{ext}"
        if candidate.exists():
            return candidate
    raise RuntimeError(f"Audio download produced no file for {video_id}")


def transcribe_with_whisper(audio_path: Path) -> str:
    """Transcribe an audio file with Groq's hosted Whisper."""
    from groq import Groq

    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is required for Whisper transcription.")
    client = Groq(api_key=settings.groq_api_key)
    with open(audio_path, "rb") as fh:
        resp = client.audio.transcriptions.create(
            file=fh, model=settings.whisper_model, response_format="json"
        )
    return resp.text.strip()
