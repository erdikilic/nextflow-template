"""Scopes and stages read only what they take, each versions topic once, and no step twice.

A scope or stage reads no run value (`params`, `projectDir`, `task.ext`), the named
workflow reads the versions topic once and the report versions topic at most once, and
no step runs twice in one workflow.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import task_tree

ROOT = Path(__file__).resolve().parents[2]
CODE = sorted((ROOT / "subworkflows").rglob("*.nf")) + sorted((ROOT / "workflows").glob("*.nf"))
EVERY_NF = sorted(
    path
    for path in ROOT.rglob("*.nf")
    if not {".nextflow", ".pixi", "work", ".nf-test", "tests"} & set(path.relative_to(ROOT).parts)
)
FORBIDDEN = {
    "params.": re.compile(r"\bparams\."),
    "projectDir": re.compile(r"\bprojectDir\b"),
    "task.ext": re.compile(r"\btask\.ext\b"),
}


def _code(path: Path) -> str:
    """The file without comments."""
    return task_tree._uncomment(path.read_text())


def test_scopes_and_stages_read_no_run_value() -> None:
    problems = [
        f"{path.relative_to(ROOT)}: {name}"
        for path in CODE
        for name, pattern in FORBIDDEN.items()
        if pattern.search(_code(path))
    ]
    assert problems == []


def test_the_versions_topic_is_read_once_in_the_named_workflow() -> None:
    named, _ = task_tree.entry(ROOT)
    readers = [path for path in EVERY_NF for _ in re.findall(r"channel\.topic\(\s*'versions'\s*\)", _code(path))]
    assert readers == [named]


def test_the_report_versions_topic_is_read_at_most_once() -> None:
    readers = [path for path in EVERY_NF for _ in re.findall(r"channel\.topic\(\s*'versions_report'\s*\)", _code(path))]
    assert len(readers) <= 1


def test_no_step_is_called_twice_in_one_workflow() -> None:
    problems = []
    for path in sorted({*CODE, ROOT / "main.nf"}):
        source = task_tree.parse(path.resolve())
        names = {include.alias for include in source.includes}
        for workflow, body in source.workflows.items():
            calls = Counter(name for name in re.findall(r"(?<![\w.])([A-Z][A-Z0-9_]*)\s*\(", body) if name in names)
            problems += [
                f"{path.relative_to(ROOT)} {workflow}: {name} x{count}" for name, count in calls.items() if count > 1
            ]
    assert problems == []
