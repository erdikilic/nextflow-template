"""bin/task_tree.py names tasks as Nextflow does: by the include alias at every level of the call path."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import task_tree

TOOL = Path(task_tree.__file__)

MINI = {
    "nextflow.config": "manifest {\n    name = 'mini-flow'\n    version = '0.1.0'\n}\n",
    "workflows/mini_flow.nf": """
include { READS } from '../subworkflows/local/reads/main'
include { SPARE } from '../modules/local/spare/main'

workflow MINI_FLOW {
    main:
    READS(channel.of(1))   // SPARE(1) in a trailing comment
    /*
        SPARE(1)
    */
}
""",
    "subworkflows/local/reads/main.nf": """
include { PREPARE } from './prepare/main'
include { QC } from './qc'

workflow READS {
    take:
    samples
    main:
    QC(PREPARE(samples))
}
""",
    "subworkflows/local/reads/prepare/main.nf": """
include { READS_MERGE as MERGE } from '../../../../modules/local/reads/merge/main'

workflow PREPARE {
    take:
    samples
    main:
    MERGE(samples)
}
""",
    "subworkflows/local/reads/qc.nf": """
include { SEQKIT_STATS as RAW } from '../../../modules/local/seqkit/stats/main'
include { SEQKIT_STATS as MERGED } from '../../../modules/local/seqkit/stats/main'

workflow QC {
    take:
    samples
    main:
    RAW(samples)
    MERGED(samples)
}
""",
    "modules/local/reads/merge/main.nf": "process READS_MERGE {\n    script:\n    'true'\n}\n",
    "modules/local/seqkit/stats/main.nf": "process SEQKIT_STATS {\n    script:\n    'true'\n}\n",
    "modules/local/spare/main.nf": "process SPARE {\n    script:\n    'true'\n}\n",
}


@pytest.fixture
def mini(tmp_path: Path) -> Path:
    for relative, text in MINI.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


def test_flat_names_follow_the_aliases_through_folder_and_file_stages(mini: Path) -> None:
    rows, root = task_tree.rows_of(mini)
    assert root == "MINI_FLOW"
    assert [row.qualified for row in rows if row.kind == "process"] == [
        "MINI_FLOW:READS:PREPARE:MERGE",
        "MINI_FLOW:READS:QC:RAW",
        "MINI_FLOW:READS:QC:MERGED",
    ]


def test_an_included_step_called_only_in_comments_is_left_out(mini: Path) -> None:
    rows, _ = task_tree.rows_of(mini)
    assert "SPARE" not in {row.name for row in rows}


def test_the_alias_records_the_process_behind_it(mini: Path) -> None:
    rows, _ = task_tree.rows_of(mini)
    assert {row.name: row.module for row in rows if row.kind == "process"} == {
        "MERGE": "READS_MERGE",
        "RAW": "SEQKIT_STATS",
        "MERGED": "SEQKIT_STATS",
    }


def test_compact_puts_a_stages_steps_on_one_line(mini: Path) -> None:
    rows, root = task_tree.rows_of(mini)
    assert task_tree.compact(rows, root) == [
        "MINI_FLOW",
        "└─ READS",
        "   ├─ PREPARE ─ MERGE",
        "   └─ QC ─ RAW · MERGED",
    ]


def test_the_command_line_reads_another_root(mini: Path) -> None:
    result = subprocess.run(
        [sys.executable, str(TOOL), "--flat", "--root", str(mini)], capture_output=True, text=True, check=True
    )
    assert "MINI_FLOW:READS:QC:MERGED" in result.stdout.splitlines()
    assert "3 processes" in result.stderr


def test_a_missing_entry_workflow_fails(tmp_path: Path) -> None:
    (tmp_path / "nextflow.config").write_text("manifest {\n    name = 'absent'\n}\n")
    result = subprocess.run([sys.executable, str(TOOL), "--root", str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 1
    assert "ABSENT" in result.stderr
