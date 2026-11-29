"""Every `withName:` selector left in the configuration reaches a task and anchors on the tail of its path."""

from __future__ import annotations

import re
from pathlib import Path

import task_tree

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = [ROOT / "nextflow.config", *sorted((ROOT / "conf").rglob("*.config"))]
SELECTOR = re.compile(r"withName:\s*['\"]([^'\"]+)['\"]")


def _selectors() -> list[tuple[Path, str]]:
    return [(path, found) for path in CONFIGS for found in SELECTOR.findall(path.read_text())]


def test_every_selector_anchors_on_the_tail() -> None:
    assert [f"{path.name}: {name}" for path, name in _selectors() if not name.startswith(".*:")] == []


def test_every_selector_reaches_a_task() -> None:
    rows, _ = task_tree.rows_of(ROOT)
    names = [row.qualified for row in rows if row.kind == "process"]
    unmatched = [
        f"{path.name}: {selector}"
        for path, selector in _selectors()
        if not any(re.fullmatch(selector, name) for name in names)
    ]
    assert unmatched == []
