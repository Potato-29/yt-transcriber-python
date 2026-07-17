"""Build the visual backgrounds for the reel.

Default ("thumbnail") mode is fully offline-safe: cover-crop the source video's
thumbnail to vertical and darken it for caption legibility, with a generated
gradient as a fallback when there is no thumbnail.

Optional ("pollinations") mode fetches a free AI image per key point. It never
blocks the pipeline: any failure falls back to a gradient.
"""

from __future__ import annotations

import logging
import random
from io import BytesIO

from PIL import Image, ImageDraw

from .config import settings
from .models import ReelScript, VideoRef

log = logging.getLogger(__name__)

_GRADIENTS = [
    ((13, 17, 38), (72, 21, 104)),
    ((10, 25, 47), (17, 76, 96)),
    ((40, 8, 20), (120, 40, 30)),
    ((6, 20, 15), (20, 80, 60)),
]


def build_backgrounds(script: ReelScript, video: VideoRef, count: int = 1) -> list[Image.Image]:
    """Return ``count`` background frames sized to the configured video size."""
    size = settings.size
    if settings.background_mode == "pollinations":
        prompts = script.key_points or [script.title]
        imgs = []
        for i in range(count):
            prompt = prompts[i % len(prompts)]
            img = _pollinations(prompt, size) or _gradient(size, i)
            imgs.append(_darken(img))
        return imgs

    # thumbnail mode (default)
    base = _fetch_thumbnail(video.thumbnail_url, size) if video.thumbnail_url else None
    if base is None:
        base = _gradient(size, 0)
    base = _darken(base)
    return [base for _ in range(count)]


def _fetch_thumbnail(url: str, size: tuple[int, int]) -> Image.Image | None:
    try:
        import requests

        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        img = Image.open(BytesIO(resp.content)).convert("RGB")
        return _cover(img, size)
    except Exception as exc:
        log.warning("Thumbnail fetch failed (%s) - using gradient", exc)
        return None


def _pollinations(prompt: str, size: tuple[int, int]) -> Image.Image | None:
    try:
        import requests

        w, h = size
        url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(prompt)}"
        resp = requests.get(url, params={"width": w, "height": h, "nologo": "true"}, timeout=40)
        resp.raise_for_status()
        return Image.open(BytesIO(resp.content)).convert("RGB")
    except Exception as exc:
        log.warning("Pollinations image failed (%s) - using gradient", exc)
        return None


def _cover(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Scale + center-crop so the image fully covers ``size`` (like CSS cover)."""
    tw, th = size
    scale = max(tw / img.width, th / img.height)
    resized = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))))
    left = (resized.width - tw) // 2
    top = (resized.height - th) // 2
    return resized.crop((left, top, left + tw, top + th))


def _gradient(size: tuple[int, int], idx: int) -> Image.Image:
    import numpy as np

    top, bottom = _GRADIENTS[idx % len(_GRADIENTS)]
    w, h = size
    t = np.linspace(0.0, 1.0, h)[:, None]  # vertical ramp
    top_arr = np.array(top, dtype=float)
    bottom_arr = np.array(bottom, dtype=float)
    column = (top_arr + (bottom_arr - top_arr) * t).round().astype("uint8")  # (h, 3)
    arr = np.repeat(column[:, None, :], w, axis=1)  # (h, w, 3)
    return Image.fromarray(arr, "RGB")


def _darken(img: Image.Image) -> Image.Image:
    """Overlay a translucent scrim so white captions stay readable."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle([0, 0, img.size[0], img.size[1]], fill=(0, 0, 0, 90))
    # Stronger scrim across the lower third where captions sit.
    draw.rectangle([0, int(img.size[1] * 0.6), img.size[0], img.size[1]], fill=(0, 0, 0, 110))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def random_gradient() -> Image.Image:
    return _darken(_gradient(settings.size, random.randrange(len(_GRADIENTS))))
