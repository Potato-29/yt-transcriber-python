"""Stage 3 - narrate the script with edge-tts and capture word timings.

edge-tts is free and needs no API key. It streams back both audio chunks and
``WordBoundary`` events, which we use to sync on-screen captions to the voice.

If the TTS service can't be reached (e.g. locked-down network) we fall back to
a silent track of the estimated length so the rest of the pipeline still
produces a valid video, flagged as ``degraded``.
"""

from __future__ import annotations

import asyncio
import logging
import wave
from pathlib import Path

from .config import settings
from .models import Voiceover, WordTiming

log = logging.getLogger(__name__)

# edge-tts reports offsets in 100-nanosecond "ticks".
TICKS_PER_SECOND = 10_000_000


def synthesize(text: str, out_path: Path, voice: str | None = None) -> Voiceover:
    """Render ``text`` to speech at ``out_path`` (mp3). Never raises on network
    failure - returns a degraded silent Voiceover instead."""
    voice = voice or settings.tts_voice
    try:
        return asyncio.run(_synthesize_async(text, out_path, voice))
    except Exception as exc:  # network blocked, service down, etc.
        log.warning("edge-tts unavailable (%s) - using silent fallback", exc)
        return _silent_fallback(text, out_path)


async def _synthesize_async(text: str, out_path: Path, voice: str) -> Voiceover:
    import edge_tts

    out_path.parent.mkdir(parents=True, exist_ok=True)
    communicate = edge_tts.Communicate(text, voice, rate=settings.tts_rate)
    timings: list[WordTiming] = []

    with open(out_path, "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / TICKS_PER_SECOND
                dur = chunk["duration"] / TICKS_PER_SECOND
                timings.append(WordTiming(word=chunk["text"], start=start, end=start + dur))

    if not out_path.exists() or out_path.stat().st_size == 0:
        raise RuntimeError("edge-tts returned no audio")

    duration = timings[-1].end if timings else _estimate_duration(text)
    log.info("Voiceover rendered: %.1fs, %d words", duration, len(timings))
    return Voiceover(audio_path=out_path, duration=duration, timings=timings)


def _estimate_duration(text: str) -> float:
    words = max(1, len(text.split()))
    return words / settings.words_per_second


def _silent_fallback(text: str, out_path: Path) -> Voiceover:
    """Write a silent WAV and evenly distribute fake word timings over it."""
    words = text.split()
    duration = _estimate_duration(text)

    out_path = out_path.with_suffix(".wav")
    _write_silence(out_path, duration)

    timings: list[WordTiming] = []
    if words:
        per = duration / len(words)
        for i, w in enumerate(words):
            timings.append(WordTiming(word=w, start=i * per, end=(i + 1) * per))

    return Voiceover(audio_path=out_path, duration=duration, timings=timings, degraded=True)


def _write_silence(path: Path, duration: float, sample_rate: int = 44100) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = int(duration * sample_rate)
    with wave.open(str(path), "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)  # 16-bit
        wav.setframerate(sample_rate)
        wav.writeframes(b"\x00\x00" * n_frames)
