"""Offline unit tests for the pure-logic pieces (no network required)."""

from __future__ import annotations

import json

from app.captions import group_into_lines
from app.highlights import parse_script
from app.models import WordTiming


def test_parse_script_valid():
    payload = json.dumps(
        {
            "title": "Test",
            "hook": "A hook",
            "key_points": ["a", "b", "  ", "c"],
            "narration": "Hello world this is a test.",
            "caption": "cap",
            "hashtags": ["#x", "y", ""],
        }
    )
    script = parse_script(payload)
    assert script.title == "Test"
    assert script.key_points == ["a", "b", "c"]  # blanks dropped
    assert "#x" in script.instagram_caption
    assert "#y" in script.instagram_caption  # bare tag gets a '#'


def test_parse_script_requires_narration():
    try:
        parse_script(json.dumps({"title": "x", "narration": ""}))
    except ValueError:
        return
    raise AssertionError("expected ValueError for missing narration")


def test_group_into_lines_breaks_on_sentence_and_length():
    timings = [
        WordTiming("Hello", 0.0, 0.4),
        WordTiming("world.", 0.4, 0.8),
        WordTiming("This", 0.8, 1.0),
        WordTiming("is", 1.0, 1.2),
        WordTiming("a", 1.2, 1.3),
        WordTiming("longer", 1.3, 1.7),
        WordTiming("caption", 1.7, 2.2),
        WordTiming("line", 2.2, 2.5),
    ]
    lines = group_into_lines(timings, max_chars=28, max_words=6)
    assert lines[0].text == "Hello world."  # broke on sentence end
    assert lines[0].start == 0.0
    assert lines[-1].end == 2.5
    # every word ends up in exactly one line
    assert sum(len(l.text.split()) for l in lines) == len(timings)
