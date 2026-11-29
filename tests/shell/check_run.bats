#!/usr/bin/env bats
# Tests of bin/check_run.sh on output folders built in the test's scratch folder.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    OUT="$BATS_TEST_TMPDIR/out"
    mkdir -p "$OUT/workflow_info"
    printf 'task_id\thash\tnative_id\tname\tstatus\texit\n1\tab/cd\t1\tWF:A:B (s1)\tCOMPLETED\t0\n2\tef/gh\t2\tWF:A:C (s1)\tCACHED\t0\n' \
        >"$OUT/workflow_info/execution_trace.txt"
    printf 'WF:A:B:\n  tool: 1.0\n' >"$OUT/workflow_info/versions.yml"
    printf '{"output_dir": "out"}\n' >"$OUT/workflow_info/params.json"
}

check() {
    run bash "$REPO_ROOT/bin/check_run.sh" "$OUT"
}

@test "a complete run passes" {
    check
    [ "$status" -eq 0 ]
    [[ "$output" == *"completed or was cached"* ]]
}

@test "a usage error without an output folder" {
    run bash "$REPO_ROOT/bin/check_run.sh"
    [ "$status" -eq 1 ]
    [[ "$output" == *"Usage"* ]]
}

@test "a failed task fails the check" {
    printf '3\tij/kl\t3\tWF:A:D (s2)\tFAILED\t1\n' >>"$OUT/workflow_info/execution_trace.txt"
    check
    [ "$status" -eq 1 ]
    [[ "$output" == *"WF:A:D (s2)"* ]]
}

@test "a task the trace lists in flight and completed passes" {
    printf '3\tab/cd\t1\tWF:A:B (s1)\tSUBMITTED\t-\n' >>"$OUT/workflow_info/execution_trace.txt"
    check
    [ "$status" -eq 0 ]
}

@test "the trace of an execution_reports folder is read when workflow_info holds none" {
    mkdir -p "$OUT/execution_reports"
    mv "$OUT/workflow_info/execution_trace.txt" "$OUT/execution_reports/execution_trace_2026.txt"
    check
    [ "$status" -eq 0 ]
}

@test "a missing run record fails the check" {
    rm "$OUT/workflow_info/params.json"
    check
    [ "$status" -eq 1 ]
    [[ "$output" == *"params.json is missing"* ]]
}

@test "an empty published table fails the check" {
    mkdir -p "$OUT/qc"
    touch "$OUT/qc/s1.stats.tsv"
    check
    [ "$status" -eq 1 ]
    [[ "$output" == *"s1.stats.tsv"* ]]
}

@test "bin/check_run_extra.sh adds sections that read params.json and set the status" {
    mkdir -p "$BATS_TEST_TMPDIR/bin"
    cp "$REPO_ROOT/bin/check_run.sh" "$BATS_TEST_TMPDIR/bin/"
    cat >"$BATS_TEST_TMPDIR/bin/check_run_extra.sh" <<'EXTRA'
section "Extra"
printf 'output_dir=%s\n' "$(param output_dir)"
rc=1
EXTRA
    run bash "$BATS_TEST_TMPDIR/bin/check_run.sh" "$OUT"
    [ "$status" -eq 1 ]
    [[ "$output" == *"== Extra =="* ]]
    [[ "$output" == *"output_dir=out"* ]]
}

@test "a published log fails the check" {
    printf 'log\n' >"$OUT/workflow_info/run.log"
    check
    [ "$status" -eq 1 ]
    [[ "$output" == *"run.log"* ]]
}
