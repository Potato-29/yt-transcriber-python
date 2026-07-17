"""Stage 4 - compose the vertical reel from backgrounds, voice and captions."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from PIL import Image

from .captions import CaptionLine
from .config import settings
from .models import ReelScript, Voiceover

log = logging.getLogger(__name__)


def compose_reel(
    script: ReelScript,
    voiceover: Voiceover,
    caption_lines: list[CaptionLine],
    backgrounds: list[Image.Image],
    out_path: Path,
) -> Path:
    from moviepy import (
        AudioFileClip,
        CompositeVideoClip,
        ImageClip,
        TextClip,
        concatenate_videoclips,
    )

    W, H = settings.size
    duration = max(voiceover.duration + 0.4, 1.5)

    # --- background (static image, or slideshow for multiple images) -------
    bg = _background_clip(backgrounds, duration, ImageClip, concatenate_videoclips)
    layers = [bg]

    # --- persistent title band ---------------------------------------------
    if script.title:
        title = (
            TextClip(
                text=script.title.upper(),
                font=settings.font_path,
                font_size=58,
                color="white",
                method="caption",
                size=(W - 160, None),
                text_align="center",
                stroke_color="black",
                stroke_width=2,
            )
            .with_duration(duration)
            .with_position(("center", int(H * 0.11)))
        )
        layers.append(title)

    # --- synced captions ----------------------------------------------------
    for line in caption_lines:
        start = max(0.0, min(line.start, duration))
        end = max(start + 0.3, min(line.end, duration))
        clip = (
            TextClip(
                text=line.text,
                font=settings.font_path,
                font_size=72,
                color="white",
                method="caption",
                size=(W - 200, None),
                text_align="center",
                stroke_color="black",
                stroke_width=3,
            )
            .with_start(start)
            .with_duration(end - start)
            .with_position(("center", int(H * 0.68)))
        )
        layers.append(clip)

    video = CompositeVideoClip(layers, size=(W, H)).with_duration(duration)

    if voiceover.audio_path and Path(voiceover.audio_path).exists():
        audio = AudioFileClip(str(voiceover.audio_path))
        video = video.with_audio(audio)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    video.write_videofile(
        str(out_path),
        fps=settings.video_fps,
        codec="libx264",
        audio_codec="aac",
        preset="veryfast",
        threads=4,
        logger=None,
    )
    video.close()
    log.info("Reel written: %s", out_path)
    return out_path


def _background_clip(images, duration, ImageClip, concatenate_videoclips):
    """Static background, or an even slideshow when there are several images.

    We deliberately avoid per-frame zoom/pan effects: they force a full-frame
    resize on every frame and are an order of magnitude slower to render. The
    animated captions carry the motion instead.
    """
    n = max(1, len(images))
    if n == 1:
        return ImageClip(np.array(images[0].convert("RGB"))).with_duration(duration)

    seg = duration / n
    clips = [ImageClip(np.array(img.convert("RGB"))).with_duration(seg) for img in images]
    return concatenate_videoclips(clips)
