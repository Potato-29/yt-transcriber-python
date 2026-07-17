"""Turn per-word timings into short caption lines for burn-in."""

from __future__ import annotations

from dataclasses import dataclass

from .models import WordTiming


@dataclass
class CaptionLine:
    text: str
    start: float
    end: float


def group_into_lines(
    timings: list[WordTiming], max_chars: int = 28, max_words: int = 6
) -> list[CaptionLine]:
    """Chunk words into on-screen lines, breaking on length or sentence end."""
    lines: list[CaptionLine] = []
    bucket: list[WordTiming] = []

    def flush() -> None:
        if not bucket:
            return
        text = " ".join(w.word for w in bucket).strip()
        lines.append(CaptionLine(text=text, start=bucket[0].start, end=bucket[-1].end))
        bucket.clear()

    for w in timings:
        bucket.append(w)
        current = " ".join(x.word for x in bucket)
        ends_sentence = w.word.strip().endswith((".", "!", "?"))
        if len(current) >= max_chars or len(bucket) >= max_words or ends_sentence:
            flush()
    flush()
    return lines
