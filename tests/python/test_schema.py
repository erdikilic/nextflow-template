"""nextflow_schema.json agrees with the declared parameters, the repository's group order and the switch rule."""

from __future__ import annotations

import json

import check_project

SCHEMA = json.loads((check_project.ROOT / "nextflow_schema.json").read_text())
PROPERTIES = check_project.schema_properties(SCHEMA)

# Booleans outside the three switch prefixes: the template's generic options.
GENERIC_BOOLEANS = {"help", "help_full", "show_hidden", "monochrome_logs", "version"}


def test_the_project_check_passes() -> None:
    assert check_project.problems() == []


def test_groups_follow_the_repository_order_with_generic_options_last() -> None:
    keys = list(SCHEMA["$defs"])
    assert check_project.group_order_problems(SCHEMA) == []
    assert keys[-1] == "generic_options"


def test_a_group_out_of_order_is_reported() -> None:
    reordered = {"$defs": dict(reversed(list(SCHEMA["$defs"].items())))}
    assert check_project.group_order_problems(reordered) != []


def test_every_boolean_is_a_switch_that_defaults_to_false() -> None:
    for name, spec in PROPERTIES.items():
        if spec.get("type") != "boolean" or name in GENERIC_BOOLEANS:
            continue
        assert name.startswith(("skip_", "enable_", "save_")), f"--{name} is not a skip_, enable_ or save_ switch"
        assert spec.get("default", False) is False, f"--{name} defaults to true"


def test_every_parameter_is_described() -> None:
    assert [name for name, spec in PROPERTIES.items() if not spec.get("description", "").strip()] == []


def test_every_tool_option_sits_in_a_stage_group() -> None:
    for key, group in SCHEMA["$defs"].items():
        for name in group["properties"]:
            if name.endswith("_args"):
                assert key not in {"input_output_options", "max_job_request_options", "generic_options"}, name


def test_a_choice_list_differing_from_the_enum_is_reported() -> None:
    declared = check_project.script_parameters()
    checked = dict(check_project.checked_choices())
    assert check_project.choice_problems(SCHEMA, declared, checked) == []
    name = next(iter(checked))
    checked[name] = list(reversed(checked[name]))
    assert check_project.choice_problems(SCHEMA, declared, checked) != []


def test_the_help_prints_the_groups_in_schema_order(printed_help: str) -> None:
    titles = [group["title"] for group in SCHEMA["$defs"].values()]
    lines = printed_help.splitlines()
    positions = [lines.index(title) for title in titles]
    assert positions == sorted(positions)
