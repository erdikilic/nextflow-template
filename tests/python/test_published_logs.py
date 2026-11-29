"""No log file is published: no output target maps a `.log`."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _output_block(text: str) -> str:
    start = re.search(r"(?m)^output\s*\{", text)
    if not start:
        return ""
    depth, position = 1, start.end()
    while position < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[position], 0)
        position += 1
    return text[start.end() : position]


def test_no_output_target_publishes_a_log() -> None:
    block = _output_block((ROOT / "main.nf").read_text())
    assert block, "main.nf has no output block"
    assert re.search(r"\.log\b", block) is None
