#!/usr/bin/env bats
# Tests of run.sh against a stub `nextflow` that prints its arguments. The generic
# cases read this repository's nextflow_schema.json; the switch and path rows read a
# fixture copy of run.sh beside a small schema.

setup_file() {
    REAL_NEXTFLOW="$(command -v nextflow || true)"
    export REAL_NEXTFLOW
}

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    WORK="$BATS_TEST_TMPDIR"
    mkdir -p "$WORK/stub" "$WORK/data"
    cat >"$WORK/stub/nextflow" <<'STUB'
#!/usr/bin/env bash
printf 'NEXTFLOW %s\n' "$*"
printf 'NXF_VER=%s\n' "${NXF_VER:-}"
printf 'PWD=%s\n' "$PWD"
STUB
    chmod +x "$WORK/stub/nextflow"
    PATH="$WORK/stub:$PATH"
    touch "$WORK/data/reads.fastq.gz"
    cd "$WORK" || return 1
    unset TARGET DATA_NAME PROFILE WORK_DIR RESUME RESUME_SESSION NXF_VER
}

# A copy of run.sh beside a schema holding a switch of each family, a path and a text
# parameter that takes a file or an inline value.
fixture() {
    local dir="$WORK/fixture"
    mkdir -p "$dir"
    cp "$REPO_ROOT/run.sh" "$dir/run.sh"
    cat >"$dir/nextflow.config" <<'CONFIG'
manifest {
    name = 'fixture-flow'
    version = '0.0.1'
    nextflowVersion = '>=26.10.6'
}
CONFIG
    cat >"$dir/nextflow_schema.json" <<'SCHEMA'
{"$defs": {"g": {"title": "G", "properties": {
  "input": {"type": "string", "format": "file-path"},
  "output_dir": {"type": "string", "format": "directory-path"},
  "skip_trimming": {"type": "boolean"},
  "enable_subsampling": {"type": "boolean"},
  "save_raw_reads": {"type": "boolean"},
  "ref_db": {"type": "string", "format": "path"},
  "design": {"type": "string"},
  "min_length": {"type": "integer"},
  "max_cpus": {"type": "integer"},
  "max_memory": {"type": "string"}
}}}}
SCHEMA
    printf '%s' "$dir/run.sh"
}

@test "help prints the header block without a target" {
    run bash "$REPO_ROOT/run.sh" --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"Usage: run.sh [options] [target]"* ]]
    [[ "$output" == *"Exit status"* ]]
}

@test "no target and no TARGET is a bad invocation" {
    run bash "$REPO_ROOT/run.sh" --dry-run
    [ "$status" -eq 2 ]
    [[ "$output" == *"TARGET is not set"* ]]
}

@test "a missing target cannot be run" {
    run bash "$REPO_ROOT/run.sh" --dry-run missing
    [ "$status" -eq 1 ]
    [[ "$output" == *"Target not found"* ]]
}

@test "TARGET from the environment is the target" {
    TARGET="$WORK/data/reads.fastq.gz" run bash "$REPO_ROOT/run.sh" --dry-run
    [ "$status" -eq 0 ]
    [[ "$output" == *"--input $WORK/data/reads.fastq.gz"* ]]
}

@test "a reads file is the input and results go beside it" {
    run bash "$REPO_ROOT/run.sh" --dry-run data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"--input $WORK/data/reads.fastq.gz"* ]]
    [[ "$output" == *"--output_dir $WORK/data/reads_output"* ]]
    [[ "$output" == *"-work-dir $WORK/data/reads_work"* ]]
    [[ "$output" == *"(dry run — not executing)"* ]]
}

@test "a run folder runs its pass folder, never its fail folder" {
    mkdir -p run/fastq_pass/barcode01 run/fastq_fail
    touch run/fastq_pass/barcode01/a.fastq.gz run/fastq_fail/b.fastq.gz
    run bash "$REPO_ROOT/run.sh" --dry-run run
    [ "$status" -eq 0 ]
    [[ "$output" == *"--input $WORK/run/fastq_pass"* ]]
    [[ "$output" == *"1 folder with data"* ]]
    [[ "$output" != *"--input $WORK/run/fastq_fail"* ]]
}

@test "DATA_NAME chooses a fail folder deliberately" {
    mkdir -p run/fastq_pass run/fastq_fail
    touch run/fastq_pass/a.fastq.gz run/fastq_fail/b.fastq.gz
    DATA_NAME=fastq_fail run bash "$REPO_ROOT/run.sh" --dry-run run
    [ "$status" -eq 0 ]
    [[ "$output" == *"--input $WORK/run/fastq_fail"* ]]
}

@test "several data folders stop the launch and are listed" {
    mkdir -p run/a_pass run/b_pass
    touch run/a_pass/a.fastq.gz run/b_pass/b.bam
    run bash "$REPO_ROOT/run.sh" --dry-run run
    [ "$status" -eq 1 ]
    [[ "$output" == *"several data folders"* ]]
    [[ "$output" == *"$WORK/run/a_pass"* ]]
}

@test "a DATA_NAME that is no folder cannot be run" {
    mkdir -p run/fastq_pass
    touch run/fastq_pass/a.fastq.gz
    DATA_NAME=missing run bash "$REPO_ROOT/run.sh" --dry-run run
    [ "$status" -eq 1 ]
}

@test "a folder with no data cannot be run" {
    mkdir -p empty/inner
    run bash "$REPO_ROOT/run.sh" --dry-run empty
    [ "$status" -eq 1 ]
}

@test "a samplesheet in the target folder wins over its reads" {
    mkdir -p run
    touch run/a.fastq.gz run/samplesheet.csv
    run bash "$REPO_ROOT/run.sh" --dry-run run
    [ "$status" -eq 0 ]
    [[ "$output" == *"--input $WORK/run/samplesheet.csv"* ]]
}

@test "settings files are parsed: comments, export, quotes, inline comments" {
    cat >s.env <<'ENV'
# a comment

export PROFILE=podman
MAX_CPUS="3"   # quoted
MAX_MEMORY='5.GB'
PUBLISH_DIR_MODE=link   # inline comment
ENV
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"-profile podman"* ]]
    [[ "$output" == *"--max_cpus 3"* ]]
    [[ "$output" == *"--max_memory 5.GB"* ]]
    [[ "$output" == *"--publish_dir_mode link"* ]]
    [[ "$output" == *"(3 parameters)"* ]]
}

@test "a malformed line stops the launch with its file and line" {
    printf 'PROFILE=docker\nnot a setting\n' >s.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [ "$status" -eq 2 ]
    [[ "$output" == *"s.env, line 2"* ]]
}

@test "an unclosed quote stops the launch" {
    printf 'MAX_MEMORY="5.GB\n' >s.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [ "$status" -eq 2 ]
}

@test "a key naming no parameter stops the launch" {
    printf 'NOT_A_PARAMETER=1\n' >s.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [ "$status" -eq 2 ]
    [[ "$output" == *"NOT_A_PARAMETER names no parameter"* ]]
}

@test "INPUT in a settings file is refused in favor of TARGET" {
    printf 'INPUT=data/reads.fastq.gz\n' >s.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [ "$status" -eq 2 ]
    [[ "$output" == *"use TARGET"* ]]
}

@test "an empty value keeps the workflow's default" {
    printf 'PUBLISH_DIR_MODE=\n' >s.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" != *"--publish_dir_mode"* ]]
}

@test "a value starting with a dash is given with =" {
    printf 'SEQUALI_ARGS=--adapter-file a.fa\n' >s.env
    bash -c "grep -q '\"sequali_args\"' '$REPO_ROOT/nextflow_schema.json'" || skip "no sequali_args in this schema"
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"--sequali_args=--adapter-file\\ a.fa"* ]]
}

@test "a relative path is read against the settings file's folder" {
    mkdir -p conf
    printf 'OUTPUT_DIR=out\n' >conf/s.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env conf/s.env data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"--output_dir $WORK/conf/out"* ]]
}

@test "a later settings file wins" {
    printf 'PROFILE=podman\n' >a.env
    printf 'PROFILE=apptainer\n' >b.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env a.env --env b.env data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"-profile apptainer"* ]]
}

@test "a parameter given after the target wins and is shown once" {
    printf 'PUBLISH_DIR_MODE=link\n' >s.env
    run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz --publish_dir_mode copy
    [ "$status" -eq 0 ]
    [[ "$output" == *"--publish_dir_mode copy"* ]]
    [[ "$output" != *"--publish_dir_mode link"* ]]
}

@test "a relative path after the target is read against the caller's folder" {
    run bash "$REPO_ROOT/run.sh" --dry-run data/reads.fastq.gz --output_dir here
    [ "$status" -eq 0 ]
    [[ "$output" == *"--output_dir $WORK/here"* ]]
}

@test "an unknown parameter after the target is a bad invocation" {
    run bash "$REPO_ROOT/run.sh" --dry-run data/reads.fastq.gz --not_a_parameter 1
    [ "$status" -eq 2 ]
}

@test "a parameter never comes from the environment; a launcher key does" {
    PUBLISH_DIR_MODE=link PROFILE=podman run bash "$REPO_ROOT/run.sh" --dry-run data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" != *"--publish_dir_mode"* ]]
    [[ "$output" == *"-profile podman"* ]]
}

@test "the environment wins over a settings file, the command line over both" {
    printf 'PROFILE=podman\n' >s.env
    PROFILE=apptainer run bash "$REPO_ROOT/run.sh" --dry-run --env s.env data/reads.fastq.gz
    [[ "$output" == *"-profile apptainer"* ]]
    PROFILE=apptainer run bash "$REPO_ROOT/run.sh" --dry-run --env s.env --profile conda data/reads.fastq.gz
    [[ "$output" == *"-profile conda"* ]]
}

@test "resume is on by default, off on request, and takes a session" {
    run bash "$REPO_ROOT/run.sh" --dry-run data/reads.fastq.gz
    [[ "$output" == *"-resume"* ]]
    run bash "$REPO_ROOT/run.sh" --dry-run --no-resume data/reads.fastq.gz
    [[ "$output" != *"-resume"* ]]
    run bash "$REPO_ROOT/run.sh" --dry-run --resume=abc123 data/reads.fastq.gz
    [[ "$output" == *"-resume abc123"* ]]
}

@test "an option without its value is a bad invocation" {
    run bash "$REPO_ROOT/run.sh" --env
    [ "$status" -eq 2 ]
    run bash "$REPO_ROOT/run.sh" --profile
    [ "$status" -eq 2 ]
}

@test "the plan names the workflow and its Nextflow floor" {
    name="$(sed -n "/^manifest/,/^}/s/^[[:space:]]*name[[:space:]]*=[[:space:]]*'\([^']*\)'.*/\1/p" "$REPO_ROOT/nextflow.config")"
    run bash "$REPO_ROOT/run.sh" --dry-run data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "${lines[0]}" == "── $name "* ]]
    [[ "$output" == *"nextflow  : 26."* ]]
}

@test "the manifest name read by the launcher is the one Nextflow reads" {
    [ -n "$REAL_NEXTFLOW" ] || skip "nextflow is not on PATH"
    expected="$("$REAL_NEXTFLOW" config -flat "$REPO_ROOT" 2>/dev/null | sed -n "s/^manifest.name = '\(.*\)'$/\1/p")"
    run bash "$REPO_ROOT/run.sh" --dry-run data/reads.fastq.gz
    [[ "${lines[0]}" == "── $expected "* ]]
}

@test "NXF_VER is the manifest floor unless the caller set it" {
    run bash "$REPO_ROOT/run.sh" --no-resume data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"NXF_VER=26."* ]]
    NXF_VER=99.1.0 run bash "$REPO_ROOT/run.sh" --no-resume data/reads.fastq.gz
    [[ "$output" == *"NXF_VER=99.1.0"* ]]
}

@test "the launch runs Nextflow from the clone" {
    run bash "$REPO_ROOT/run.sh" data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"NEXTFLOW run $REPO_ROOT/main.nf"* ]]
    [[ "$output" == *"PWD=$REPO_ROOT"* ]]
}

@test "the launch without nextflow on PATH is a missing prerequisite" {
    mkdir -p tools
    for tool in bash python3 sed awk find sort head cut dirname basename cat df nproc getconf seq wc grep; do
        path="$(command -v "$tool" || true)"
        [ -z "$path" ] || ln -s "$path" "tools/$tool"
    done
    PATH="$WORK/tools" run "$WORK/tools/bash" "$REPO_ROOT/run.sh" data/reads.fastq.gz
    [ "$status" -eq 3 ]
    [[ "$output" == *"nextflow is not on PATH"* ]]
}

@test "the generated run.env.example passes a dry run" {
    run bash "$REPO_ROOT/run.sh" --dry-run --env "$REPO_ROOT/run.env.example" data/reads.fastq.gz
    [ "$status" -eq 0 ]
}

@test "the plan lists the switches and paths a run sets" {
    launcher="$(fixture)"
    printf 'SKIP_TRIMMING=true\nREF_DB=missing.db\n' >s.env
    run bash "$launcher" --dry-run --env s.env data/reads.fastq.gz --enable_subsampling true
    [ "$status" -eq 0 ]
    [[ "$output" == *"── fixture-flow 0.0.1 "* ]]
    [[ "$output" == *"skipping  : trimming"* ]]
    [[ "$output" == *"enabled   : subsampling"* ]]
    [[ "$output" == *"paths     : ref_db"* ]]
    [[ "$output" == *"--ref_db $WORK/missing.db"* ]]
    [[ "$output" == *"does not exist"* ]]
}

@test "a text value naming a file is read against the caller's folder, another stays as given" {
    launcher="$(fixture)"
    printf 'g\n' >design.tsv
    run bash "$launcher" --dry-run data/reads.fastq.gz --design design.tsv
    [ "$status" -eq 0 ]
    [[ "$output" == *"--design $WORK/design.tsv"* ]]
    run bash "$launcher" --dry-run data/reads.fastq.gz --design=design.tsv
    [[ "$output" == *"--design=$WORK/design.tsv"* ]]
    run bash "$launcher" --dry-run data/reads.fastq.gz --design 'X=A,B;Y=A,B,C'
    [ "$status" -eq 0 ]
    [[ "$output" == *"--design X=A\\,B\\;Y=A\\,B\\,C"* ]]
}

@test "a text value naming a file is read against the settings file's folder" {
    launcher="$(fixture)"
    mkdir -p conf
    printf 'g\n' >conf/design.tsv
    printf 'DESIGN=design.tsv\n' >conf/s.env
    run bash "$launcher" --dry-run --env conf/s.env data/reads.fastq.gz
    [ "$status" -eq 0 ]
    [[ "$output" == *"--design $WORK/conf/design.tsv"* ]]
}
