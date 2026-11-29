#!/usr/bin/env bash
# Check a finished run's output folder: the trace, the run record, the published files.
#
# Usage: bin/check_run.sh <outdir>
#
# Sections: every task of the latest trace completed or cached; versions.yml and
# params.json in workflow_info/; no empty published document, table or FASTQ; no
# published log. A repository adds the sections of its own layout (sample folders,
# reports) in bin/check_run_extra.sh, sourced at the end with `outdir`, `info`,
# `section`, `param` and `rc` in scope. Exit status 0 when every check passes,
# 1 otherwise.
set -uo pipefail

if [[ $# -ne 1 || ! -d "$1" ]]; then
    echo "Usage: bin/check_run.sh <outdir>" >&2
    exit 1
fi

outdir="${1%/}"
info="$outdir/workflow_info"
params_json="$info/params.json"
rc=0

section() { printf '\n== %s ==\n' "$1"; }

# The value of a top-level key of params.json, empty when absent; for the sections
# of bin/check_run_extra.sh.
# shellcheck disable=SC2329
param() {
    [[ -s "$params_json" ]] || return 0
    python3 -I -c 'import json, sys; value = json.load(open(sys.argv[1])).get(sys.argv[2]); print("" if value is None else str(value).lower())' "$params_json" "$1"
}

section "Execution trace"
trace="$info/execution_trace.txt"
if [[ ! -f "$trace" ]]; then
    trace="$(find "$outdir/execution_reports" -maxdepth 1 -name 'execution_trace_*.txt' -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -n 1 | cut -d' ' -f2-)"
fi
if [[ -n "$trace" && -f "$trace" ]]; then
    # A task the trace lists both in flight and completed counts as completed.
    failed="$(awk -F'\t' 'NR == 1 { for (i = 1; i <= NF; i++) { if ($i == "status") s = i; if ($i == "name") n = i; if ($i == "exit") e = i } next }
        $s == "COMPLETED" || $s == "CACHED" { done[$n] = 1; next }
        { bad[$n] = sprintf("%-10s exit=%-4s %s", $s, $e, $n) }
        END { for (task in bad) if (!(task in done)) print bad[task] }' "$trace" | sort)"
    if [[ -n "$failed" ]]; then
        printf 'Tasks that did not complete:\n%s\n' "$failed" >&2
        rc=1
    else
        printf 'Every task in %s completed or was cached.\n' "${trace#"$outdir"/}"
    fi
else
    printf 'No execution trace under %s.\n' "$outdir" >&2
    rc=1
fi

section "Run record"
for record in versions.yml params.json; do
    if [[ -s "$info/$record" ]]; then
        printf '%s present.\n' "workflow_info/$record"
    else
        printf 'workflow_info/%s is missing or empty.\n' "$record" >&2
        rc=1
    fi
done

section "Empty files"
empty="$(find "$outdir" -type f \( -name '*.pdf' -o -name '*.xlsx' -o -name '*.html' -o -name '*.tsv' -o -name '*.fastq.gz' \) -empty -print | sort)"
if [[ -n "$empty" ]]; then
    printf 'Empty published files:\n%s\n' "$empty" >&2
    rc=1
else
    printf 'No empty document, table or FASTQ.\n'
fi

section "Logs"
logs="$(find "$outdir" -type f -name '*.log' -print | sort)"
if [[ -n "$logs" ]]; then
    printf 'Published log files:\n%s\n' "$logs" >&2
    rc=1
else
    printf 'No log file published.\n'
fi

extra="$(dirname "${BASH_SOURCE[0]}")/check_run_extra.sh"
if [[ -f "$extra" ]]; then
    # shellcheck source=/dev/null
    source "$extra"
fi

exit "$rc"
