# nextflow-template

A typed Nextflow workflow template for long reads.

[![Nextflow](https://img.shields.io/badge/nextflow-%E2%89%A526.10.7-brightgreen?labelColor=000000&logo=nextflow)](https://www.nextflow.io/)
[![version](https://img.shields.io/badge/version-1.0.0dev-blue)](CHANGELOG.md)
[![status](https://img.shields.io/badge/status-in%20development-orange)](CHANGELOG.md)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[![run with docker](https://img.shields.io/badge/run%20with-docker-0db7ed?labelColor=000000&logo=docker)](https://www.docker.com/)
[![run with apptainer](https://img.shields.io/badge/run%20with-apptainer-1d355c?labelColor=000000)](https://apptainer.org/)
[![run with podman](https://img.shields.io/badge/run%20with-podman-892ca0?labelColor=000000&logo=podman)](https://podman.io/)
[![run with conda](https://img.shields.io/badge/run%20with-conda-3EB049?labelColor=000000&logo=anaconda)](https://docs.conda.io/)
[![tested with nf-test](https://img.shields.io/badge/tested_with-nf--test-337ab7.svg)](https://www.nf-test.com/)
[![linted with ruff](https://img.shields.io/badge/linted%20with-ruff-261230?logo=ruff)](https://docs.astral.sh/ruff/)
[![pixi](https://img.shields.io/badge/toolchain-pixi-yellow)](https://pixi.sh/)

## What it does

A runnable skeleton of a long-read workflow: a how-to example, and the
reference other workflows are built from. It reads a samplesheet of FASTQ
files, merges each sample's files into one FASTQ
(`READS:PREPARE:HANDLE_DATA`), checks read quality with Sequali
(`READS:QC:SEQUALI`) and `seqkit stats` (`READS:QC:STATS`), and runs a
stand-in analysis step (`SAMPLE:EXAMPLE`). Use it with GitHub's "Use this
template" button, then replace the steps with your tools and keep the
structure:

- **Static typing throughout** (Nextflow 26.10): typed processes, workflows,
  functions and parameters; samples travel as records and the platform as an
  enum, so `nextflow lint` type-checks the whole workflow before a task runs.
- **Scopes, stages and steps**: every task is named by its call path, such as
  `NEXTFLOW_TEMPLATE:READS:QC:SEQUALI`; every component is a folder with
  `main.nf`, `meta.yml`, `README.md` and its own tests.
- **One interface**: a banner and `--version`, help and run summary drawn from
  `nextflow_schema.json` in its group order, choices checked before any
  task, and `run.sh`, a launcher that turns a `run.env` file into parameters.
- **A run record**: `workflow_info/` holds the execution reports,
  `params.json` and `versions.yml`.
- **Guard tests** keep the schema, the generated docs, the task tree, the module
  contract and the shared files in line.

| Pattern                        | Shown in                                                             |
| ------------------------------ | -------------------------------------------------------------------- |
| Typed records                  | `subworkflows/local/input/check/main.nf` (`SamplesheetRow`)          |
| Platform branching             | `subworkflows/local/input/check/main.nf` (the `Platform` enum)       |
| Module layout                  | `modules/local/` (`sequali/`, `seqkit/stats/`, `reads/handle_data/`) |
| Publishing through `output {}` | `main.nf` (`publish:` and `output {}`)                               |
| Resume-stable inputs           | `subworkflows/local/utils/stable.nf`                                 |
| Help and run summary           | `subworkflows/local/utils/help.nf`                                   |
| The shared launcher            | `run.sh`                                                             |
| Guards                         | `bin/check_project.py`, `bin/check_words.py`, `tests/python/`        |

## Quick start

```bash
# The test profile without the tools: checks the wiring in seconds
nextflow run . -profile test -stub --output_dir results_stub

# The test profile with the tools, in Docker
nextflow run . -profile test --output_dir results

# Your samplesheet through the launcher, which reads run.env and picks the output folders
./run.sh samplesheet.csv
pixi run launch samplesheet.csv      # pixi supplies Nextflow, Java and Bash

# The same run with Nextflow directly
nextflow run . --input samplesheet.csv --output_dir results
```

## Start a workflow from this template

1. Create the repository with GitHub's "Use this template" button, clone it,
   and install the toolchain and hooks: `pixi install && pixi run setup`.
2. Rename it. `bin/rename_template.py --dry-run <new-name>` lists the changes;
   without `--dry-run` it makes them. The name is lower case, a letter then
   letters, digits and `-`. It replaces `nextflow-template`,
   `NEXTFLOW_TEMPLATE` and `nextflow_template` in file contents and names: the
   manifest, `pixi.toml`, `pyproject.toml`, `CITATION.cff`, the devcontainer,
   the schemas' `$id`, the docs, the named workflow and
   `workflows/<new_name>.nf`. The shared files keep their bytes.
   Then delete `bin/rename_template.py` and its test,
   `tests/python/test_rename_template.py`.
3. Decide on the shared files: the files pinned in
   `tests/python/test_shared_files.py` (the accessory tools in `bin/`, `run.sh`,
   the `justfile`, `subworkflows/local/utils/help.nf` and `stable.nf`,
   `renovate.json`, the hook and linter settings and the guard tests) and the
   text blocks pinned in `tests/python/test_shared_blocks.py`.
   - In a family of workflows kept in step with the template, keep them
     byte-identical: each changes in every workflow at once, with its pin. A
     workflow adds checks of its own output layout in `bin/check_run_extra.sh`,
     which `bin/check_run.sh` sources.
   - A workflow of its own deletes the two pin tests and owns the files.

   Delete `.github/dependabot.yml`: a workflow built from the template uses
   Renovate only.

4. Fill in what is the workflow's own:
   - the banner art and tagline in `banner()` of `main.nf`, which draw the
     template's name, and the description in this README, the manifest,
     `CITATION.cff`, `pyproject.toml` and `pixi.toml`;
   - `nextflow_schema.json`: the parameters, and the input guide in the
     `help_text` of `input`; then `just parameter-docs`, and the groups'
     order in `[tool.check_project]` of `pyproject.toml`;
   - the samplesheet record: `assets/schema_input.json`, the templates in
     `assets/examples/` and the test data in `assets/test/`;
   - the modules, stages and scopes, by the recipe in [AGENTS.md](AGENTS.md);
     then `docs/output.md`, the `docs/tasks.md` tree
     (`just task-tree --compact`), `CITATIONS.md`, `tower.yml` and a fresh
     CHANGELOG.
5. Check it: `just check`, `just test` and `just test-nextflow`.

## Input

A CSV samplesheet with the columns `sample`, `platform` (optional: `ont_r9`,
`ont_r10` or `pacbio_hifi`; an empty cell takes `--platform`) and `fastq`, one
row per FASTQ; the rows of a sample are merged. See
[`assets/examples/samplesheet.csv`](assets/examples/samplesheet.csv) and
[docs/usage.md](docs/usage.md#input).

## Output

```text
results/
├── reads/            merged FASTQ per sample, and samplesheet.csv to run them again
├── qc/sequali/       Sequali HTML and JSON per sample, with index.csv
├── qc/seqkit/        seqkit statistics per sample, with index.csv
├── example/          the stand-in step's output, with index.csv
└── workflow_info/    execution reports, params.json, versions.yml
```

See [docs/output.md](docs/output.md).

## Key parameters

| Parameter                    | Default       | Description                                      |
| ---------------------------- | ------------- | ------------------------------------------------ |
| `--input`                    |               | Samplesheet CSV                                  |
| `--output_dir`               | `results`     | Output folder                                    |
| `--platform`                 | `ont_r10`     | Platform of a row whose `platform` cell is empty |
| `--sequali_args`             | `''`          | Extra Sequali options                            |
| `--max_cpus`, `--max_memory` | `14`, `30.GB` | Per-task resource limits                         |

Every parameter: [docs/parameters.md](docs/parameters.md), or `--help_full`.

## Profiles

A run with no profile uses Docker. Engines: `docker`, `apptainer`,
`singularity`, `podman`, `conda`. Hardware tiers (per-task resource limits):
`laptop`, `workstation`, `server`, `hpc`. Data: `test` (the bundled reads),
`test_full` (a full-size dataset of your own). Combine them:
`-profile apptainer,workstation`.

## Documentation

- [docs/usage.md](docs/usage.md) — install, requirements, profiles, input,
  platforms, resource limits, resuming, lineage, inclusion, the launcher.
- [docs/parameters.md](docs/parameters.md) — every parameter, generated from
  the schema.
- [docs/output.md](docs/output.md) — the output folder and the run record.
- [docs/tasks.md](docs/tasks.md) — the task tree and custom selectors.
- [docs/testing.md](docs/testing.md) — recipes, suites and CI.
- [AGENTS.md](AGENTS.md) — the contributor guide.

## Development

```bash
pixi run setup        # install the git hooks
pixi run check        # every static check
pixi run test         # pytest, bats, the stub run, the resume check
pixi run test-nextflow
pixi task list        # every task; `just` lists the same recipes
```

pixi pins the toolchain only; a run's parameters come from `run.env` and the
command line.

## Citation

Cite the tools a run used: [CITATIONS.md](CITATIONS.md) lists them, and
[CITATION.cff](CITATION.cff) describes this repository.

## License

[Apache License 2.0](LICENSE).
