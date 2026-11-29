#!/usr/bin/env bash
# Run the stub workflow twice, the second under -resume, and fail on any task the second
# run did not take from the cache, or on one task name and tag held under two hashes.
#
# Usage: tests/resume/check_resume.sh [directory]
#   directory  where the runs, their work directory and logs are kept; a new
#              temporary directory when omitted
#
# A repository sets the stub's parameters and adds its own scenarios in
# tests/resume/check_resume_extra.sh, sourced before the first run with `repo`, `dir`,
# `stub_args`, `launch`, `unique_tasks`, `not_cached` and `reran_tasks` in scope. It may
# fill the array `stub_args` and define `resume_scenarios`, run after the second run.

set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo=$(cd "$here/../.." && pwd)
dir=${1:-$(mktemp -d)}
mkdir -p "$dir"
dir=$(cd "$dir" && pwd)
stub_args=()

printf "trace.fields = 'name,status,hash'\ntrace.overwrite = true\n" >"$dir/trace.config"

# Runs the stub into <dir>/<run>, its log <dir>/<run>.log with the task hashes.
# Usage: launch <run> [Nextflow arguments...]
launch() {
    local run=$1
    shift
    echo "Running the stub workflow ($run)"
    if ! (cd "$dir" && nextflow run "$repo/main.nf" \
        -ansi-log false \
        -profile test \
        -stub-run \
        -c "$repo/tests/nextflow.config" \
        -c "$dir/trace.config" \
        --output_dir "$dir/$run" \
        -dump-hashes json \
        "${stub_args[@]}" \
        "$@") >"$dir/$run.log" 2>&1; then
        tail -n 40 "$dir/$run.log"
        echo "The $run run failed; its log is $dir/$run.log" >&2
        exit 1
    fi
}

# Fails where one task name and tag appears in a run's trace under more than one hash.
# Usage: unique_tasks <run> [directory holding the run, $dir when omitted]
unique_tasks() {
    local repeated
    repeated=$(awk -F'\t' 'NR > 1 && $2 != "FAILED" && $2 != "ABORTED" { print $1 "\t" $3 }' \
        "${2:-$dir}/$1/workflow_info/execution_trace.txt" | sort -u | cut -f1 | uniq -d)
    if [ -n "$repeated" ]; then
        echo "The $1 run ran these tasks more than once under one name:" >&2
        printf '%s\n' "$repeated" >&2
        exit 1
    fi
}

# The tasks of a run not taken from the cache, one `name<TAB>status<TAB>hash` per line.
# Usage: not_cached <run> [directory holding the run, $dir when omitted]
not_cached() {
    awk -F'\t' 'NR > 1 && $2 != "CACHED"' "${2:-$dir}/$1/workflow_info/execution_trace.txt"
}

# Fails naming every task on stdin, with the inputs whose hash changed.
# Usage: reran_tasks <run> <run it resumed> <what changed> [directory] < task lines
reran_tasks() {
    local offending base=${4:-$dir}
    offending=$(cat)
    if [ -n "$offending" ]; then
        echo "$(printf '%s\n' "$offending" | wc -l) task(s) ran again after $3:" >&2
        printf '%s\n' "$offending" | cut -f1 | sed 's/^[^:]*://; s/ (.*//' | sort | uniq -c | sort -rn >&2
        python3 "$here/hash_diff.py" "$base/$2.log" "$base/$1.log" >&2
        echo "The runs and their hash dumps are in $base" >&2
        exit 1
    fi
}

extra="$here/check_resume_extra.sh"
if [[ -f "$extra" ]]; then
    # shellcheck source=/dev/null
    source "$extra"
fi

# First and second runs: the same input, the second under -resume into another --output_dir.
launch first
unique_tasks first
launch second -resume
unique_tasks second

total=$(awk 'NR > 1' "$dir/second/workflow_info/execution_trace.txt" | wc -l)
if [ "$total" -eq 0 ]; then
    echo "The second run recorded no tasks; its trace is $dir/second/workflow_info/execution_trace.txt" >&2
    exit 1
fi
not_cached second | reran_tasks second first "a resume with nothing changed"
echo "All $total tasks were taken from the cache under -resume."

if declare -F resume_scenarios >/dev/null; then
    resume_scenarios
fi
