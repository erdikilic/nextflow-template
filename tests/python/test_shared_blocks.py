"""Text blocks shared by the workflows built from the template hold the bytes pinned here.

A shared block sits between `<!-- shared: <name> -->` and `<!-- /shared -->` in
Markdown, or between `# shared: <name>` and `# /shared` in a file of `#` comments.
Every block found must be a known name holding its pinned text; a repository holds
the blocks it needs.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PINS: dict[str, str] = {
    "comment-style": "ebdd383144395abb52f7fc4111d844c64dcca383dd692d5f615df04d6311a83d",
    "git": "50a36b71c13ba322e4a33159568768a4d371a91fdafccf4ed7bc1a1574e1d633",
    "gitignore": "d7ab10403a175c55bcffd5bdbdd8a7557840f3d973d4f8ae8aca348ed902814a",
    "nextflow-rules": "6501c6236729610447fd7ed1986cefeaaa01be624699a23db64ee30441c4ef74",
}

BLOCK = re.compile(
    r"^(?:<!-- shared: ([a-z0-9-]+) -->|# shared: ([a-z0-9-]+))\n(.*?)^(?:<!-- /shared -->|# /shared)$",
    re.MULTILINE | re.DOTALL,
)


def blocks() -> list[tuple[str, str, str]]:
    """(file, block name, text) for every shared block of the tracked files."""
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    found = []
    for name in sorted(filter(None, listed.decode().split("\0"))):
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            continue
        text = path.read_bytes().decode("utf-8", errors="replace")
        for match in BLOCK.finditer(text):
            found.append((name, match.group(1) or match.group(2), match.group(3)))
    return found


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_every_block_is_known_and_holds_its_pinned_text() -> None:
    problems = []
    for file, name, text in blocks():
        if name not in PINS:
            problems.append(f"{file}: unknown shared block '{name}'")
        elif digest(text) != PINS[name]:
            problems.append(f"{file}: shared block '{name}' differs from the shared text")
    assert problems == []


def test_a_block_name_appears_once() -> None:
    names = [name for _, name, _ in blocks()]
    assert sorted({name for name in names if names.count(name) > 1}) == []
