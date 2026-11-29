"""bin/rename_template.py renames a copy of the repository and leaves it lint-clean."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rename_template

ROOT = Path(__file__).resolve().parents[2]
NEW = "long-read-example"
OLD_FORMS = ("nextflow-template", "NEXTFLOW_TEMPLATE", "nextflow_template")

pytestmark = pytest.mark.skipif(
    not (ROOT / "workflows" / "nextflow_template.nf").is_file(), reason="the repository carries its own name"
)


def tracked(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("the repository is not a git checkout")
    return [item for item in result.stdout.split("\0") if item]


def copy_repository(target: Path) -> Path:
    """The tracked and unignored files of the repository, copied into a fresh git index under target."""
    if not shutil.which("git"):
        pytest.skip("git is not on PATH")
    for relative in tracked(ROOT):
        source = ROOT / relative
        if not source.exists() and not source.is_symlink():
            continue
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination, follow_symlinks=False)
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    subprocess.run(["git", "-C", str(target), "add", "-A"], check=True)
    return target


def run_renamer(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(root / "bin" / "rename_template.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def digest(root: Path) -> str:
    total = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if ".git" not in p.relative_to(root).parts):
        total.update(path.relative_to(root).as_posix().encode())
        if path.is_file() and not path.is_symlink():
            total.update(path.read_bytes())
    return total.hexdigest()


def nextflow_floor_met() -> bool:
    """Whether the nextflow on PATH is at least the manifest's nextflowVersion."""
    if not shutil.which("nextflow"):
        return False
    printed = subprocess.run(["nextflow", "-version"], capture_output=True, text=True, check=False).stdout
    found = re.search(r"version (\d+)\.(\d+)\.(\d+)", printed)
    floor = re.search(r"nextflowVersion\s*=\s*'!?>=(\d+)\.(\d+)\.(\d+)'", (ROOT / "nextflow.config").read_text())
    if not found or not floor:
        return False
    return tuple(map(int, found.groups())) >= tuple(map(int, floor.groups()))


@pytest.fixture(scope="module")
def renamed(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    root = copy_repository(tmp_path_factory.mktemp("renamed"))
    result = run_renamer(root, NEW)
    assert result.returncode == 0, result.stderr
    return root, result.stdout


@pytest.mark.parametrize("name", ["My-workflow", "1workflow", "my_workflow", "-workflow", "", "nextflow-template"])
def test_a_name_outside_the_pattern_is_refused(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert rename_template.main(["--", name]) == 2
    assert "rename_template:" in capsys.readouterr().err


def test_the_forms_of_a_name() -> None:
    assert rename_template.forms("my-workflow") == {
        "hyphen": "my-workflow",
        "upper": "MY_WORKFLOW",
        "snake": "my_workflow",
    }


def test_a_dry_run_lists_the_changes_and_writes_nothing(tmp_path: Path) -> None:
    root = copy_repository(tmp_path / "dry")
    before = digest(root)
    result = run_renamer(root, "--dry-run", NEW)
    assert result.returncode == 0, result.stderr
    assert "renamed   workflows/nextflow_template.nf -> workflows/long_read_example.nf" in result.stdout
    assert "rewrote   nextflow.config" in result.stdout
    assert "would change" in result.stdout
    assert digest(root) == before


def test_no_form_of_the_old_name_is_left_outside_the_kept_files(renamed: tuple[Path, str]) -> None:
    root, _ = renamed
    kept = rename_template.pinned(root) | rename_template.KEPT
    left: list[str] = []
    for relative in rename_template.listed_files(root):
        if any(form in relative.as_posix() for form in OLD_FORMS):
            left.append(f"{relative} (file name)")
        path = root / relative
        if relative in kept or path.is_symlink():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        left.extend(f"{relative}: {form}" for form in OLD_FORMS if form in text)
    assert not left, "the old name is left in:\n" + "\n".join(left)


def test_the_renamed_parts_carry_the_new_name(renamed: tuple[Path, str]) -> None:
    root, printed = renamed
    assert (root / "workflows" / "long_read_example.nf").is_file()
    assert not (root / "workflows" / "nextflow_template.nf").exists()
    assert "name = 'long-read-example'" in (root / "nextflow.config").read_text()
    assert '"name": "long-read-example"' in (root / ".devcontainer" / "devcontainer.json").read_text()
    assert "include { LONG_READ_EXAMPLE } from './workflows/long_read_example'" in (root / "main.nf").read_text()
    assert "renamed   workflows/nextflow_template.nf -> workflows/long_read_example.nf" in printed


def test_the_pinned_shared_files_keep_their_bytes(renamed: tuple[Path, str]) -> None:
    root, _ = renamed
    for relative in sorted(rename_template.pinned(root)):
        source = ROOT / relative
        if source.is_file():
            assert (root / relative).read_bytes() == source.read_bytes(), relative


@pytest.mark.skipif(not nextflow_floor_met(), reason="nextflow at the manifest's floor is not on PATH")
def test_the_renamed_copy_passes_nextflow_lint(renamed: tuple[Path, str]) -> None:
    root, _ = renamed
    result = subprocess.run(
        [
            "nextflow",
            "lint",
            "-o",
            "concise",
            "-exclude",
            ".git",
            "-exclude",
            ".nextflow",
            "-exclude",
            "nf-test.config",
            ".",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
