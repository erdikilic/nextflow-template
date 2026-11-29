"""Every script a module runs ships in its bundle as an executable file, never a symlink."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLES = sorted((ROOT / "modules").rglob("resources/usr/bin"))


def _runs_python(path: Path) -> bool:
    first = path.read_bytes().split(b"\n", 1)[0]
    return path.suffix == ".py" or b"python" in first


def test_no_bundle_holds_a_symlink() -> None:
    assert [str(path) for bundle in BUNDLES for path in bundle.iterdir() if path.is_symlink()] == []


def test_every_bundle_script_is_executable_with_a_shebang() -> None:
    problems = []
    for bundle in BUNDLES:
        for path in sorted(bundle.iterdir()):
            if not path.is_file():
                continue
            if not os.access(path, os.X_OK):
                problems.append(f"{path.relative_to(ROOT)} is not executable")
            if not path.read_bytes().startswith(b"#!"):
                problems.append(f"{path.relative_to(ROOT)} has no shebang")
    assert problems == []


def test_a_module_running_python_keeps_bytecode_out_of_its_bundle() -> None:
    problems = []
    for bundle in BUNDLES:
        module = bundle.parents[2] / "main.nf"
        runs_python = any(_runs_python(path) for path in bundle.iterdir() if path.is_file())
        if runs_python and "PYTHONDONTWRITEBYTECODE=1" not in module.read_text():
            problems.append(str(module.relative_to(ROOT)))
    assert problems == []
