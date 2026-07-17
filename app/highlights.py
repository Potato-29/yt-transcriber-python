"""Stage 2 - turn a raw transcript into a structured reel script via Groq LLM."""

from __future__ import annotations

import json
import logging

from .config import settings
from .models import ReelScript, Transcript

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a short-form video producer. You take a long YouTube \
transcript and distill it into a punchy 30-45 second vertical reel script for \
Instagram. You write in a natural, energetic, spoken voice. You never invent \
facts that are not supported by the transcript."""

USER_TEMPLATE = """Here is the transcript of a YouTube video titled "{title}".

Produce a JSON object for an Instagram reel with EXACTLY these fields:
- "title": a short punchy title (max 8 words)
- "hook": one sentence that grabs attention in the first 3 seconds
- "key_points": an array of 3 to 5 short strings, the most interesting takeaways
- "narration": the full voiceover script to be read aloud. Start with the hook.
  Cover the key points conversationally. Keep it to roughly 90-120 words so it
  fits in ~40 seconds. No stage directions, no emojis, just the words to speak.
- "caption": an Instagram caption (1-2 sentences) summarizing the reel
- "hashtags": an array of 5-8 relevant hashtags (without duplicates)

Respond with ONLY the JSON object, no markdown fences.

TRANSCRIPT:
{transcript}
"""

# Whisper/caption transcripts can be huge; keep the prompt within context limits.
MAX_TRANSCRIPT_CHARS = 12000


def extract_highlights(transcript: Transcript, title: str = "") -> ReelScript:
    """Call Groq and parse the result into a ReelScript."""
    from groq import Groq

    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is required to extract highlights.")

    text = transcript.text[:MAX_TRANSCRIPT_CHARS]
    client = Groq(api_key=settings.groq_api_key)
    resp = client.chat.completions.create(
        model=settings.llm_model,
        response_format={"type": "json_object"},
        temperature=0.7,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_TEMPLATE.format(title=title or "Untitled", transcript=text)},
        ],
    )
    raw = resp.choices[0].message.content
    return parse_script(raw)


def parse_script(raw: str) -> ReelScript:
    """Parse and validate the LLM JSON payload into a ReelScript."""
    data = json.loads(raw)

    key_points = [str(p).strip() for p in data.get("key_points", []) if str(p).strip()]
    hashtags = [str(h).strip() for h in data.get("hashtags", []) if str(h).strip()]
    narration = str(data.get("narration", "")).strip()
    if not narration:
        raise ValueError("LLM did not return a narration script.")

    return ReelScript(
        title=str(data.get("title", "")).strip() or "Untitled Reel",
        hook=str(data.get("hook", "")).strip(),
        key_points=key_points,
        narration=narration,
        caption=str(data.get("caption", "")).strip(),
        hashtags=hashtags,
    )
