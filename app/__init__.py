"""YouTube -> Instagram reel content pipeline.

Importing this package makes sure moviepy can find the ffmpeg binary that
ships with ``imageio-ffmpeg`` so we don't depend on a system-wide install.
"""

from __future__ import annotations

import os


def _bootstrap_ffmpeg() -> None:
    """Point moviepy/imageio at the bundled static ffmpeg binary."""
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # pragma: no cover - imageio-ffmpeg always installed
        return
    os.environ.setdefault("IMAGEIO_FFMPEG_EXE", exe)
    os.environ.setdefault("FFMPEG_BINARY", exe)


_bootstrap_ffmpeg()

__all__ = ["_bootstrap_ffmpeg"]
