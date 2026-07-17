"""End-to-end orchestration: channel -> transcript -> highlights -> reel -> post.

Run as a module::

    uv run python -m app.pipeline --channel @veritasium
    uv run python -m app.pipeline --video dQw4w9WgXcQ --post
    uv run python -m app.pipeline --demo         # offline, uses a bundled script
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
from pathlib import Path

from . import captions as captions_mod
from . import highlights as highlights_mod
from . import images as images_mod
from . import tts as tts_mod
from . import video as video_mod
from . import youtube as youtube_mod
from .config import ROOT, settings
from .models import PipelineResult, ReelScript, VideoRef

log = logging.getLogger(__name__)

FIXTURE_SCRIPT = ROOT / "fixtures" / "sample_script.json"


def run(
    channel: str | None = None,
    video_id: str | None = None,
    post: bool = False,
    background_mode: str | None = None,
) -> PipelineResult:
    """Run the full pipeline and return the produced artifacts."""
    if background_mode:
        settings.background_mode = background_mode

    # 1. Choose a source video.
    if video_id:
        video = youtube_mod.video_ref_from_id(video_id)
    else:
        video = youtube_mod.pick_random_video(channel)

    # 2. Transcript (captions, else Whisper).
    transcript = youtube_mod.get_transcript(video)

    # 3. Highlights -> reel script.
    script = highlights_mod.extract_highlights(transcript, title=video.title)

    # 4-6. Render + (optionally) post.
    return _render_and_finish(script, video, post)


def run_demo(background_mode: str | None = None) -> PipelineResult:
    """Offline demo: skip all network stages, render a reel from a fixture."""
    if background_mode:
        settings.background_mode = background_mode
    script = load_script(FIXTURE_SCRIPT)
    video = VideoRef(video_id="demo", title=script.title, channel="demo")
    return _render_and_finish(script, video, post=False)


def _render_and_finish(script: ReelScript, video: VideoRef, post: bool) -> PipelineResult:
    out_dir = settings.ensure_output_dir()
    slug = _slug(script.title) or video.video_id or str(int(time.time()))

    # 4. Voiceover.
    voice_path = out_dir / f"{slug}.mp3"
    voiceover = tts_mod.synthesize(script.narration, voice_path)

    # 5. Captions + backgrounds.
    lines = captions_mod.group_into_lines(voiceover.timings)
    bg_count = len(script.key_points) if settings.background_mode == "pollinations" else 1
    backgrounds = images_mod.build_backgrounds(script, video, count=max(1, bg_count))

    # 6. Compose the reel.
    reel_path = out_dir / f"{slug}.mp4"
    video_mod.compose_reel(script, voiceover, lines, backgrounds, reel_path)

    # Save the caption next to the video for review / manual posting.
    caption_path = out_dir / f"{slug}.txt"
    caption_path.write_text(script.instagram_caption, encoding="utf-8")

    posted = False
    if post:
        from . import instagram as instagram_mod

        instagram_mod.post_reel(reel_path, script.instagram_caption)
        posted = True

    return PipelineResult(
        video=video,
        script=script,
        reel_path=reel_path,
        caption_path=caption_path,
        posted=posted,
        voiceover_degraded=voiceover.degraded,
    )


def load_script(path: Path) -> ReelScript:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return highlights_mod.parse_script(json.dumps(data))


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:50]


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="YouTube -> Instagram reel pipeline")
    p.add_argument("--channel", help="Channel @handle / URL / id to pick from")
    p.add_argument("--video", help="Specific video id or URL (skips channel pick)")
    p.add_argument("--post", action="store_true", help="Publish to Instagram (off by default)")
    p.add_argument(
        "--background",
        choices=["thumbnail", "pollinations"],
        help="Background style (overrides BACKGROUND_MODE)",
    )
    p.add_argument("--demo", action="store_true", help="Offline demo using a bundled script")
    return p


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = _build_arg_parser().parse_args(argv)

    if args.demo:
        result = run_demo(background_mode=args.background)
    else:
        result = run(
            channel=args.channel,
            video_id=args.video,
            post=args.post,
            background_mode=args.background,
        )

    print("\n=== Reel ready ===")
    print(f"Title   : {result.script.title}")
    print(f"Video   : {result.reel_path}")
    print(f"Caption : {result.caption_path}")
    if result.voiceover_degraded:
        print("NOTE    : voiceover was silent (TTS service unreachable).")
    print(f"Posted  : {result.posted}")


if __name__ == "__main__":
    main()
