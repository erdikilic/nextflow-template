# Output

All results go under `--output_dir` (default `results/`). The layout is declared
once, in the `output {}` block of [`main.nf`](../main.nf); `--publish_dir_mode`
sets how files are placed there (`copy` by default).

## Layout

```text
results/
├── reads/
│   ├── <sample>.merged.fastq.gz    # every FASTQ of the sample, concatenated
│   └── samplesheet.csv             # index of the merged reads, in the --input format
├── qc/
│   ├── sequali/
│   │   ├── <sample>.sequali.html   # Sequali read-QC report
│   │   ├── <sample>.sequali.json   # the same metrics as JSON
│   │   └── index.csv               # sample, platform, html, json for every sample
│   └── seqkit/
│       ├── <sample>.seqkit_stats.tsv   # read count, bases, lengths, N50
│       └── index.csv               # sample, stats for every sample
├── example/
│   ├── <sample>.linecount.txt      # output of the EXAMPLE step
│   └── index.csv                   # sample, counts for every sample
└── workflow_info/
    ├── execution_report.html       # Nextflow run report
    ├── execution_timeline.html     # per-task timeline
    ├── execution_trace.txt         # per-task trace (resources, exit status)
    ├── workflow_dag.html           # workflow DAG
    ├── params.json                 # every parameter as resolved
    └── versions.yml                # every tool version, per task
```

`reads/samplesheet.csv` lists every published FASTQ with its sample and
platform, so the merged reads can seed another run with
`--input results/reads/samplesheet.csv`. Its `platform` column, like the one in
`qc/sequali/index.csv`, holds the platform each sample ran under, with
`--platform` filled in where the input left the cell empty.

At the end of a run Nextflow prints every output target: a file target by its
path, a channel target by its index, so the list is one line per target.
`-output-format json` prints the same list as JSON, `-output-format none` leaves
it out.

## File names

Every file names itself: a prefix for its owner (the sample, or the project or
study in a workflow that has them), then the parts that tell its files apart
(a tool, a reference), joined with `.`; words inside a part join with
`_` (`<sample>.seqkit_stats.tsv`). The run record is the one exception:
`workflow_info/` holds `params.json` and `versions.yml` under fixed names.

## Run record

`workflow_info/` is the run's own record:

- the Nextflow execution report, timeline, trace and DAG, under fixed names; a
  later run into the same folder overwrites them;
- `params.json`, every parameter as resolved, sorted by name. The samplesheet,
  loaded into records at launch, is recorded by `reads/samplesheet.csv`;
- `versions.yml`, every tool version per task, in the collated form:

  ```yaml
  NEXTFLOW_TEMPLATE:READS:QC:SEQUALI:
    sequali: "1.0.2"
  ```

`bin/check_run.sh <outdir>` checks a finished run's folder: the trace, the run
record, empty files and published logs.

## How a step is published

Sequali shows the whole path from a process to `results/`:

1. **Step**: `SEQUALI` ([`modules/local/sequali`](../modules/local/sequali/main.nf))
   takes `record(id, fastq)` and its `args` (from `--sequali_args`) and returns
   `record(id, html, json)`. It runs as the task
   `NEXTFLOW_TEMPLATE:READS:QC:SEQUALI`.
2. **Stage and scope**: the `QC` stage
   ([`subworkflows/local/reads/qc`](../subworkflows/local/reads/qc/main.nf)) joins
   its records with those of `STATS` and emits them as `ReadQc`; the `READS`
   scope emits them as `qc`, beside the prepared reads.
3. **Named workflow**: `NEXTFLOW_TEMPLATE` joins those records with the other
   results of each sample by `id` and emits one `SampleResult` per sample.
4. **`publish:`**: the entry workflow in [`main.nf`](../main.nf) turns each value
   into a record and names the channel:
   `qc = results.map { r -> record(sample: r.id, platform: r.platform, html: r.html, json: r.json) }`.
5. **`output {}`**: the `qc` target's `path` closure maps each file of a record to
   its own target, `qc/sequali/<sample>.sequali.html` and `.json`, and its
   `index` block writes one row per record to `qc/sequali/index.csv`.

To add a step, emit its channel from its scope and the named workflow, add a
`publish:` assignment, and add an `output {}` target of the same name. `path`
takes one of three forms:

- a string, the folder for every file of the channel: `path 'example'`;
- a closure returning a folder per value: `path { r -> "qc/${r.sample}/" }`;
- a closure returning a map from each file to its target, which renames files
  or sends them to different folders, as the `qc` target does.
