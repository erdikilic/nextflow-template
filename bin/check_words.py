#!/usr/bin/env python3
"""Find words the repository's rules keep out of its files and out of printed text.

Two checks:

- The word the rules replace with "workflow", in any case, as a word or inside an
  identifier, in every tracked text file and in text given on stdin (the printed
  help and run summary). Allowed: a key of that name in a tool's JSON, the names
  other projects own that `allowed_names` lists (nf-test's `nextflow_pipeline`, a
  tool's executable), CITATIONS.md, which quotes paper titles, and the vendored
  files `allowed_files` matches. The word is spelled in two parts here, so this
  file passes its own check.
- Company names in prose: the README, the docs, the files `prose_files` matches
  and the descriptions of nextflow_schema.json say "nanopore reads" or "HiFi
  reads". Inline code, code blocks and links are left out, so a tool argument or a
  parameter value keeps the tool's spelling.

`allowed_names`, `allowed_files` and `prose_files` are the repository's own lists,
in the `[tool.check_project]` table of pyproject.toml; a list left out is empty.

Usage:
    bin/check_words.py              check every tracked file
    bin/check_words.py FILE...      check the files given
    bin/check_words.py -            check stdin for the word only, absolute paths left out
"""

from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

WORD_TEXT = "pipe" + "line"
WORD = re.compile(WORD_TEXT, re.IGNORECASE)

# A key of the word's name in a tool's JSON, read or written.
JSON_KEY = re.compile(rf"""\[\s*["']{WORD_TEXT}["']\s*\]|\.get\(\s*["']{WORD_TEXT}["']|["']{WORD_TEXT}["']\s*:""")


def settings(root: Path = REPO_ROOT) -> dict:
    """The `[tool.check_project]` table of pyproject.toml, empty where there is none."""
    path = root / "pyproject.toml"
    if not path.is_file():
        return {}
    return tomllib.loads(path.read_text()).get("tool", {}).get("check_project", {})


def name_patterns(names: list[str]) -> list[re.Pattern[str]]:
    """The patterns a hit may sit inside: each third-party name as written, and a JSON key."""
    return [*(re.compile(re.escape(name)) for name in names), JSON_KEY]


SETTINGS = settings()

# Third-party names that hold the word, matched around each hit.
ALLOWED_NAMES = name_patterns(list(SETTINGS.get("allowed_names", [])))

# Files whose hits are third-party text.
ALLOWED_FILES = ["CITATIONS.md", *SETTINGS.get("allowed_files", [])]

COMPANIES = re.compile(r"\b(?:Oxford Nanopore|Nanopore Technologies|ONT|PacBio|Pacific Biosciences|Illumina)\b")

# Prose checked for company names.
PROSE_FILES = ["README.md", "docs/*.md", "docs/**/*.md", *SETTINGS.get("prose_files", [])]

CODE_SPAN = re.compile(r"`[^`\n]*`")
# An absolute path in printed text names the user's folders, not the workflow's words.
ABSOLUTE_PATH = re.compile(r"(?<![\w.])/[^\s'\"]+")
LINK_TARGET = re.compile(r"\]\([^)]*\)|https?://\S+")


def tracked_files() -> list[Path]:
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, check=True).stdout
    return [REPO_ROOT / name for name in listed.decode().split("\0") if name]


def matches_any(relative: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(relative, pattern) for pattern in patterns)


def allowed_name(line: str, start: int, end: int, patterns: list[re.Pattern[str]] | None = None) -> bool:
    """True when the hit at line[start:end] is inside one of the third-party names."""
    for pattern in ALLOWED_NAMES if patterns is None else patterns:
        for found in pattern.finditer(line):
            if found.start() <= start and end <= found.end():
                return True
    return False


def word_hits(text: str, patterns: list[re.Pattern[str]] | None = None) -> list[tuple[int, str]]:
    hits = []
    for number, line in enumerate(text.splitlines(), start=1):
        for found in WORD.finditer(line):
            if not allowed_name(line, found.start(), found.end(), patterns):
                hits.append((number, line.strip()))
                break
    return hits


def prose_lines(text: str) -> list[tuple[int, str]]:
    """Markdown lines outside fenced code, with inline code and link targets removed."""
    lines = []
    fenced = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if not fenced:
            lines.append((number, LINK_TARGET.sub("", CODE_SPAN.sub("", line))))
    return lines


def schema_lines(text: str) -> list[tuple[int, str]]:
    """The description and help text of every schema entry, with its line number."""
    lines = []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith(('"description"', '"help_text"', '"title"')):
            lines.append((number, CODE_SPAN.sub("", stripped)))
    json.loads(text)
    return lines


def company_hits(relative: str, text: str) -> list[tuple[int, str]]:
    if relative == "nextflow_schema.json":
        lines = schema_lines(text)
    elif matches_any(relative, PROSE_FILES):
        lines = prose_lines(text)
    else:
        return []
    return [(number, line.strip()) for number, line in lines if COMPANIES.search(line)]


def check_file(path: Path) -> list[str]:
    relative = path.relative_to(REPO_ROOT).as_posix() if path.is_relative_to(REPO_ROOT) else str(path)
    if path.is_symlink() or not path.is_file():
        return []
    data = path.read_bytes()
    if b"\0" in data:
        return []
    text = data.decode("utf-8", errors="replace")
    problems = []
    if not matches_any(relative, ALLOWED_FILES):
        problems += [f"{relative}:{number}: forbidden word: {line}" for number, line in word_hits(text)]
    problems += [f"{relative}:{number}: company name in prose: {line}" for number, line in company_hits(relative, text)]
    return problems


def main(argv: list[str]) -> int:
    if argv == ["-"]:
        text = ABSOLUTE_PATH.sub("", sys.stdin.read())
        problems = [f"stdin:{number}: forbidden word: {line}" for number, line in word_hits(text)]
    else:
        paths = [Path(arg).resolve() for arg in argv] if argv else tracked_files()
        problems = [problem for path in paths for problem in check_file(path)]
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
