# Recipes of the workflow; `just` with no argument lists them. The same names are
# pixi tasks, which run these recipes inside the locked environment
# (`pixi run check`). A recipe runs the tools on PATH. This file is the same in every
# workflow built from the template; a recipe whose files a repository lacks says so
# and passes, and a repository's own recipes live in `local.just`, imported where it
# exists.

set shell := ["bash", "-euo", "pipefail", "-c"]

import? 'local.just'

# `nextflow lint` walks the whole tree; -exclude replaces its default list, so the
# defaults are restated beside the environment and output folders.
nf_lint_exclude := "-exclude .git -exclude .lineage -exclude .nextflow -exclude .nf-test " + "-exclude nf-test.config -exclude work -exclude .pixi -exclude .venv -exclude null " + "-exclude results -exclude results_stub -exclude results_test"

# List the recipes
default:
    @just --list --unsorted

# Install the git hooks (pixi installs the environment itself)
setup:
    pre-commit install

# Run every pre-commit hook over every file
lint:
    pre-commit run --all-files

# Lint the Nextflow code for errors and deprecations
nf-lint:
    nextflow lint -o concise {{ nf_lint_exclude }} .

# Format the Nextflow code in its canonical style
nf-format:
    nextflow lint -format -spaces 4 {{ nf_lint_exclude }} .

# Format Markdown, YAML and JSON (prettier) and Python (ruff)
format:
    pre-commit run prettier --all-files || true
    ruff check --fix .
    ruff format .

# Check every component against the Nextflow module registry rules
module-validate:
    .github/scripts/validate-components.sh

# Check the schema, the generated files, and the words of the help and run summary
schema-check:
    #!/usr/bin/env bash
    set -euo pipefail
    bin/check_project.py
    bin/parameter_docs.py --check
    scratch="$(mktemp -d)"
    trap 'rm -rf "$scratch"' EXIT
    nextflow run . --help --help_full --show_hidden --monochrome_logs >"$scratch/help.txt"
    nextflow run . -profile test -preview --monochrome_logs --output_dir "$scratch/out" -work-dir "$scratch/work" >"$scratch/summary.txt"
    # Nextflow's own console lines ([WORKDIR], [SUCCESS], ...) are not the workflow's text.
    grep -hv '^\[[A-Z]*\]' "$scratch/help.txt" "$scratch/summary.txt" | bin/check_words.py -
    echo "help and run summary: no forbidden word"

# Every static check
check: lint nf-lint module-validate schema-check
    bin/check_containers.py --list >/dev/null
    bin/sync_helpers.py --check

# Run the Python suite
test-python *args:
    pytest {{ args }}

# Run the shell suite
test-shell *args:
    bats {{ args }} tests/shell

# Run the workflow on the test profile without its tools
stub *args:
    nextflow run . -profile test,docker -stub --output_dir results_stub {{ args }}

# Run the stub twice and fail on any task the second run did not take from the cache
test-resume *args:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ ! -x tests/resume/check_resume.sh ]]; then
        echo "test-resume: no tests/resume/check_resume.sh in this repository"
        exit 0
    fi
    tests/resume/check_resume.sh {{ args }}

# The gate of a change: the Python and shell suites, the stub run and the resume check
test: test-python test-shell stub test-resume

# Run the nf-test suite: components and workflow
test-nextflow *args:
    nf-test test {{ args }}

# Every static check and every suite
ci: check test test-nextflow

# Check that every image a run pulls exists in its registry
containers-check:
    bin/check_containers.py

# Check every Dockerfile under containers/ with `docker build --check`
dockerfile-check:
    #!/usr/bin/env bash
    set -euo pipefail
    shopt -s nullglob
    files=(containers/*/Dockerfile)
    if ((${#files[@]} == 0)); then
        echo "dockerfile-check: no containers/*/Dockerfile in this repository"
        exit 0
    fi
    for file in "${files[@]}"; do
        docker build --check -f "$file" "$(dirname "$file")"
    done

# Solve every module's environment.yml without installing it
conda-check:
    #!/usr/bin/env bash
    set -euo pipefail
    solver="$(command -v micromamba || command -v mamba || command -v conda || true)"
    if [[ -z "$solver" ]]; then
        echo "conda-check: needs micromamba, mamba or conda on PATH" >&2
        exit 1
    fi
    find modules -name environment.yml | sort | while read -r file; do
        echo "== $file"
        "$solver" create --dry-run --yes --name conda-check --file "$file" >/dev/null
    done

# Copy shared/helpers/ into every bundle that carries a helper (--check reports)
sync-helpers *args:
    bin/sync_helpers.py {{ args }}

# Write docs/parameters.md and run.env.example from the schema
parameter-docs:
    bin/parameter_docs.py
    bin/parameter_docs.py --env

# Print every qualified task name (--flat, --compact)
task-tree *args:
    bin/task_tree.py {{ args }}

# Parse the configuration under the test profile
config:
    nextflow config . -profile test >/dev/null && echo "config OK"

# Move the pre-commit hook pins to their latest releases
update:
    pre-commit autoupdate

# Remove run artifacts
clean:
    rm -rf work results results_stub results_test null .nextflow .nf-test .nf-test.log .lineage .pytest_cache
    rm -f .nextflow.log .nextflow.log.[0-9]*
