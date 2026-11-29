"""Every module follows the template's module contract, and every tool option reaches one module."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODULES = sorted(path for path in (ROOT / "modules" / "local").rglob("main.nf") if "tests" not in path.parts)
FORBIDDEN = {
    "when:": re.compile(r"(?m)^\s*when:"),
    "publishDir": re.compile(r"\bpublishDir\b"),
    "storeDir": re.compile(r"\bstoreDir\b"),
    "task.ext": re.compile(r"\btask\.ext\b"),
    "params.": re.compile(r"\bparams\."),
    "projectDir": re.compile(r"\bprojectDir\b"),
}


def _id(path: Path) -> str:
    return path.parent.relative_to(ROOT / "modules" / "local").as_posix()


def _process(text: str) -> str:
    found = re.search(r"(?m)^process\s+([A-Z][A-Z0-9_]*)\s*\{", text)
    assert found, "no process declared"
    return found.group(1)


def _is_native(text: str) -> bool:
    return re.search(r"(?m)^\s*exec:", text) is not None


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_the_process_is_named_for_its_folder(path: Path) -> None:
    expected = _id(path).replace("/", "_").upper()
    assert _process(path.read_text()) == expected


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_the_module_carries_its_files(path: Path) -> None:
    folder = path.parent
    native = _is_native(path.read_text())
    required = ["meta.yml", "README.md", "tests/main.nf.test"] + ([] if native else ["environment.yml"])
    assert [name for name in required if not (folder / name).is_file()] == []


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_the_software_is_pinned_in_the_module(path: Path) -> None:
    text = path.read_text()
    if _is_native(text):
        return
    container = re.search(r"(?m)^\s*container\s+['\"]([^'\"]+)['\"]", text)
    assert container, "no container directive"
    registry = container.group(1).split("/", 1)[0]
    assert "." in registry, f"container {container.group(1)} is not fully qualified"
    assert 'conda "${moduleDir}/environment.yml"' in text


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_tool_options_are_an_args_input(path: Path) -> None:
    text = path.read_text()
    if _is_native(text):
        return
    inputs = text.split("input:", 1)[1].split("output:", 1)[0]
    assert re.search(r"(?m)^\s*args:\s*String\s*$", inputs), "no `args: String` input"
    script = text.split("script:", 1)[1].split("stub:", 1)[0]
    assert "${args}" in script, "the script does not use ${args}"


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_the_version_reaches_a_topic_and_a_stub_exists(path: Path) -> None:
    text = path.read_text()
    if _is_native(text):
        return
    assert re.search(r">>\s*'versions(_report)?'", text), "no versions topic entry"
    assert re.search(r"(?m)^\s*stub:", text), "no stub block"


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_no_module_reads_the_run_or_publishes(path: Path) -> None:
    text = path.read_text()
    assert [name for name, pattern in FORBIDDEN.items() if pattern.search(text)] == []


def test_every_tool_option_reaches_exactly_one_module() -> None:
    schema = json.loads((ROOT / "nextflow_schema.json").read_text())
    names = [name for group in schema["$defs"].values() for name in group["properties"] if name.endswith("_args")]
    processes = [_process(path.read_text()).lower() for path in MODULES]
    for name in names:
        tool = name.removesuffix("_args")
        assert processes.count(tool) == 1, f"--{name} matches {processes.count(tool)} modules"
