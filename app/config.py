"""Central configuration, loaded from environment / .env file.

Every tunable knob lives here so the rest of the code never reads os.environ
directly. Values come from a ``.env`` file (see ``.env.example``) or the real
environment.
"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root, so paths in settings are stable regardless of the working dir.
ROOT = Path(__file__).resolve().parent.parent
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _default_font() -> str:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return path
    # Last resort: any DejaVu we can find via matplotlib-free lookup.
    return FONT_CANDIDATES[0]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # --- AI / transcription (Groq free tier) -------------------------------
    groq_api_key: str = ""
    llm_model: str = "llama-3.3-70b-versatile"
    whisper_model: str = "whisper-large-v3-turbo"

    # --- Source channel ----------------------------------------------------
    # A channel URL, @handle, or channel id. Used when no video is passed.
    youtube_channel: str = ""
    # How many recent videos to consider when picking one at random.
    channel_pool_size: int = 30

    # --- Voiceover (edge-tts, free, no key) --------------------------------
    tts_voice: str = "en-US-AriaNeural"
    tts_rate: str = "+0%"
    words_per_second: float = 2.6  # fallback timing estimate if TTS is offline

    # --- Visuals -----------------------------------------------------------
    # "thumbnail" (default, always works) or "pollinations" (free AI images).
    background_mode: str = "thumbnail"
    video_width: int = 1080
    video_height: int = 1920
    video_fps: int = 30
    font_path: str = _default_font()

    # --- Instagram (optional auto-post) ------------------------------------
    instagram_username: str = ""
    instagram_password: str = ""

    # --- Output ------------------------------------------------------------
    output_dir: str = str(ROOT / "outputs")

    @property
    def size(self) -> tuple[int, int]:
        return (self.video_width, self.video_height)

    def ensure_output_dir(self) -> Path:
        path = Path(self.output_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
