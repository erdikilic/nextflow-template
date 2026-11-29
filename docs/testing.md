# Testing

## Recipes

The `justfile` and the pixi tasks share one list of names; `just <name>` runs a
recipe with the tools on `PATH`, `pixi run <name>` inside the locked toolchain.
A repository's own recipes go in `local.just`, which the `justfile` imports
where it exists.

| Recipe                      | Runs                                                                                           |
| --------------------------- | ---------------------------------------------------------------------------------------------- |
| `check`                     | `lint`, `nf-lint`, `module-validate`, `schema-check`, the image list and the helper copies     |
| `lint`                      | every pre-commit hook over every file                                                          |
| `nf-lint`, `nf-format`      | `nextflow lint`, and its canonical format                                                      |
| `module-validate`           | `nextflow module validate` on every component                                                  |
| `schema-check`              | `bin/check_project.py`, the generated files, and the words of the printed help and run summary |
| `test`                      | `test-python`, `test-shell`, `stub`, `test-resume`: the gate of a change                       |
| `test-python`, `test-shell` | the pytest and bats suites                                                                     |
| `stub`                      | `nextflow run . -profile test,docker -stub --output_dir results_stub`                          |
| `test-resume`               | the stub twice, the second fully cached, then a workflow's own resume scenarios                |
| `test-nextflow`             | nf-test: every component and the workflow                                                      |
| `ci`                        | `check`, `test` and `test-nextflow`                                                            |

## Suites

- **pytest** (`tests/python/`): the accessory tools and the guards of the
  repository. `test_words.py` keeps the forbidden word and company
  names out of the files and the printed help and summary; `test_schema.py`
  checks the schema against the declared parameters, the group order and the
  switch rule; `test_parameter_docs.py` the generated files;
  `test_task_tree.py` and `test_readme_task_tree.py` the task names;
  `test_module_contract.py`, `test_module_bundles.py` and
  `test_module_script_options.py` every module; `test_workflow_rules.py` the
  scopes and stages; `test_requirements.py` the requirements table;
  `test_shared_files.py` and `test_shared_blocks.py` the files and text blocks
  shared with every workflow built from the template, pinned by SHA-256; `test_rename_template.py` renames a
  copy of the repository with `bin/rename_template.py`, finds no form of the old
  name left, and lints the copy.
- **bats** (`tests/shell/`): `run_sh.bats` runs the launcher against a stub
  `nextflow`; `check_run.bats` runs `bin/check_run.sh` on built output folders.
- **nf-test**: one test per module, stage and scope beside it, and the
  workflow tests in `tests/` (`default`, `help`, `composition`), with committed
  snapshots.

## Resume check

`just test-resume [directory]` runs `tests/resume/check_resume.sh`: the stub
twice, the second under `-resume` into another output folder. It fails on a task
the second run did not take from the cache, naming the inputs whose hash changed
(`tests/resume/hash_diff.py` over the runs' `-dump-hashes json` logs), and on one
task name and tag held under two hashes in either run. Both scripts are shared by
every workflow built from the template; a workflow sets its stub's parameters and
adds its own design-change scenarios in `tests/resume/check_resume_extra.sh`,
which the script sources before the first run.

## Repository checks

`bin/check_project.py` compares the version in its three places, the declared
parameters with the schema, the schema's groups with the order of `groups` in
the `[tool.check_project]` table of `pyproject.toml`, every `enum` with the list
its `checkChoice` call checks, and the scripts' shebangs and modes.
`bin/check_words.py` is the word guard, its allowed third-party names in the
same table; `bin/sync_helpers.py --check` compares helper copies with
`shared/helpers/`.

The pre-commit hooks (`just lint`) check file hygiene (whitespace, line endings,
TOML, YAML and JSON syntax, case conflicts, shebangs and modes, symlinks), the
parameter and samplesheet schemas against their JSON Schema draft, `renovate.json`
and `dependabot.yml` against the schemas check-jsonschema vendors, Python with
ruff, Markdown, YAML, shell, Dockerfiles, the CI workflows, secrets, spelling and
the commit message. `ruff.toml` selects pycodestyle, Pyflakes, isort, pyupgrade,
bugbear, simplify, comprehensions, Ruff's own rules, pie, return, naming, implicit
concatenation, commented-out code, pathlib, refurb, perflint and pydocstyle under
the pep257 convention; a module and a class carry a docstring, a function need
not, and a test file need not either.

## A finished run

`bin/check_run.sh <outdir>` checks an output folder: every task of the trace
completed or cached, the run record present, no empty document, table or FASTQ,
and no published log. A workflow adds the checks of its own layout (sample
folders, reports) in `bin/check_run_extra.sh`, which the script sources with
`param` (a `params.json` value), `section` and `rc` in scope.

## Continuous integration

Every workflow under `.github/workflows/` is started by hand
(`workflow_dispatch`): `linting` (the static checks), `tests` (pytest and bats),
`functional` (the stub, then `bin/check_run.sh`), `nf-test`,
`nextflow-compatibility` (the stub on the manifest floor and the newest
release), `resume` (`just test-resume`), `container-audit`, `scorecard` and `dependency-review` (base and head
refs as inputs). `release` runs on a pushed version tag and takes its notes from
the CHANGELOG.

Every action is pinned to a full commit digest, its version in a trailing
comment (`uses: actions/checkout@<sha> # v7.0.1`); zizmor's `unpinned-uses`
rule refuses any other reference. Renovate, through
`helpers:pinGitHubActionDigests`, and Dependabot's `github-actions` updates
propose a digest and its comment together. No workflow grants more than read
access at the top level; a write scope sits only on the job that needs it, and
no checkout keeps its credentials.

Renovate keeps the other pins current: the module containers and the plugin
pins, each module's `environment.yml` (`- bioconda::seqkit=2.14.0`, datasource
`conda`), each Dockerfile's base image, pinned by tag and digest
(`FROM image:tag@sha256:…`), and each tool pin of a Dockerfile, written on its
own line under a comment naming its source
(`# renovate: datasource=conda depName=conda-forge/pandas` above
`conda-forge::pandas=3.1.1`, or `datasource=pypi` above a pip `name==x.y.z`).
Conda pins move to final releases only.
