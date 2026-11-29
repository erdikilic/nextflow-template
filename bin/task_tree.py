#!/usr/bin/env python3
"""Print the workflow's qualified task names, as they appear in a Nextflow trace.

Follows the calls from workflows/<name>.nf, where <name> is manifest.name in
nextflow.config with `-` as `_`, so a sub-stage adds its own level. Includes resolve
the way Nextflow resolves them: `<path>.nf`, then `<path>/main.nf`, so a stage kept
in one file and a stage kept in a folder are both followed.

Usage: bin/task_tree.py [--flat | --compact] [--root DIR]
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MAX_DEPTH = 8
COMPACT_WIDTH = 100

_INCLUDE = re.compile(r"^include\s*\{\s*([^}]*?)\s*\}\s*from\s*'([^']+)'", re.MULTILINE)
_ITEM = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(?:\s+as\s+([A-Za-z_][A-Za-z0-9_]*))?$")
_DECLARATION = re.compile(r"^(workflow|process)[ \t]+([A-Z][A-Z0-9_]*)[ \t]*\{", re.MULTILINE)
_CLOSE = re.compile(r"^\}", re.MULTILINE)
# Comments inside a workflow body. A block comment opens its line and a line
# comment follows whitespace, so a glob such as 'inputs/*' or a URL is left alone.
_BLOCK_COMMENT = re.compile(r"^[ \t]*/\*.*?\*/", re.MULTILINE | re.DOTALL)
_LINE_COMMENT = re.compile(r"(?:^|(?<=\s))//.*$", re.MULTILINE)
_CALL = re.compile(r"(?<![\w.])([A-Z][A-Z0-9_]*)\s*\(")


def manifest_name(root: Path) -> str:
    """manifest.name of root/nextflow.config."""
    text = (root / "nextflow.config").read_text()
    found = re.search(r"(?ms)^manifest\s*\{.*?^\s*name\s*=\s*['\"]([^'\"]+)['\"]", text)
    if not found:
        raise ValueError(f"no manifest.name in {root / 'nextflow.config'}")
    return found.group(1)


def entry(root: Path) -> tuple[Path, str]:
    """The named workflow's file and name: workflows/<name>.nf and <NAME>."""
    stem = manifest_name(root).replace("-", "_")
    return root / "workflows" / f"{stem}.nf", stem.upper()


@dataclass(frozen=True)
class Include:
    """One include of a .nf file: the name it declares, its alias and the file it reads."""

    declared: str
    alias: str
    target: Path


@dataclass(frozen=True)
class Source:
    """One .nf file: what it includes and which workflows and processes it declares."""

    includes: tuple[Include, ...]
    workflows: dict[str, str]  # name -> body, comments removed
    processes: frozenset[str]


@dataclass(frozen=True)
class Row:
    """One printed task: its depth, name, qualified name, module and kind."""

    depth: int
    name: str
    qualified: str
    module: str
    kind: str


@dataclass
class Node:
    """One node of the task tree: a workflow or a process, with its children."""

    name: str
    kind: str
    children: list[Node] = field(default_factory=list)


def _resolve(source: Path, rel: str) -> Path | None:
    """Resolve an include path the way Nextflow does, including directory/main.nf."""
    for candidate in (
        source.parent / f"{rel}.nf",
        source.parent / rel,
        source.parent / rel / "main.nf",
    ):
        if candidate.is_file():
            return candidate.resolve()
    return None


def _uncomment(body: str) -> str:
    return _LINE_COMMENT.sub("", _BLOCK_COMMENT.sub("", body))


@cache
def parse(path: Path) -> Source:
    """Read the includes and the workflow and process declarations of a file, whose bodies close at column 0."""
    text = path.read_text()
    includes: list[Include] = []
    for names, rel in _INCLUDE.findall(text):
        target = _resolve(path, rel)
        if target is None:
            continue
        for raw in names.split(";"):
            match = _ITEM.match(raw.strip())
            # Helper functions are imported the same way; only processes and
            # workflows are uppercase by convention.
            if match and match.group(1)[0].isupper():
                includes.append(Include(match.group(1), match.group(2) or match.group(1), target))
    workflows: dict[str, str] = {}
    processes: set[str] = set()
    for declaration in _DECLARATION.finditer(text):
        kind, name = declaration.groups()
        if kind == "process":
            processes.add(name)
            continue
        close = _CLOSE.search(text, declaration.end())
        workflows[name] = _uncomment(text[declaration.end() : close.start() if close else len(text)])
    return Source(tuple(includes), workflows, frozenset(processes))


def _called(body: str, known: set[str]) -> list[str]:
    """The names in `known` that a workflow body calls, in order of first call."""
    return list(dict.fromkeys(m.group(1) for m in _CALL.finditer(body) if m.group(1) in known))


def collect(path: Path, workflow: str, prefix: str, depth: int, trail: frozenset) -> list[Row]:
    """Follow the calls of one workflow, a row per process or subworkflow: included steps, then sub-stages."""
    if (path, workflow) in trail or depth > MAX_DEPTH:
        return []
    trail = trail | {(path, workflow)}
    source = parse(path)
    local = set(source.workflows) - {workflow}
    called = _called(source.workflows[workflow], {inc.alias for inc in source.includes} | local)
    rows: list[Row] = []
    for include in source.includes:
        if include.alias not in called:
            continue
        target = parse(include.target)
        qualified = f"{prefix}:{include.alias}"
        if include.declared in target.workflows:
            rows.append(Row(depth, include.alias, qualified, "", "subworkflow"))
            rows += collect(include.target, include.declared, qualified, depth + 1, trail)
        elif include.declared in target.processes:
            module = "" if include.alias == include.declared else include.declared
            rows.append(Row(depth, include.alias, qualified, module, "process"))
    for name in called:
        if name in local:
            qualified = f"{prefix}:{name}"
            rows.append(Row(depth, name, qualified, "", "subworkflow"))
            rows += collect(path, name, qualified, depth + 1, trail)
    return rows


def _nest(rows: list[Row], root_name: str) -> Node:
    root = Node(root_name, "subworkflow")
    stack = [root]
    for row in rows:
        node = Node(row.name, row.kind)
        del stack[row.depth + 1 :]
        stack[-1].children.append(node)
        stack.append(node)
    return root


def _groups(children: list[Node]) -> list[list[Node] | Node]:
    """Consecutive processes share a line; each subworkflow is a branch of its own."""
    groups: list[list[Node] | Node] = []
    for child in children:
        if child.kind != "process":
            groups.append(child)
        elif groups and isinstance(groups[-1], list):
            groups[-1].append(child)
        else:
            groups.append([child])
    return groups


def _wrapped(lead: str, below: str, names: list[str], head: str = "") -> list[str]:
    """Names joined with a middle dot, continued under the first name past COMPACT_WIDTH."""
    pad = below + " " * len(head)
    lines: list[str] = []
    text = lead + head
    for index, name in enumerate(names):
        piece = name if index == 0 else f" · {name}"
        if index and len(text) + len(piece) > COMPACT_WIDTH:
            lines.append(text)
            text, piece = pad, name
        text += piece
    lines.append(text)
    return lines


def _branch(node: Node, indent: str, lines: list[str]) -> None:
    groups = _groups(node.children)
    for index, group in enumerate(groups):
        last = index == len(groups) - 1
        lead = indent + ("└─ " if last else "├─ ")
        below = indent + ("   " if last else "│  ")
        if isinstance(group, list):
            lines += _wrapped(lead, below, [p.name for p in group])
        elif group.children and all(child.kind == "process" for child in group.children):
            lines += _wrapped(lead, below, [child.name for child in group.children], head=f"{group.name} ─ ")
        else:
            lines.append(lead + group.name)
            _branch(group, below, lines)


def rows_of(root: Path = REPO_ROOT) -> tuple[list[Row], str]:
    """Every row of the task tree under root, and the named workflow's name."""
    path, name = entry(root)
    if not path.is_file() or name not in parse(path).workflows:
        raise ValueError(f"entry workflow {name} not found in {path}")
    return collect(path, name, name, 0, frozenset()), name


def compact(rows: list[Row], root_name: str) -> list[str]:
    """The tree with each stage's steps on one line, as docs/tasks.md prints it."""
    lines = [root_name]
    _branch(_nest(rows, root_name), "", lines)
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--flat", action="store_true", help="print fully qualified names, one per line")
    view.add_argument("--compact", action="store_true", help="print the tree as docs/tasks.md shows it")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="repository to read (default: this one)")
    args = parser.parse_args()

    try:
        rows, root_name = rows_of(args.root.resolve())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    if not rows:
        print("no processes found — has the include syntax changed?", file=sys.stderr)
        return 1

    if args.flat:
        for row in rows:
            print(row.qualified)
    elif args.compact:
        print("\n".join(compact(rows, root_name)))
    else:
        print(f"{'TASK NAME':<58} {'MODULE':<20} KIND")
        print(f"{'-' * 58} {'-' * 20} {'-' * 11}")
        print(f"{root_name:<58} {'':<20} workflow")
        for row in rows:
            label = "  " * (row.depth + 1) + row.name
            print(f"{label:<58} {row.module or '-':<20} {row.kind}")

    processes = sum(1 for row in rows if row.kind == "process")
    print(f"\n{processes} processes, {len(rows) - processes} subworkflow instances", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
