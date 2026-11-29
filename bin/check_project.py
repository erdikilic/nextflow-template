#!/usr/bin/env python3
"""Check the repository facts that no linter sees.

- The version is the same in manifest.version, pyproject.toml and the README badge.
- Every declared parameter (the params block of main.nf and of nextflow.config) is a
  property of nextflow_schema.json, and every property is a declared parameter.
- Each typed parameter's schema type matches its declared type.
- The `$defs` groups are a subsequence of `groups` in the `[tool.check_project]` table of
  pyproject.toml, in that order: the repository's own parameter groups.
- Every choice the schema lists in `enum` is the list the workflow checks: a
  `checkChoice` or `checkList` call for a parameter of main.nf; Nextflow's own list
  for publish_dir_mode.
- Every script in bin/ and in a module's resources/usr/bin/ is executable and opens
  with a shebang, and no bundle holds a symlink.

Usage: bin/check_project.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Schema type of each declared Nextflow type.
SCHEMA_TYPES = {
    "Boolean": "boolean",
    "Integer": "integer",
    "Float": "number",
    "String": "string",
    "Path": "string",
    "MemoryUnit": "string",
    "Duration": "string",
}

# The copy modes Nextflow accepts for workflow.output.mode; it refuses any other
# value before a task starts.
PUBLISH_MODES = ["symlink", "rellink", "link", "copy", "copyNoFollow", "move"]

CHOICE_CALL = re.compile(r"check(Choice|List)\(\s*'([a-z0-9_]+)'\s*,[^\[]*\[([^\]]*)\]", re.DOTALL)


def block(text: str, opening: str) -> str:
    """The body of the first top-level block opened by `opening {`."""
    match = re.search(rf"(?m)^{opening}\s*\{{", text)
    if not match:
        return ""
    depth = 1
    position = match.end()
    while position < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[position], 0)
        position += 1
    return text[match.end() : position - 1]


def script_parameters(root: Path = ROOT) -> dict[str, str]:
    """Typed parameters of the params block of main.nf: name -> type, without `?`."""
    body = block((root / "main.nf").read_text(), "params")
    found = re.findall(r"(?m)^\s{4}([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([A-Za-z<>, ]+?)\??\s*(?:=.*)?$", body)
    return {name: kind.strip() for name, kind in found}


def config_parameters(root: Path = ROOT) -> set[str]:
    """Parameters assigned in the top-level params block of nextflow.config."""
    body = block((root / "nextflow.config").read_text(), "params")
    return set(re.findall(r"(?m)^\s{4}([A-Za-z_][A-Za-z0-9_]*)\s*=", body))


def schema_properties(schema: dict) -> dict[str, dict]:
    return {
        name: spec for group in schema.get("$defs", {}).values() for name, spec in group.get("properties", {}).items()
    }


def schema_type_problems(schema: dict, declared: dict[str, str]) -> list[str]:
    problems = []
    properties = schema_properties(schema)
    for name, kind in sorted(declared.items()):
        if name not in properties:
            continue
        expected = "string" if kind.startswith("Channel") else SCHEMA_TYPES.get(kind)
        found = properties[name].get("type")
        found_types = found if isinstance(found, list) else [found]
        if expected and expected not in found_types:
            problems.append(f"--{name} is declared {kind} but typed {found} in nextflow_schema.json")
    return problems


def group_order(root: Path = ROOT) -> list[str]:
    """The parameter groups of the repository, in order: `groups` of `[tool.check_project]` in pyproject.toml."""
    tables = tomllib.loads((root / "pyproject.toml").read_text()).get("tool", {})
    return list(tables.get("check_project", {}).get("groups", []))


def group_order_problems(schema: dict, order: list[str] | None = None) -> list[str]:
    order = group_order() if order is None else order
    if not order:
        return ["pyproject.toml lists no groups under [tool.check_project]"]
    keys = list(schema.get("$defs", {}))
    unknown = [key for key in keys if key not in order]
    if unknown:
        return [f"$defs groups missing from [tool.check_project] groups: {', '.join(unknown)}"]
    positions = [order.index(key) for key in keys]
    if positions != sorted(positions):
        return ["$defs groups are not in the order of [tool.check_project] groups: " + ", ".join(keys)]
    return []


def checked_choices(root: Path = ROOT) -> dict[str, list[str]]:
    """Parameter -> allowed list of every checkChoice and checkList call in the Nextflow code."""
    found: dict[str, list[str]] = {}
    for path in sorted(root.rglob("*.nf")):
        if any(part in {".nextflow", ".pixi", "work", ".nf-test"} for part in path.parts):
            continue
        for _kind, name, items in CHOICE_CALL.findall(path.read_text()):
            found[name] = re.findall(r"'([^']*)'", items)
    return found


def choice_problems(schema: dict, declared: dict[str, str], checked: dict[str, list[str]]) -> list[str]:
    problems = []
    properties = schema_properties(schema)
    for name, spec in sorted(properties.items()):
        if "enum" not in spec:
            continue
        allowed = [str(value) for value in spec["enum"]]
        if name == "publish_dir_mode":
            if allowed != PUBLISH_MODES:
                problems.append(f"--publish_dir_mode enum differs from Nextflow's modes: {PUBLISH_MODES}")
        elif name not in checked:
            problems.append(f"--{name} has an enum in nextflow_schema.json but no checkChoice or checkList call")
        elif checked[name] != allowed:
            problems.append(f"--{name}: the checked list {checked[name]} differs from the schema enum {allowed}")
    for name in sorted(set(checked) - set(properties)):
        problems.append(f"checkChoice or checkList names --{name}, which nextflow_schema.json does not hold")
    return problems


def script_problems(root: Path = ROOT) -> list[str]:
    """bin/ scripts and module scripts: executable, with a shebang; no symlink in a bundle."""
    problems = []
    candidates = [
        path for path in sorted((root / "bin").glob("*")) if path.is_file() and path.suffix in {".py", ".sh", ".R", ""}
    ]
    for bundle in sorted((root / "modules").rglob("resources/usr/bin")):
        for path in sorted(bundle.iterdir()):
            if path.is_symlink():
                problems.append(f"{path.relative_to(root)} is a symlink; a run fails on a symlink in a bundle")
            elif path.is_file():
                candidates.append(path)
    for path in candidates:
        relative = path.relative_to(root)
        source = path.read_bytes()
        if path.parent.name == "bin" and path.suffix == ".py" and b"__main__" not in source:
            continue
        if not os.access(path, os.X_OK):
            problems.append(f"{relative} is not executable (git update-index --chmod=+x)")
        if not source.startswith(b"#!"):
            problems.append(f"{relative} has no shebang")
    return problems


def version_problems(root: Path = ROOT) -> list[str]:
    manifest = block((root / "nextflow.config").read_text(), "manifest")
    found = re.search(r"(?m)^\s*version\s*=\s*['\"]([^'\"]+)['\"]", manifest)
    if not found:
        return ["manifest.version is missing from nextflow.config"]
    version = found.group(1)
    problems = []
    project_version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    if project_version != version:
        problems.append(f"pyproject.toml version {project_version} differs from manifest.version {version}")
    badge = re.escape(version.replace("-", "--").replace("_", "__"))
    if not re.search(rf"version-{badge}-", (root / "README.md").read_text()):
        problems.append(f"the README version badge does not show manifest.version {version}")
    return problems


def problems(root: Path = ROOT) -> list[str]:
    schema = json.loads((root / "nextflow_schema.json").read_text())
    declared = script_parameters(root)
    configured = config_parameters(root)
    properties = set(schema_properties(schema))
    found = version_problems(root)
    missing = sorted((set(declared) | configured) - properties)
    if missing:
        found.append("parameters missing from nextflow_schema.json: " + ", ".join(missing))
    undeclared = sorted(properties - set(declared) - configured)
    if undeclared:
        found.append("schema properties declared as no parameter: " + ", ".join(undeclared))
    found += schema_type_problems(schema, declared)
    found += group_order_problems(schema, group_order(root))
    found += choice_problems(schema, declared, checked_choices(root))
    found += script_problems(root)
    return found


def main() -> int:
    found = problems()
    for problem in found:
        print(f"ERROR: {problem}", file=sys.stderr)
    if found:
        return 1
    print("Version, parameters, schema groups, choices and scripts agree.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
