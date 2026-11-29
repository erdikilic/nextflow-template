"""The documentation's task names are the workflow's task names.

The tree in docs/tasks.md is `bin/task_tree.py --compact` output, and every task
named in backticks in the README and docs/*.md exists.
"""

from __future__ import annotations

import re

import task_tree

ROOT = task_tree.REPO_ROOT
TASKS = ROOT / "docs" / "tasks.md"
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
TREE = re.compile(r"<summary>Task tree \((\d+) processes\)</summary>\s*```text\n(.*?)\n```", re.DOTALL)
TOKEN = re.compile(r"`([A-Z][A-Z0-9_]*(?::[A-Z0-9_{},]+)+)`")

ROWS, ROOT_NAME = task_tree.rows_of(ROOT)
SCOPES = {row.name for row in ROWS if row.depth == 0}


def _expand(token: str) -> list[str]:
    if "{" not in token:
        return [token]
    head, tail = token.split("{", 1)
    return [head + alternative for alternative in tail.rstrip("}").split(",")]


def _mentioned(text: str) -> set[str]:
    names = set()
    for token in TOKEN.findall(text):
        token = token.removeprefix(f"{ROOT_NAME}:")
        if token.split(":", 1)[0] in SCOPES:
            names.update(_expand(token))
    return names


def test_the_tree_is_the_tools_output() -> None:
    found = TREE.search(TASKS.read_text())
    assert found, "no task tree under a <summary>Task tree (N processes)</summary> in docs/tasks.md"
    assert found.group(2) == "\n".join(task_tree.compact(ROWS, ROOT_NAME)), (
        "the docs/tasks.md tree is out of date; regenerate it with bin/task_tree.py --compact"
    )
    assert int(found.group(1)) == sum(1 for row in ROWS if row.kind == "process")


def test_task_names_in_the_prose_exist() -> None:
    names = {row.qualified.removeprefix(f"{ROOT_NAME}:") for row in ROWS}
    for page in PAGES:
        assert sorted(_mentioned(page.read_text()) - names) == [], f"{page.name} names tasks the workflow lacks"


def test_the_prose_names_tasks() -> None:
    assert any(_mentioned(page.read_text()) for page in PAGES)
