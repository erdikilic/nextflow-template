"""Every long option a module passes to a script of its bundle is one the script declares."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _calls(script_block: str, name: str) -> list[str]:
    r"""The long options given to `name` in a script block, a call continued over `\` lines."""
    joined = re.sub(r"\\\\\s*\n", " ", script_block)
    options = []
    for line in joined.splitlines():
        if re.search(rf"(?:^|[\s|;(]){re.escape(name)}\b", line):
            options += re.findall(r"(?<![\w-])(--[a-z][a-z0-9-]*)", line.split(name, 1)[1])
    return options


def test_every_option_passed_to_a_bundle_script_is_declared() -> None:
    problems = []
    for bundle in sorted((ROOT / "modules").rglob("resources/usr/bin")):
        module = bundle.parents[2] / "main.nf"
        text = module.read_text()
        block = text.split("script:", 1)[1].split("stub:", 1)[0] if "script:" in text else ""
        for script in sorted(path for path in bundle.iterdir() if path.is_file()):
            source = script.read_text(errors="replace")
            for option in _calls(block, script.name):
                if f'"{option}"' not in source and f"'{option}'" not in source:
                    problems.append(f"{module.relative_to(ROOT)} passes {option} to {script.name}")
    assert problems == []
