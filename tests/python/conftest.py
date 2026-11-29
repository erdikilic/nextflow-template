"""Shared fixtures of the Python suite: import paths, and the help and run summary as printed.

bin/, shared/, shared/helpers/ and every module's resources/usr/bin/ go on sys.path,
so a test imports a tool or a bundle script by its module name.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

for folder in [
    REPO_ROOT / "bin",
    REPO_ROOT / "shared",
    REPO_ROOT / "shared" / "helpers",
    *sorted(REPO_ROOT.glob("modules/local/**/resources/usr/bin")),
]:
    if folder.is_dir() and str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


def _nextflow(*args: str) -> str:
    result = subprocess.run(
        ["nextflow", "run", ".", *args, "--monochrome_logs"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    # Nextflow's own console lines ([WORKDIR], [SUCCESS], ...) are not the workflow's text.
    return "\n".join(line for line in result.stdout.splitlines() if not line.startswith("["))


@pytest.fixture(scope="session")
def printed_help() -> str:
    """`--help --help_full --show_hidden` as printed; the test is skipped without Nextflow."""
    if not shutil.which("nextflow"):
        pytest.skip("nextflow is not on PATH")
    return _nextflow("--help", "--help_full", "--show_hidden")


@pytest.fixture(scope="session")
def printed_summary(tmp_path_factory: pytest.TempPathFactory) -> str:
    """The banner and run summary of a `-preview` run on the test profile."""
    if not shutil.which("nextflow"):
        pytest.skip("nextflow is not on PATH")
    scratch = tmp_path_factory.mktemp("preview")
    return _nextflow(
        "-profile", "test", "-preview", "--output_dir", str(scratch / "out"), "-work-dir", str(scratch / "work")
    )
