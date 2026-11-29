# Usage

## Install

Clone the repository. [pixi](https://pixi.sh) installs Nextflow, Java and the
developer tools from `pixi.lock` (`pixi install`); without pixi, install
Nextflow 26.10.7 or newer yourself. A container engine comes from the host:
Docker by default, or Apptainer, Singularity or Podman.

```bash
git clone https://github.com/erdikilic/nextflow-template.git
cd nextflow-template
pixi install
```

## Requirements

| Requirement       | Value                                                                                          |
| ----------------- | ---------------------------------------------------------------------------------------------- |
| Nextflow          | ≥ 26.10.7 (`manifest.nextflowVersion`); `pixi run launch` supplies it                          |
| Java              | 17 to 25 (25 in the pixi environment)                                                          |
| Container engine  | Docker (default); Apptainer, Singularity or Podman; Conda from each module's `environment.yml` |
| Operating system  | Linux x86-64 for runs; the pixi toolchain also on macOS arm64                                  |
| Hardware profiles | `laptop`, `workstation`, `server` or `hpc` ([profiles](#profiles))                             |

## Profiles

A run with no profile uses Docker. One engine profile picks another engine and
turns the others off: `docker`, `apptainer`, `singularity`, `podman`, `conda`.
`debug` keeps the work files and prints each task's host. A hardware tier sets
the per-task resource limits for a class of host:

| Profile       | `--max_cpus` | `--max_memory` |
| ------------- | ------------ | -------------- |
| `laptop`      | 6            | 12 GB          |
| `workstation` | 16           | 60 GB          |
| `server`      | 32           | 120 GB         |
| `hpc`         | 64           | 256 GB         |

`test` runs the bundled reads with small limits
(`assets/examples/samplesheet.csv` over `assets/test/reads/`); `test_full` is the
place for a full-size dataset of your own. Combine profiles with commas:
`-profile apptainer,workstation`.

## Input

`--input` is a CSV samplesheet, one row per FASTQ:

| Column     | Description                                                               |
| ---------- | ------------------------------------------------------------------------- |
| `sample`   | Sample name, without spaces; the record's `id`.                           |
| `platform` | Optional: `ont_r9`, `ont_r10` or `pacbio_hifi`; empty takes `--platform`. |
| `fastq`    | One FASTQ: `.fastq` or `.fq`, plain or gzipped.                           |

A sample that arrives as several files (a barcode folder split across many
FASTQs, a re-sequenced library) gets one row per file under one `sample` name;
`INPUT:CHECK` groups the rows and `READS:PREPARE:HANDLE_DATA` merges them.

```csv
sample,platform,fastq
BARCODE01,ont_r10,/data/barcode01/fastq_runid_a.fastq.gz
BARCODE01,ont_r10,/data/barcode01/fastq_runid_b.fastq.gz
HIFI01,pacbio_hifi,/data/hifi/hifi_reads.fastq.gz
```

Nextflow loads the samplesheet into `SamplesheetRow` records before any task: a
`platform` outside the list or a FASTQ that does not exist stops the run.
`INPUT:CHECK` then refuses a sample name with whitespace, a file without a FASTQ
extension, and a sample listed under two platforms. Relative FASTQ paths are
read against the launch folder.

## Platforms

The platform names the chemistry, not the basecalling model: `ont_r9` and
`ont_r10` are nanopore reads of R9 and R10 chemistry, `pacbio_hifi` HiFi reads.
A row whose `platform` cell is empty, or a samplesheet without the column, takes
`--platform` (default `ont_r10`); a cell in the samplesheet wins. A sample has
one platform. Tables and records print the identifier (`ont_r10`); a stage that
treats platforms differently turns it into the tool's preset, such as
`minimap2 -x map-ont` or `-x map-hifi`.

## Parameters

[parameters.md](parameters.md) lists every parameter by group. `--help` prints
the input and output parameters and names the other groups, `--help_full` prints
every group, `--help <name>` shows one parameter in full, and `--show_hidden` adds
the hidden ones. Nextflow converts each parameter to its declared type and refuses
an undeclared one; a choice outside its list stops the run before any task:

```text
Invalid --platform 'nanopore'. Use ont_r9, ont_r10 or pacbio_hifi.
```

A tool option that starts with a dash is given with `=`:
`--sequali_args='--adapter-file adapters.fa'`. A switch is `--skip_<step>` for a
step that runs by default, `--enable_<step>` for an optional one and
`--save_<file>` to publish an extra file; every switch defaults to `false`.

## Resource limits

`--max_cpus` and `--max_memory` feed `process.resourceLimits`: no task may use
more, and Nextflow lowers a larger request to the limit, the memory increase of
a retry included. A hardware tier sets both; values given on the command line
win over the tier.

```bash
nextflow run . -profile docker,server --max_cpus 48 --max_memory 180.GB ...
```

Each task requests the CPUs and memory of its label in
[`conf/base.config`](../conf/base.config) (`process_low` is 4 CPUs and 8 GB, and
so on). A step needing more memory than its CPU label gives adds a memory label
(`memory_low` 8 GB, `memory_medium` 16 GB, `memory_high` 24 GB), whose memory
wins; the limits only cap those requests, so a larger host runs more tasks at
once. To give one step more, override it in a config file passed with `-c`:

```groovy
process {
    withName: '.*:SAMPLE:EXAMPLE' {
        cpus   = 32
        memory = 128.GB
    }
}
```

A `withName:` pattern anchored on the tail of the task path, as above, matches
whether the workflow runs directly or is included by another one, which puts its
own name in front (`LONGREAD:NEXTFLOW_TEMPLATE:SAMPLE:EXAMPLE`). An exact
qualified name matches only a direct run, a partial path such as
`'SAMPLE:EXAMPLE'` matches nothing, and a plain process name (`SAMPLE_EXAMPLE`)
matches the process wherever it is called. A selector that matches nothing
prints a warning and changes nothing. [tasks.md](tasks.md) lists every task.

## Resuming and caching

`-resume` reuses every task whose inputs, script and container are unchanged,
from the task cache in `.nextflow/cache` under the launch folder:

```bash
nextflow run . -profile docker --input samplesheet.csv -resume
```

`-resume` needs the same code path: resume from the clone that started the run.
A sample's FASTQs are sorted by file name before they are merged, and the run
record is written at a path decided by its content, so a second identical run is
taken from the cache.

- **Cloud cache**: on a cloud machine, where the launch folder goes with the
  machine, keep the cache in object storage, name each run, and resume by
  session id:

  ```bash
  export NXF_CLOUDCACHE_PATH=s3://my-bucket/cache
  export NXF_IGNORE_RESUME_HISTORY=true
  nextflow run . -profile docker --input samplesheet.csv -name run-1
  nextflow run . -profile docker --input samplesheet.csv -name run-2 -resume <session-id>
  ```

- **Global cache**: Seqera Platform (Seqera Cloud and Enterprise 26.2, with
  Nextflow 26.10 or later) can keep one content-addressed cache for a workspace
  in cloud storage. A task is keyed by its inputs and script alone, so an
  identical task from any run of the workspace is restored, with or without
  `-resume`. It is a Platform feature and gives nothing on a local run.

## Data lineage

Lineage is enabled in `nextflow.config`, so every run records its parameters,
tasks and published files in `.lineage/` under the launch folder. Each output
target carries a label (`reads`, `qc`, `example`, `provenance`).

```bash
nextflow lineage list                                   # runs and their lineage ids
nextflow lineage view lid://<run-id>                    # parameters, config, metadata
nextflow lineage find type=FileOutput labels=qc         # every QC file
nextflow lineage check lid://<run-id>/reads/samplesheet.csv   # verify a checksum
nextflow lineage render lid://<run-id>/qc/sequali/index.csv   # provenance graph (HTML)
```

## Including the workflow in another workflow

Another workflow can include this one under an alias and call it like any named
workflow; including a whole workflow is experimental in Nextflow 26.10. The
`params` block is its input and the `output {}` block its result: the caller
passes one record with a field per parameter and decides what to publish.

```nextflow
nextflow.enable.types = true

include { workflow as LONGREAD } from './nextflow-template/main.nf'

workflow {
    main:
    longread = LONGREAD(record(input: rows))
    longread.reads.view()      // Channel<SamplesheetRow>
    longread.versions.view()   // Value<Path>: versions.yml
}
```

`rows` is a channel of `record(sample: ..., platform: ..., fastq: ...)` values. A
parameter with a default, such as `sequali_args`, can be left out of the record.
To offer every parameter to the caller's users, import the `params` block as a
record type; each parameter is then `--longread.<name>`:

```nextflow
nextflow.enable.types = true

include { params as LongreadParams ; workflow as LONGREAD } from './nextflow-template/main.nf'

params {
    longread: LongreadParams
}

workflow {
    main:
    longread = LONGREAD(params.longread)
}
```

Inclusion takes the scripts only, so the including workflow supplies the
configuration: the container engine, the resource labels of `conf/base.config`
and the `nf-schema` plugin. [`tests/composition/`](../tests/composition) holds a
runnable caller of each form.

## Launcher

`run.sh` (also `pixi run launch`) starts a run from a target and a settings file:

```bash
./run.sh samplesheet.csv                       # a samplesheet
./run.sh /seq/RUN_07                           # a folder: its samplesheet, or its data folder
./run.sh --env run.env samplesheet.csv         # settings from a file
./run.sh --dry-run samplesheet.csv             # print the plan and the command only
./run.sh samplesheet.csv --platform ont_r9     # a parameter after the target wins
```

- **Settings** are `KEY=value` lines (`run.env.example` lists every key, and
  `run.env` beside `run.sh` is read when no `--env` is given). A launcher key
  (`TARGET`, `DATA_NAME`, `PROFILE`, `WORK_DIR`, `RESUME`, `RESUME_SESSION`) sets
  how Nextflow starts and may also come from the environment, which wins over the
  file. Every other key is a parameter in capitals: `MAX_CPUS=8` becomes
  `--max_cpus 8`. A key naming no parameter stops the launch, an empty value
  keeps the default, and a relative path is read against the file's folder. The
  file is parsed, never sourced, so the plan shows exactly what it says.
- **Paths** given after the target are read against the caller's folder, since
  Nextflow runs from the clone. A path is the value of a parameter whose schema
  `format` is a path, or a value of another text parameter that names a file
  there; any other value, such as an inline list, passes as given.
- **Defaults**: the profile is `docker`, resume is on, the work folder is
  `<run>/<name>_work` and the output `<run>/<name>_output` beside the data, and
  `--max_cpus` and `--max_memory` are this host's CPUs and 90% of its memory.
  `NXF_VER` is the manifest's Nextflow floor unless the caller sets it.
- **The plan** prints before every launch: target, input, settings, folders,
  profile, resources, resume, the Nextflow version, the switches and paths a run
  sets, then the command, one option per line.
- **Exit status**: 0 launched and succeeded (or `--help`, `--dry-run`); 1 the
  target cannot be run; 2 a bad invocation or settings file; 3 a missing
  prerequisite (Bash 4, `python3`, `nextflow`); anything else is Nextflow's.

`./run.sh --help` prints the full option list.
