# nextflow-template — contributor guide

Instructions for anyone, person or coding agent, changing this repository.
`CLAUDE.md` is a symlink to this file, which tools that read `AGENTS.md` find
under its own name.

## What this is

A typed Nextflow workflow template for long reads: a how-to example workflow,
and the reference other workflows are built from, which keep its layout,
parameter interface, launcher, accessory tools, guard tests, CI and guide text. It runs end to end on
a bundled samplesheet: three scopes call four steps (merge, two QC steps and a
stand-in analysis). A workflow built from it replaces the steps, the samplesheet
record and the output targets, and keeps the structure and the rules below.

The keying idea: every step takes the fields it reads from a sample record and
returns a record keyed by `id`; the named workflow joins results back by `id`. A
result keyed on several fields joins on a derived `key` field (below).

## Layout

```text
main.nf                     typed params, the banner, the checks before any task,
                            publish: and the output {} block, params.json
nextflow.config             config-only params, Docker by default, profiles, reports, manifest
nextflow_schema.json        the parameter schema: help, summary, docs and run.env.example
conf/base.config            resource labels (process_single/low/medium/high, memory_low/
                            medium/high), resourceLimits
conf/test.config            the test profile: bundled reads, small limits
conf/test_full.config       the test_full profile: a full-size dataset a user supplies
workflows/nextflow_template.nf
                            NEXTFLOW_TEMPLATE: calls INPUT, READS, SAMPLE; collates versions.yml
subworkflows/local/<scope>/ a scope: main.nf + meta.yml + README.md + tests/
subworkflows/local/<scope>/<stage>/
                            a stage of that scope, the same files
subworkflows/local/utils/help.nf
                            the help, run summary, checkChoice, checkList, log colors
                            (shared, pinned)
subworkflows/local/utils/stable.nf
                            stableText, stableCopy, contentDigest, keepBeside (shared, pinned)
modules/local/<tool>/       a tool with one step: SEQUALI
modules/local/<tool>/<subcommand>/
                            one step of a tool with several: SEQKIT_STATS
modules/local/<scope>/<step>/
                            an in-house step of a scope: READS_HANDLE_DATA, SAMPLE_EXAMPLE
bin/                        accessory tools no process runs (below)
assets/schema_input.json    the samplesheet's schema, read by nf-schema
assets/examples/            templates a user copies: samplesheet.csv
assets/test/                the test profile's data: reads/, and empty.txt, the empty
                            file a test passes for an optional file input
containers/<name>/Dockerfile
                            images this repository builds (an example)
docs/                       usage, parameters (generated), output, tasks, testing
tests/                      workflow nf-tests, composition callers
tests/python/               the guard and tool tests (pytest)
tests/shell/                run.sh and check_run.sh tests (bats)
tests/resume/               the resume check: the stub twice, every task cached (shared, pinned)
.github/                    CI (started by hand), the hooks' Nextflow, component validation
```

Accessory tools in `bin/`, shared byte for byte by every workflow built from the
template and pinned in
`tests/python/test_shared_files.py`: `check_project.py` (version, parameters,
schema groups, choices, scripts), `check_words.py` (the word guard),
`parameter_docs.py` (`docs/parameters.md` and `run.env.example`), `task_tree.py`
(every qualified task name), `check_containers.py` (images), `sync_helpers.py`
(helper copies in module bundles), `check_run.sh` (a finished run's output). The
launcher `run.sh`, the `justfile` and the resume check (`tests/resume/check_resume.sh`,
`hash_diff.py`) are shared the same way; a workflow's own resume scenarios go in
`tests/resume/check_resume_extra.sh`.
`bin/check_samplesheet.py` is the template's own example of a stand-alone helper,
and `bin/rename_template.py` gives a workflow started from the template its name
(README, "Start a workflow from this template"); a workflow deletes it and its test
once renamed.

## Output layout

`docs/output.md` carries the tree. Every file names itself; the run's record is
`run_record/`: the execution report, timeline, trace and DAG under fixed
names, `params.json` (every parameter as resolved) and `versions.yml` (every tool
version per task, collated). Results go through `publish:` and `output {}` only.

<!-- shared: nextflow-rules -->

## Nextflow rules

- **Static typing in every script.** Each `.nf` file starts with
  `nextflow.enable.types = true`. Processes declare typed `input:`, `stage:`,
  `output:` and `topic:` sections; workflows declare typed `take:` and `emit:`
  (`Channel<T>`, `Value<T>`); functions are typed (`def f(x: T) -> R`) and use
  the standard library only. An untyped function needs a stated reason and a test.
- **Components are folders.** A tool with one step is
  `modules/local/<tool>/main.nf` (`<TOOL>`); a step of a tool with several is
  `modules/local/<tool>/<subcommand>/main.nf` (`<TOOL>_<SUBCOMMAND>`); an in-house
  step of a scope is `modules/local/<scope>/<step>/main.nf` (`<SCOPE>_<STEP>`); a
  utility step no scope owns is `modules/local/<step>/main.nf`. A module holds
  `main.nf`, `meta.yml`, `README.md`, `tests/main.nf.test` and, unless it is
  a native step, `environment.yml`; a scope or stage (`subworkflows/local/<scope>/[<stage>/]`)
  holds `main.nf`, `meta.yml` (`kind: Workflow`), `README.md` and `tests/`.
  `nextflow module validate` checks every component; scopes and stages are
  exempt from its rule against local includes only.
- **Task names are qualified by nesting**: `SCOPE:STAGE:STEP`, deeper where the
  work needs it. The step name is the include alias
  (`include { SAMPLE_EVALUATE as EVALUATE }`); one process called several
  times in a stage becomes a sub-stage of aliases, each named for what it covers.
  A process called twice in one workflow passes lint and fails at run time.
- **Selectors anchor on the tail of the task path**
  (`withName: '.*:SAMPLE:STATUS:EVALUATE'`), which matches a direct run and an
  including workflow alike. A partial path matches nothing; a plain process name
  matches every alias.
- **Channels carry records.** A process declares only the fields it reads
  (`record(id: String, fastq: Path)`), so another field never enters its hash,
  and returns `record(id: id, <new fields>)`. A record type is declared next to
  the workflow that produces it. A composite key is a derived `key: String`
  joined with `/`, since `join(by:)` takes one field. Lists are sorted when
  built; several files are a `List<Path>`, never a `List<Record>` holding paths.
- **The platform** is a `Platform` enum checked in `INPUT:CHECK`. No process
  declares it: the calling stage turns it into the tool's preset or `args` text.
- **Core operators only**: `map`, `filter`, `flatMap`, `groupBy`, `join(by:)`,
  `combine`, `mix`, `collect`, `unique`, `subscribe`, `view`. Legacy operators (`groupTuple`,
  `branch`, `set`, `collectFile`, `splitCsv`, ...) defeat the type checker.
- **Values arrive through `take:` and inputs.** No module, scope or stage reads
  `params`, `projectDir` or `task.ext`; the entry `main.nf` and the named
  workflow alone read `params`.
  Every module takes `args: String` and puts `${args}` on the tool's command
  line; a `--<tool>_args` parameter exists only for a tool a user tunes and sits
  in its stage's parameter group.
- **Versions travel on topics.** Each process sends
  `record(process: task.process, tool: '<tool>', version: eval('<command>'))` to
  `versions` (a report step to `versions_report`). The named workflow reads each
  topic once and writes `run_record/versions.yml` in the collated
  `{process: {tool: version}}` form.
- **Every process has a `stub:` block and no `when:` section.** A stage is
  skipped by an `if` in the calling workflow.
- **Results are published through `publish:` and `output {}`**, never
  `publishDir` or `storeDir`. A file a task stages that the workflow writes gets
  a path decided by its content (`stableText`, `utils/stable.nf`); a folder a task
  stages comes with a `contentDigest` value input; a built index is kept beside
  its reference with `keepBeside`.
- **A script a process runs ships in its module**, executable, in
  `resources/usr/bin/`, with `nextflow.enable.moduleBinaries = true`; never a
  symlink. A module running Python sets `PYTHONDONTWRITEBYTECODE=1` in its
  script. A helper several modules run is copied from `shared/helpers/` by
  `bin/sync_helpers.py`.
- **Software is pinned in the module**: a fully qualified `container` and
  `conda "${moduleDir}/environment.yml"`.
- **Parameters**: the typed `params {}` block of `main.nf` holds what the script
  reads, `nextflow.config` what only the configuration reads. Every parameter has
  a `nextflow_schema.json` entry, its group placed in `$defs` in the order
  `groups` of `[tool.check_project]` in `pyproject.toml` lists (the order the help
  prints). A switch is `skip_`, `enable_` or `save_`
  and defaults to `false`; `help`, `help_full`, `show_hidden`, `monochrome_logs`
  and `version` are the generic exceptions. A choice is a `String` with an `enum`
  in the schema and a `checkChoice` (or `checkList`) call before any task, with
  the same list.

<!-- /shared -->

## Conventions of this repository

- **Choices are checked in `main.nf`**: `checkChoice` and `checkList` calls
  (defined in `utils/help.nf`), the lists pinned to the schema's `enum` by
  `bin/check_project.py`. nf-schema's `validateParameters()` is not used: its
  failure message holds the word the repository does not use. `publish_dir_mode` is checked by Nextflow itself,
  which refuses another mode before any task.
- **The help** (`helpPage()` in `subworkflows/local/utils/help.nf`) is nf-schema's
  `paramsHelp()` from its first parameter group on, under the banner and `usage()`:
  no `command` is passed and the plugin's wrapped hints are dropped. A bare `--help`
  keeps the first group, the input and output parameters, and names the others;
  `--help_full` lists every group, since nf-schema's `fullHelp` differs from its
  short help only on nested parameters. The run summary
  (`runSummary()`) is `paramsSummaryLog()` under the banner, its footer reworded.
  Groups print in the order of `$defs`. The `input` help text is the input guide
  (the input forms, then the samplesheet columns): a bare `--help` prints the forms
  under the usage lines, `--help input` and `docs/parameters.md` the whole.
  `banner()` in `main.nf` draws the name, a rule, the tagline and the version; it
  is the workflow's own, and `utils/help.nf` is shared.
- **The requirements table lives in `docs/usage.md` only**: the software rows and the
  hardware profiles by name, with no hardware figure; `tests/python/test_requirements.py`
  checks it against `nextflow.config`.
- **Every channel target has an `index`**: at the end of a run Nextflow prints each
  target's index path in place of its records (`-output-format json` or `none`
  changes the form), and `docs/output.md` lists the index files.
- **`params.json`** is written by `paramsJson()` in `main.nf`, untyped because the
  type checker cannot iterate the parameters map and the config-only parameters
  are reachable no other way; the samplesheet, loaded as a channel at launch, is
  left out and `reads/samplesheet.csv` records the samples as they ran.
- **Version bumps touch three files**: `manifest.version` in `nextflow.config`,
  `version` in `pyproject.toml` and the README badge; `bin/check_project.py`
  compares them.
- **A parameter change touches**: the `params {}` block (or `nextflow.config`), the
  schema entry, the `take:` chain that carries it, `docs/parameters.md` and
  `run.env.example` (`just parameter-docs`).
- **The launcher** forwards `KEY=value` settings as `--key value`, checked
  against the schema; it holds no workflow-specific line, so a new parameter needs
  no launcher change.

## Adding a step (recipe)

1. The module: `modules/local/<tool>/main.nf` (or `<tool>/<subcommand>/`, or
   `<scope>/<step>/` for an in-house step), a typed process with a destructured
   record input, `args: String`, a record output keyed by `id`, a fully
   qualified container, `conda "${moduleDir}/environment.yml"`, a `versions`
   topic entry and a `stub:` block. Beside it `environment.yml`, `meta.yml`
   (`nextflow module spec -dry-run ./modules/local/<tool>` drafts it), `README.md`
   and `tests/main.nf.test`.
2. The stage: `subworkflows/local/<scope>/<stage>/main.nf` includes the module
   under its step alias and calls it; its `meta.yml`, `README.md` and `tests/`.
   The scope includes the stage (`include { <STAGE> } from './<stage>/main'`).
3. Tool options a user tunes: `<tool>_args: String = ''` in `params {}`, in the
   stage's group of the schema, passed through `take:` to the module's `args`.
4. Join the result back by `id` in the named workflow and add its fields to
   `SampleResult`; publish it with a `publish:` assignment and an `output {}`
   target; list the files in `docs/output.md`.
5. `just task-tree --compact` into the `docs/tasks.md` tree, `just parameter-docs`,
   then `just check` and `just test`.

## Reusing an expensive intermediate (recipe)

`storeDir` is deprecated. A built index is kept beside its reference by workflow
logic: when `<reference>.mmi` exists the workflow uses it, otherwise it builds it
and copies it there with `keepBeside` (`utils/stable.nf`), so later runs reuse it
with or without `-resume`. Skip the copy in a stub run (`workflow.stubRun`), so a
stub index never lands beside a real reference.

## Nextflow pitfalls

What Nextflow 26.10.7 and its linter do not catch:

- A process called twice in one workflow, a `List<Tuple<...>>` cast and an
  `index {}` file named `.tsv` all pass lint; the first two fail at run time.
- Reading one topic twice fails at start; a report step sending to the topic it
  reads waits forever.
- A folder input is hashed by its own path, size and time, so an edit inside it
  is missed: pass a `contentDigest` beside it.
- A changed `stageAs` name alone does not rerun a task; build the name from the
  inputs or use it in the script.
- An enum in a record that a task holds misses the cache once the workflow
  folder moves; no process declares `Platform`.
- Typed `combine` takes no `by:`; `for` loops, `Path.toString()`,
  `copyTo(Path)`, `collectEntries` and `<<` on a list are refused by the type
  checker.

<!-- shared: comment-style -->

## Comment style

Comments are short and state what the code does, and why in one sentence where the reason is not
visible in the code (a threshold, a restriction). Longer reasoning goes in `docs/design/`.

- No situations, runs, benchmarks, read counts, sample or project names, and nothing about which bug,
  review or conversation prompted the code.
- No history: not what the code replaced or where it came from, and no words that only make sense
  against an earlier version ("now", "new", "no longer", "previously", "fixed", "changed to").
- State the fact without selling it: no ALL-CAPS emphasis (acronyms such as DNA or SNP are not
  emphasis), no praise words ("robust", "comprehensive", "seamless", "powerful", "crucial",
  "elegant") unless they name a method (robust Aitchison), no rhetorical closers ("note that",
  "this is not optional", "which is the whole point").
- No first person and no reader address.
- No comment that only restates the next line, no decorative rules or underlined headings; a
  sub-heading inside a block is a plain sentence ending in a period.
- `—` for a parenthetical dash, never `--`.
- Cite as the literature does (Willis & Bunge 2015), never with a bare URL.
- Platforms: tables and records print the identifier (`ont_r10`); prose says "nanopore reads (R10
  chemistry)" or "HiFi reads" and names no company, kit or basecaller. Tool names and literal tool
  arguments keep the tool's spelling.
- US spelling, English only.
- Per language: Nextflow files open with one `/* */` header (name, what it does) and use `//`
  inline; Python modules open with a docstring whose first line is a summary; R and shell scripts
  open with a `#` block under the shebang: an imperative summary, a blank `#`, then `Usage:`.
- Comments move with the code. A change that makes a comment, docstring, header, README or `docs/`
  passage, CHANGELOG entry or design note untrue updates it in the same commit.

<!-- /shared -->

## Commands

```bash
just                  # list the recipes; `pixi run <name>` runs each in the locked toolchain
just check            # pre-commit hooks, nextflow lint, component validation, schema and
                      # word checks, image list, helper copies
just test             # pytest, bats, the stub run, the resume check (the gate of a change)
just test-nextflow    # nf-test: components and workflow
just ci               # check, test and test-nextflow
just stub             # nextflow run . -profile test,docker -stub --output_dir results_stub
just parameter-docs   # docs/parameters.md and run.env.example from the schema
just task-tree --compact
pixi run launch <target>
```

The machine running a check may be shared: `nice`, `taskset` and
`NXF_OPTS='-XX:ActiveProcessorCount=<n>'` bound what a run takes.

<!-- shared: git -->

## Git

- **Commit messages** follow `type(scope): summary`. Types: `feat`, `fix`, `docs`, `test`, `ci`,
  `chore` (`chore(deps)` for version moves). The scope names the area: a scope or stage, a
  document, or a concern such as `resume` or `databases`. The summary is imperative, lowercase,
  without a final period, and says what changes for the user. Bodies are minimal or absent.
- **No AI or assistant attribution** anywhere: no co-author trailer or generated-by line, and no
  assistant named as author or contributor in a commit, pull request, CHANGELOG or file.
- **One change, one branch**: `feat/<topic>` or `fix/<topic>` off `main`, landing as one or two
  squashed commits; the branch and its worktree are deleted once merged. `main` is never rewritten
  after it is pushed.
- **Before a commit**, `just check` and the tests the change reaches; before `main` is pushed,
  `just ci`.
- **Push only once the maintainer approves**: the project lives on GitHub, `git push origin main`.
- **Versions carry no `v` prefix** (`0.1.0`), and a bump touches `manifest.version`,
  `pyproject.toml` and the README badge. An unreleased version is `## [0.1.0] - Unreleased` in the
  CHANGELOG; the heading takes its date on release. A tag is made only when asked for.
- **Image tags do not follow the workflow version.** A rebuilt image keeps its tag and is pushed
  before the commit pinning it reaches `main`, since `just containers-check` fails on an image the
  registry does not hold.
- **Never committed**: run outputs (`results*/`, `work/`, `null/`), databases and the caches a run
  builds, local planning notes, credentials and `.env` or `run.env` files.

<!-- /shared -->

## Current state

The template runs end to end on the bundled samplesheet, as a stub and with its
tools: `READS:PREPARE:HANDLE_DATA`, `READS:QC:SEQUALI`, `READS:QC:STATS` and
`SAMPLE:EXAMPLE`, then `run_record/` with the execution reports,
`params.json` and `versions.yml`. It keeps Dependabot beside Renovate; a
workflow built from it uses Renovate only. Every CI workflow is started by hand,
except the release, which a version tag starts.
