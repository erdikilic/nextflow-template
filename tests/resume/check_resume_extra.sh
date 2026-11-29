#!/usr/bin/env bash
# Give tests/resume/check_resume.sh the bundled samplesheet, its FASTQs read from the
# repository, since the stub runs from the check's own directory.
#
# Usage: sourced by tests/resume/check_resume.sh, with `repo`, `dir` and `stub_args` in scope.
# shellcheck disable=SC2034,SC2154

sed "s|,assets/|,$repo/assets/|" "$repo/assets/examples/samplesheet.csv" >"$dir/samplesheet.csv"
stub_args=(--input "$dir/samplesheet.csv")
