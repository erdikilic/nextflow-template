"""The requirements table of docs/usage.md states what the configuration asks for."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs" / "usage.md"
ROWS = ["Nextflow", "Java", "Container engine", "Operating system", "Hardware profiles"]


def _table() -> dict[str, str]:
    """The rows of the table under `## Requirements`, label to value."""
    section = re.search(r"(?ms)^## Requirements\n(.*?)(?=^## )", PAGE.read_text()).group(1)
    rows = re.findall(r"(?m)^\|\s*([^|]+?)\s*\|\s*(.*?)\s*\|\s*$", section)
    return dict(rows[2:])


def _hardware_profiles() -> list[str]:
    """The profiles of nextflow.config that set the per-task limits."""
    text = (ROOT / "nextflow.config").read_text()
    names = re.findall(r"(?m)^\s*(\w+)\s*\{\s*\n\s*params\.max_cpus\s*=", text)
    return [name for name in names if not name.startswith("test")]


def test_the_table_holds_the_software_rows_and_the_hardware_profiles() -> None:
    assert list(_table()) == ROWS


def test_the_nextflow_floor_is_the_manifests() -> None:
    floor = re.search(r"nextflowVersion\s*=\s*'>=([\d.]+)'", (ROOT / "nextflow.config").read_text()).group(1)
    assert floor in _table()["Nextflow"]


def test_the_hardware_row_names_every_hardware_profile() -> None:
    named = re.findall(r"`(\w+)`", _table()["Hardware profiles"])
    assert named == _hardware_profiles()


def test_the_table_states_no_hardware_figure() -> None:
    for label, value in _table().items():
        assert not re.search(r"\d+\s*(CPUs?|cores?|[GT]B)\b", value, re.IGNORECASE), f"{label}: {value}"
