# Changelog

All notable changes to this project are documented here, by hand. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). A release
takes its notes from the section of its version.

## [1.0.0dev] - Unreleased

### Added

- A typed workflow skeleton for long reads: three scopes, four steps (merge,
  Sequali, `seqkit stats`, a stand-in analysis), records, topics and the
  `output {}` block.
- A banner with the drawn name, the tagline and the version, `--version`, help and
  run summary from the schema, and choice checks before any task.
- An input guide, the `input` help text: the input forms drawn as trees and the
  samplesheet columns; `--help` prints the forms and the input and output
  parameters under its usage lines, `--help_full` every parameter group.
- The requirements table in `docs/usage.md`: the software and the hardware profiles.
- Resource labels: four CPU labels and three memory labels (`memory_low`,
  `memory_medium`, `memory_high`) for a step needing more memory than its CPU
  label gives.
- `--output_dir`, the folder a run writes its results and run record to
  (`results` by default; the launcher puts it at `<run>/<name>_output`).
- The run record in `workflow_info/`: execution reports, `params.json` and
  `versions.yml`. Every channel output target has an index file, so the end of a
  run lists one file per target.
- The launcher `run.sh` with settings files generated from the schema, which
  reads a relative path, or a text value naming a file, against the folder it was
  given in; the accessory tools in `bin/`, the guard tests, and the recipes shared
  by every workflow built from the template, which imports a repository's own
  recipes from `local.just`.
- `subworkflows/local/utils/help.nf`, the shared help, run summary and choice
  checks, which leaves `main.nf` the parameters, the banner, the workflow and its
  outputs.
- `bin/check_run.sh` checks the trace, the run record, empty files and logs, and
  sources `bin/check_run_extra.sh` for the checks of a workflow's own layout.
- The `[tool.check_project]` table of `pyproject.toml`: the repository's
  parameter groups in order, read by `bin/check_project.py`, and the third-party
  names, vendored files and prose files `bin/check_words.py` reads.
- nf-test, pytest (strict) and bats suites, the resume check
  (`tests/resume/check_resume.sh`, the stub twice and every task cached), the
  pre-commit hooks, CI started by hand on `ubuntu-24.04` with a time limit on every
  job, its actions pinned to commit digests and its write scopes held by the jobs
  that need them, and `AGENTS.md`.
- The hooks check the schemas against their JSON Schema draft, `renovate.json` and
  `dependabot.yml` against theirs, TOML syntax, shebangs and modes, case conflicts
  and symlinks; ruff adds Ruff's own rules, pie, return, naming, implicit
  concatenation, commented-out code, pathlib, refurb, perflint and pydocstyle
  (pep257) to its base set.
- Renovate tracks each module's `environment.yml` conda pins, each Dockerfile's
  base image by tag and digest, and the tool pins of a Dockerfile written under a
  `# renovate:` comment; the example Dockerfile pins its base image by digest and
  its tools so. An update waits seven days after its release, and an abandoned
  package is flagged.
- The assets layout: `assets/examples/` holds the templates a user
  copies (`samplesheet.csv`), `assets/test/` the test profile's data (`reads/`
  and `empty.txt`), and `assets/schema_input.json` sits beside them.
- `bin/rename_template.py` and a README section on starting a workflow from the
  template: what to rename, keep and fill in.
