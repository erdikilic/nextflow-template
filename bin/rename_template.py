#!/usr/bin/env python3
"""Rename a workflow started from the template to its own name.

Replaces the three forms of the template's name in every tracked text file and in
file names: ``nextflow-template`` (the repository, manifest, devcontainer and docs),
``NEXTFLOW_TEMPLATE`` (the named workflow and its task paths) and
``nextflow_template`` (``workflows/nextflow_template.nf``). The files shared with
every workflow built from the template and pinned in ``tests/python/test_shared_files.py`` are left as they are, and
so are this script and its test; ``.git`` is never read or written. Every change is
listed, and ``--dry-run`` lists them without writing.

Usage:
    bin/rename_template.py my-workflow
    bin/rename_template.py --dry-run my-workflow
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = "nextflow-template"
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9-]*$")
PINS_FILE = Path("tests/python/test_shared_files.py")
PIN_LINE = re.compile(r'^\s*"([^"]+)": "[0-9a-f]{64}",?\s*$', re.MULTILINE)
KEPT = {Path("bin/rename_template.py"), Path("tests/python/test_rename_template.py")}
# Folders a run, a tool or an environment writes, walked past when there is no git index.
SKIPPED_DIRS = {
    ".git",
    ".lineage",
    ".nextflow",
    ".nf-test",
    ".pixi",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "null",
    "work",
}


def forms(name: str) -> dict[str, str]:
    """The hyphenated, upper-case and snake-case forms of a name."""
    snake = name.replace("-", "_")
    return {"hyphen": name, "upper": snake.upper(), "snake": snake}


def replacements(new: str) -> list[tuple[str, str]]:
    """Each form of the template's name paired with the same form of the new name."""
    old_forms, new_forms = forms(OLD), forms(new)
    return [(old_forms[key], new_forms[key]) for key in ("hyphen", "upper", "snake")]


def pinned(root: Path) -> set[Path]:
    """The shared files pinned by SHA-256, read from the pin table."""
    pins = root / PINS_FILE
    if not pins.is_file():
        return set()
    return {Path(relative) for relative in PIN_LINE.findall(pins.read_text())} | {PINS_FILE}


def listed_files(root: Path) -> list[Path]:
    """The repository's files: git's tracked and unignored files, otherwise a walk of the tree."""
    if (root / ".git").exists():
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            return sorted(Path(item) for item in result.stdout.split("\0") if item and (root / item).is_file())
    found: list[Path] = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIPPED_DIRS and not d.startswith("results"))
        found.extend(Path(folder, file).relative_to(root) for file in files)
    return sorted(found)


def renamed_path(path: Path, pairs: list[tuple[str, str]]) -> Path:
    """The path with every form of the template's name replaced in its components."""
    text = path.as_posix()
    for old, new in pairs:
        text = text.replace(old, new)
    return Path(text)


def rename(root: Path, new: str, dry_run: bool) -> list[str]:
    """Rewrite the contents and names of the repository's files; return one line per change."""
    pairs = replacements(new)
    kept = pinned(root) | KEPT
    changes: list[str] = []
    held: list[str] = []
    for relative in listed_files(root):
        path = root / relative
        if path.is_symlink():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        counts = {old: text.count(old) for old, _ in pairs}
        if relative in kept:
            if any(counts.values()):
                held.append(f"kept      {relative.as_posix()} (shared or the renamer itself)")
            continue
        if any(counts.values()):
            updated = text
            for old, replacement in pairs:
                updated = updated.replace(old, replacement)
            total = sum(counts.values())
            changes.append(f"rewrote   {relative.as_posix()} ({total} replacement{'s' if total != 1 else ''})")
            if not dry_run:
                path.write_text(updated, encoding="utf-8")
        target = renamed_path(relative, pairs)
        if target != relative:
            changes.append(f"renamed   {relative.as_posix()} -> {target.as_posix()}")
            if not dry_run:
                (root / target).parent.mkdir(parents=True, exist_ok=True)
                path.rename(root / target)
    return changes + held


def main(argv: list[str] | None = None) -> int:
    summary = __doc__.splitlines()[0] if __doc__ else None
    parser = argparse.ArgumentParser(description=summary)
    parser.add_argument("name", help="the new name, lower case: a letter, then letters, digits and '-'")
    parser.add_argument("--dry-run", action="store_true", help="list the changes without writing them")
    args = parser.parse_args(argv)
    if not NAME_PATTERN.fullmatch(args.name):
        print(f"rename_template: '{args.name}' does not match {NAME_PATTERN.pattern}", file=sys.stderr)
        return 2
    if args.name == OLD:
        print(f"rename_template: the name is already '{OLD}'", file=sys.stderr)
        return 2
    changes = rename(ROOT, args.name, args.dry_run)
    for line in changes:
        print(line)
    verb = "would change" if args.dry_run else "changed"
    count = sum(1 for line in changes if not line.startswith("kept"))
    print(f"rename_template: {verb} {count} item{'s' if count != 1 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
