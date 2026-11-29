#!/usr/bin/env bash
# Launch the workflow of this repository on real data.
#
# Usage: run.sh [options] [target] [-- or extra Nextflow arguments...]
#
# Options:
#   -h, --help          print this text and exit
#   --env FILE          read settings from FILE; repeatable, a later file wins; without it,
#                       run.env beside run.sh is read when present
#   --dry-run           print the plan and the command, then exit
#   --resume[=SESSION]  resume the latest run, or the session given (the default)
#   --no-resume         start afresh
#   --profile NAME      Nextflow profiles, e.g. docker,workstation (default: docker)
#   --                  pass everything after it to Nextflow unread
#
# target   a reads file, a folder (flat, barcode tree or run folder) or a samplesheet; TARGET
#          when none is given. A folder holding samplesheet.tsv or samplesheet.csv runs that
#          sheet; a run folder holding one data folder runs that folder; a *_fail folder is
#          chosen only when DATA_NAME names it.
# Anything after the target goes to Nextflow after the settings, so it wins; a --name it
# gives must be a workflow parameter.
#
# Settings: KEY=value lines, parsed and never sourced (run.env.example lists every key).
# The launcher keys TARGET, DATA_NAME, PROFILE, WORK_DIR, RESUME and RESUME_SESSION may also
# come from the environment, which wins over a file. Every other key is a workflow parameter
# in capitals: MAX_CPUS=8 becomes --max_cpus 8. A key naming no parameter stops the launch,
# an empty value keeps the workflow's default, and a relative path is read against the
# folder of the file that sets it. A path is the value of a parameter whose schema format
# is a path, or a value of another text parameter naming a file in that folder, so a
# parameter taking a file or an inline value reads the file from there.
#
# Results go beside the data: <run>/<name>_work and <run>/<name>_output.
#
# Exit status: 0 launched and succeeded, --help, or --dry-run; 1 the target cannot be run;
# 2 a bad invocation or settings file; 3 a missing prerequisite (Bash 4, python3,
# nextflow); any other value is Nextflow's own.
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
caller="$(pwd)"

usage() {
    sed -n '2,/^[^#]/p' "${BASH_SOURCE[0]}" | sed '$d; s/^# \{0,1\}//'
}

die() {
    local code=$1
    shift
    printf 'ERROR: %s\n' "$*" >&2
    exit "$code"
}

warn() {
    printf 'WARNING: %s\n' "$*" >&2
}

if ((BASH_VERSINFO[0] < 4)); then
    die 3 "run.sh needs Bash 4 or newer; pixi run launch supplies one."
fi
command -v python3 >/dev/null 2>&1 || die 3 "run.sh needs python3 on PATH."

# The workflow's name, version and Nextflow floor, from the manifest block.
manifest="$(sed -n '/^manifest[[:space:]]*{/,/^}/p' "$repo/nextflow.config")"
manifest_value() {
    sed -n "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*['\"]\\([^'\"]*\\)['\"].*/\\1/p" <<<"$manifest" | head -n 1
}
workflow_name="$(manifest_value name)"
workflow_version="$(manifest_value version)"
nextflow_floor="$(manifest_value nextflowVersion | sed 's/^[^0-9]*//')"

# Every parameter of the schema: name, type, format.
declare -A param_type param_format
while IFS=$'\t' read -r name kind format; do
    [[ -n "$name" ]] || continue
    param_type[$name]=$kind
    param_format[$name]=$format
done < <(python3 -I - "$repo/nextflow_schema.json" <<'PY'
import json
import sys

schema = json.load(open(sys.argv[1]))
for group in schema.get("$defs", {}).values():
    for name, spec in group.get("properties", {}).items():
        kind = spec.get("type", "")
        kind = kind[0] if isinstance(kind, list) else kind
        print(name, kind, spec.get("format", "") or "-", sep="\t")
PY
)

has_param() { [[ -n "${param_type[$1]+set}" ]]; }
is_path_param() { [[ "${param_format[$1]:-}" =~ ^(file-path|directory-path|path)$ ]]; }
is_launcher_key() {
    case $1 in
        TARGET | DATA_NAME | PROFILE | WORK_DIR | RESUME | RESUME_SESSION) return 0 ;;
    esac
    return 1
}

# A path made absolute against a folder; an absolute path or a URL stays as given.
absolute() {
    local path=$1 base=$2
    if [[ "$path" == /* || "$path" =~ ^[a-z][a-z0-9+.-]*:// ]]; then
        printf '%s' "$path"
    else
        printf '%s/%s' "${base%/}" "${path#./}"
    fi
}

# A parameter's value read against a folder: a path parameter's always, another text
# parameter's when it names a file in that folder; any other value stays as given.
resolved() {
    local name=$1 value=$2 base=$3
    if is_path_param "$name" || [[ "${param_type[$name]:-}" == string && -n "$value" && -f "$(absolute "$value" "$base")" ]]; then
        absolute "$value" "$base"
    else
        printf '%s' "$value"
    fi
}

# Command line.
env_files=()
dry_run=false
cli_profile=""
cli_resume=""
cli_session=""
target_arg=""
extra=()
passthrough=()
while (($#)); do
    case "$1" in
        -h | --help)
            usage
            exit 0
            ;;
        --env)
            (($# >= 2)) || die 2 "--env needs a file."
            env_files+=("$2")
            shift 2
            ;;
        --env=*)
            env_files+=("${1#*=}")
            shift
            ;;
        --dry-run)
            dry_run=true
            shift
            ;;
        --resume)
            cli_resume=true
            shift
            ;;
        --resume=*)
            cli_resume=true
            cli_session="${1#*=}"
            shift
            ;;
        --no-resume)
            cli_resume=false
            cli_session=""
            shift
            ;;
        --profile)
            (($# >= 2)) || die 2 "--profile needs a name."
            cli_profile="$2"
            shift 2
            ;;
        --profile=*)
            cli_profile="${1#*=}"
            shift
            ;;
        --)
            shift
            passthrough+=("$@")
            break
            ;;
        *)
            if ((${#extra[@]} == 0)) && [[ -z "$target_arg" && "$1" != -* ]]; then
                target_arg="$1"
            else
                extra+=("$1")
            fi
            shift
            ;;
    esac
done

# Settings files, in order; a later file wins.
declare -A setting setting_dir
setting_order=()
read_settings() {
    local file=$1 dir line number=0 key rest value
    [[ -f "$file" ]] || die 2 "Settings file not found: $file."
    dir="$(cd "$(dirname "$file")" && pwd)"
    while IFS= read -r line || [[ -n "$line" ]]; do
        number=$((number + 1))
        line="${line%$'\r'}"
        [[ "$line" =~ ^[[:space:]]*(#.*)?$ ]] && continue
        if [[ "$line" =~ ^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]]; then
            key="${BASH_REMATCH[2]}"
            rest="${BASH_REMATCH[3]}"
        else
            die 2 "$file, line $number: not a KEY=value line."
        fi
        [[ "$key" =~ ^[A-Z][A-Z0-9_]*$ ]] || die 2 "$file, line $number: key '$key' is not in capitals."
        if [[ "$rest" =~ ^\"([^\"]*)\"[[:space:]]*(#.*)?$ || "$rest" =~ ^\'([^\']*)\'[[:space:]]*(#.*)?$ ]]; then
            value="${BASH_REMATCH[1]}"
        elif [[ "$rest" =~ ^[\"\'] ]]; then
            die 2 "$file, line $number: the value of $key opens a quote it does not close."
        else
            value="${rest%%[[:space:]]#*}"
            value="${value%"${value##*[![:space:]]}"}"
        fi
        if ! is_launcher_key "$key"; then
            [[ "$key" != INPUT ]] || die 2 "$file, line $number: the target sets --input; use TARGET."
            has_param "${key,,}" || die 2 "$file, line $number: $key names no parameter of $workflow_name."
        fi
        [[ -n "${setting[$key]+set}" ]] || setting_order+=("$key")
        setting[$key]="$value"
        setting_dir[$key]="$dir"
    done <"$file"
}

if ((${#env_files[@]} == 0)) && [[ -f "$repo/run.env" ]]; then
    env_files=("$repo/run.env")
fi
settings_read=()
for file in "${env_files[@]}"; do
    file="$(absolute "$file" "$caller")"
    read_settings "$file"
    settings_read+=("$file")
done

# A launcher key: the environment, then the settings, then the default.
launcher_value() {
    local key=$1 default=$2
    if [[ -n "${!key:-}" ]]; then
        printf '%s' "${!key}"
    elif [[ -n "${setting[$key]:-}" ]]; then
        printf '%s' "${setting[$key]}"
    else
        printf '%s' "$default"
    fi
}

# The folder a launcher key's relative path is read against.
launcher_base() {
    local key=$1
    if [[ -n "${!key:-}" || -z "${setting[$key]:-}" ]]; then
        printf '%s' "$caller"
    else
        printf '%s' "${setting_dir[$key]}"
    fi
}

profile="${cli_profile:-$(launcher_value PROFILE docker)}"
resume="${cli_resume:-$(launcher_value RESUME true)}"
resume_session="$cli_session"
[[ -n "$cli_resume" ]] || resume_session="$(launcher_value RESUME_SESSION '')"
data_name="$(launcher_value DATA_NAME '')"
[[ "$resume" == true || "$resume" == false ]] || die 2 "RESUME is '$resume'; give true or false."

# Extra arguments: every --name a workflow parameter; a path, as resolved() reads one,
# made absolute against the caller's folder, since Nextflow runs from the clone.
declare -A extra_set
index=0
while ((index < ${#extra[@]})); do
    token="${extra[index]}"
    case "$token" in
        --*)
            name="${token#--}"
            name="${name%%=*}"
            has_param "$name" || die 2 "Unknown option or parameter: --$name."
            extra_set[$name]=1
            if [[ "$token" == *=* ]]; then
                extra[index]="--$name=$(resolved "$name" "${token#*=}" "$caller")"
            elif ((index + 1 < ${#extra[@]})) && [[ "${extra[index + 1]}" != --* ]]; then
                if [[ "${param_type[$name]}" != boolean || "${extra[index + 1]}" =~ ^(true|false)$ ]]; then
                    index=$((index + 1))
                    extra[index]="$(resolved "$name" "${extra[index]}" "$caller")"
                fi
            fi
            ;;
        -c | -config | -params-file | -w | -work-dir)
            if ((index + 1 < ${#extra[@]})); then
                index=$((index + 1))
                extra[index]="$(absolute "${extra[index]}" "$caller")"
            fi
            ;;
    esac
    index=$((index + 1))
done

# Target.
if [[ -n "$target_arg" ]]; then
    target="$(absolute "$target_arg" "$caller")"
else
    target="$(launcher_value TARGET '')"
    [[ -n "$target" ]] || die 2 "No target given and TARGET is not set; run.sh --help shows the forms."
    target="$(absolute "$target" "$(launcher_base TARGET)")"
fi
[[ -e "$target" ]] || die 1 "Target not found: $target."
target="$(cd "$(dirname "$target")" && pwd)/$(basename "$target")"

data_pattern='\.(fastq|fq|bam|ubam|fasta|fa|fna)(\.gz)?$'
# The number of sequence files at the top of a folder.
data_files() {
    local file count=0
    for file in "$1"/*; do
        [[ -f "$file" && "$file" =~ $data_pattern ]] && count=$((count + 1))
    done
    printf '%d' "$count"
}
has_data() { (($(data_files "$1") > 0)); }
is_fail_folder() { [[ "$(basename "$1")" =~ _fail$ ]]; }
# A run folder's pass or fail output, never one sample of a barcode tree.
is_data_folder() { [[ "$(basename "$1")" =~ _(pass|fail)$ ]]; }
# The sub-folders of a folder that hold data at their top, one per line.
data_subfolders() {
    local sub
    while IFS= read -r sub; do
        if [[ -n "$sub" ]] && ! is_data_folder "$sub" && has_data "$sub"; then
            printf '%s\n' "$sub"
        fi
    done < <(find "$1" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | sort)
    return 0
}

input=""
input_note=""
run_root=""
run_name=""
if [[ -f "$target" ]]; then
    case "$target" in
        *.csv | *.tsv)
            input_note="samplesheet"
            ;;
        *)
            [[ "$target" =~ $data_pattern ]] || die 1 "Target is neither a sequence file nor a samplesheet: $target."
            input_note="one file"
            ;;
    esac
    input="$target"
    run_root="$(dirname "$target")"
    run_name="$(basename "$target")"
    run_name="${run_name%%.*}"
else
    for sheet in "$target/samplesheet.tsv" "$target/samplesheet.csv"; do
        if [[ -f "$sheet" ]]; then
            input="$sheet"
            input_note="samplesheet"
            run_root="$target"
            run_name="$(basename "$target")"
            break
        fi
    done
    if [[ -z "$input" ]]; then
        data_dir=""
        if [[ -n "$data_name" ]]; then
            [[ -d "$target/$data_name" ]] || die 1 "DATA_NAME '$data_name' is not a folder of $target."
            data_dir="$target/$data_name"
        elif has_data "$target" || [[ -n "$(data_subfolders "$target")" ]]; then
            data_dir="$target"
        else
            candidates=()
            while IFS= read -r sub; do
                [[ -n "$sub" ]] || continue
                is_fail_folder "$sub" && continue
                if has_data "$sub" || [[ -n "$(data_subfolders "$sub")" ]]; then
                    candidates+=("$sub")
                fi
            done < <(find "$target" -mindepth 1 -maxdepth 1 -type d | sort)
            case ${#candidates[@]} in
                0) die 1 "No sequence files or samplesheet in $target or one level down." ;;
                1) data_dir="${candidates[0]}" ;;
                *)
                    printf 'ERROR: %s holds several data folders:\n' "$target" >&2
                    printf '  %s\n' "${candidates[@]}" >&2
                    printf 'Name one with DATA_NAME=<name>, or give it as the target.\n' >&2
                    exit 1
                    ;;
            esac
        fi
        input="$data_dir"
        folders="$(data_subfolders "$data_dir" | wc -l)"
        if has_data "$data_dir"; then
            input_note="$(data_files "$data_dir") files"
        else
            input_note="$folders folder$( ((folders == 1)) || printf s) with data"
        fi
        run_root="$(dirname "$data_dir")"
        run_name="$(basename "$data_dir")"
    fi
fi

work_dir="$(launcher_value WORK_DIR "$run_root/${run_name}_work")"
work_dir="$(absolute "$work_dir" "$(launcher_base WORK_DIR)")"

# Parameters: the settings, then the launcher's defaults for what the settings leave empty.
declare -A value_of
param_order=()
set_param() {
    local name=$1 value=$2
    [[ -n "${value_of[$name]+set}" ]] || param_order+=("$name")
    value_of[$name]="$value"
}
for key in "${setting_order[@]}"; do
    is_launcher_key "$key" && continue
    name="${key,,}"
    value="${setting[$key]}"
    [[ -n "$value" && -z "${extra_set[$name]:-}" ]] || continue
    value="$(resolved "$name" "$value" "${setting_dir[$key]}")"
    set_param "$name" "$value"
done
if [[ -z "${value_of[output_dir]+set}" && -z "${extra_set[output_dir]:-}" ]] && has_param output_dir; then
    set_param output_dir "$run_root/${run_name}_output"
fi
if [[ -z "${value_of[max_cpus]+set}" && -z "${extra_set[max_cpus]:-}" ]] && has_param max_cpus; then
    set_param max_cpus "$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
fi
if [[ -z "${value_of[max_memory]+set}" && -z "${extra_set[max_memory]:-}" ]] && has_param max_memory; then
    memory_kb="$(awk '/^MemTotal:/ { print $2 }' /proc/meminfo 2>/dev/null || true)"
    if [[ -z "$memory_kb" ]]; then
        memory_kb="$(($(sysctl -n hw.memsize 2>/dev/null || echo 17179869184) / 1024))"
    fi
    set_param max_memory "$((memory_kb * 90 / 100 / 1024 / 1024)).GB"
fi

if [[ -z "${NXF_VER:-}" && -n "$nextflow_floor" ]]; then
    export NXF_VER="$nextflow_floor"
fi

# The command.
cmd=(nextflow run "$repo/main.nf" -profile "$profile" -work-dir "$work_dir")
if [[ "$resume" == true ]]; then
    cmd+=(-resume)
    [[ -z "$resume_session" ]] || cmd+=("$resume_session")
fi
[[ -n "${extra_set[input]:-}" ]] || cmd+=(--input "$input")
for name in output_dir max_cpus max_memory; do
    [[ -n "${value_of[$name]+set}" ]] || continue
    value="${value_of[$name]}"
    if [[ "$value" == -* ]]; then cmd+=("--$name=$value"); else cmd+=("--$name" "$value"); fi
done
skipping=()
enabled=()
paths=()
for name in "${param_order[@]}"; do
    value="${value_of[$name]}"
    case "$name" in
        output_dir | max_cpus | max_memory) ;;
        *) if [[ "$value" == -* ]]; then cmd+=("--$name=$value"); else cmd+=("--$name" "$value"); fi ;;
    esac
    [[ "$name" == skip_* && "$value" == true ]] && skipping+=("${name#skip_}")
    [[ "$name" == enable_* && "$value" == true ]] && enabled+=("${name#enable_}")
    if is_path_param "$name" && [[ "$name" != output_dir ]]; then
        paths+=("$name")
        [[ -e "$value" || "$value" =~ :// ]] || warn "--$name is set to $value, which does not exist."
    fi
done
for ((index = 0; index < ${#extra[@]}; index++)); do
    token="${extra[index]}"
    if [[ "$token" == --skip_* || "$token" == --enable_* ]]; then
        name="${token#--}"
        name="${name%%=*}"
        value=true
        if [[ "$token" == *=* ]]; then
            value="${token#*=}"
        elif ((index + 1 < ${#extra[@]})) && [[ "${extra[index + 1]}" =~ ^(true|false)$ ]]; then
            value="${extra[index + 1]}"
        fi
        if [[ "$value" == true && "$name" == skip_* ]]; then skipping+=("${name#skip_}"); fi
        if [[ "$value" == true && "$name" == enable_* ]]; then enabled+=("${name#enable_}"); fi
    fi
done
cmd+=("${extra[@]}" "${passthrough[@]}")

# The plan.
join() {
    local IFS=","
    printf '%s' "$*" | sed 's/,/, /g'
}
title="── ${workflow_name} ${workflow_version} "
printf '%s%s\n' "$title" "$(printf '─%.0s' $(seq 1 $((73 - ${#title}))))"
printf ' %-9s : %s\n' target "$target"
printf ' %-9s : %s   (%s)\n' input "$input" "$input_note"
if ((${#settings_read[@]})); then
    count=0
    for key in "${setting_order[@]}"; do
        is_launcher_key "$key" || [[ -z "${setting[$key]}" ]] || count=$((count + 1))
    done
    printf ' %-9s : %s   (%d parameters)\n' settings "$(join "${settings_read[@]}")" "$count"
else
    printf ' %-9s : %s\n' settings none
fi
printf ' %-9s : %s\n' work "$work_dir"
printf ' %-9s : %s\n' output "${value_of[output_dir]:-as given}"
printf ' %-9s : %s\n' profile "$profile"
printf ' %-9s : %s CPUs / %s\n' resources "${value_of[max_cpus]:-as given}" "${value_of[max_memory]:-as given}"
if [[ "$resume" == true ]]; then
    printf ' %-9s : on%s\n' resume "${resume_session:+ ($resume_session)}"
else
    printf ' %-9s : off\n' resume
fi
printf ' %-9s : %s\n' nextflow "${NXF_VER:-as installed}"
((${#skipping[@]} == 0)) || printf ' %-9s : %s\n' skipping "$(join "${skipping[@]}")"
((${#enabled[@]} == 0)) || printf ' %-9s : %s\n' enabled "$(join "${enabled[@]}")"
((${#paths[@]} == 0)) || printf ' %-9s : %s\n' paths "$(join "${paths[@]}")"
printf '%s\n' "$(printf '─%.0s' $(seq 1 73))"
printf '+ %q %q %q' "${cmd[0]}" "${cmd[1]}" "${cmd[2]}"
for ((index = 3; index < ${#cmd[@]}; index++)); do
    token="${cmd[index]}"
    if [[ "$token" == -* ]]; then
        printf ' \\\n    %q' "$token"
    else
        printf ' %q' "$token"
    fi
done
printf '\n'

# Free space where the work folder goes.
probe="$work_dir"
while [[ ! -d "$probe" && "$probe" != / ]]; do probe="$(dirname "$probe")"; done
free_kb="$(df -Pk "$probe" 2>/dev/null | awk 'NR == 2 { print $4 }')"
if [[ -n "$free_kb" ]] && ((free_kb < 50 * 1024 * 1024)); then
    warn "$probe has $((free_kb / 1024 / 1024)) GB free; a run's work folder can need more."
fi

if [[ "$dry_run" == true ]]; then
    printf '(dry run — not executing)\n'
    exit 0
fi

command -v nextflow >/dev/null 2>&1 || die 3 "nextflow is not on PATH; pixi run launch supplies it."
cd "$repo"
exec "${cmd[@]}"
