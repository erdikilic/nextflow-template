"""docs/parameters.md and run.env.example are the generator's output, and name every parameter."""

from __future__ import annotations

import json
import re

import parameter_docs

SCHEMA = json.loads(parameter_docs.SCHEMA.read_text())
LAUNCHER_KEYS = {"TARGET", "DATA_NAME", "PROFILE", "WORK_DIR", "RESUME", "RESUME_SESSION"}


def _properties() -> dict[str, dict]:
    return {name: spec for group in SCHEMA["$defs"].values() for name, spec in group["properties"].items()}


def test_the_page_is_the_generators_output() -> None:
    assert parameter_docs.PAGE.read_text() == parameter_docs.render_page(SCHEMA), (
        "docs/parameters.md is out of date; run bin/parameter_docs.py"
    )


def test_the_settings_file_is_the_generators_output() -> None:
    assert parameter_docs.ENV_FILE.read_text() == parameter_docs.render_env(SCHEMA), (
        "run.env.example is out of date; run bin/parameter_docs.py --env"
    )


def test_the_page_lists_every_parameter_in_schema_order() -> None:
    listed = re.findall(r"^\| `--([a-z0-9_]+)` \|", parameter_docs.PAGE.read_text(), re.MULTILINE)
    assert listed == list(_properties())


def test_the_settings_file_names_only_launcher_keys_and_parameters() -> None:
    keys = re.findall(r"^#? ?([A-Z][A-Z0-9_]*)=", parameter_docs.ENV_FILE.read_text(), re.MULTILINE)
    unknown = [key for key in keys if key not in LAUNCHER_KEYS and key.lower() not in _properties()]
    assert keys and unknown == []


def test_every_visible_parameter_has_a_settings_key() -> None:
    keys = set(re.findall(r"^#? ?([A-Z][A-Z0-9_]*)=", parameter_docs.ENV_FILE.read_text(), re.MULTILINE))
    visible = {
        name
        for name, spec in _properties().items()
        if not spec.get("hidden") and name not in parameter_docs.LAUNCHER_SET
    }
    assert sorted(visible - {key.lower() for key in keys}) == []


def test_defaults_print_as_the_docs_write_them() -> None:
    assert parameter_docs.default_cell({"type": "boolean"}) == "`false`"
    assert parameter_docs.default_cell({"type": "string", "default": ""}) == "`''`"
    assert parameter_docs.default_cell({"type": "integer", "description": "Minimum length, per platform."}) == (
        "per platform"
    )
    assert parameter_docs.description_cell({"description": "A switch", "hidden": True}) == "A switch. Hidden."


def test_the_input_guide_follows_its_table_as_written() -> None:
    guide = _properties()["input"]["help_text"]
    assert "\n" in guide
    assert f"### `--input`\n\n```text\n{guide}\n```\n" in parameter_docs.PAGE.read_text()
