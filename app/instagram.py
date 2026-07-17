"""Stage 5 - optionally publish the reel to Instagram.

Uses ``instagrapi`` (unofficial private API). This is convenient for a personal
MVP but Instagram does not officially support it, so:
  * use a dedicated / burner account, not your main one;
  * posting is OFF by default - the pipeline only posts when explicitly asked.

instagrapi is imported lazily so the rest of the pipeline works even if it (or
its dependencies) aren't installed.
"""

from __future__ import annotations

import logging
from pathlib import Path

from .config import settings

log = logging.getLogger(__name__)

SESSION_FILE = "ig_session.json"


def post_reel(video_path: Path, caption: str) -> str:
    """Upload ``video_path`` as a reel with ``caption``. Returns the media pk.

    Raises RuntimeError with a clear message if credentials/library are missing.
    """
    try:
        from instagrapi import Client
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "instagrapi is not installed. Run: uv add instagrapi (or pip install instagrapi)"
        ) from exc

    if not settings.instagram_username or not settings.instagram_password:
        raise RuntimeError(
            "Set INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD to enable posting."
        )

    client = Client()
    session_path = Path(settings.output_dir) / SESSION_FILE
    if session_path.exists():
        # Reuse a saved session to avoid repeated logins (reduces flagging).
        try:
            client.load_settings(session_path)
        except Exception:
            log.warning("Could not load saved IG session; logging in fresh.")

    client.login(settings.instagram_username, settings.instagram_password)
    client.dump_settings(session_path)

    log.info("Uploading reel to Instagram...")
    media = client.clip_upload(video_path, caption=caption)
    log.info("Posted reel, media pk=%s", media.pk)
    return str(media.pk)
