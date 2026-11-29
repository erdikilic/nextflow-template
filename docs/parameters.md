# Parameters

Every parameter, generated from `nextflow_schema.json` by
`bin/parameter_docs.py`; edit the schema, not this page.

- Give a parameter as `--name value` on the command line, as `NAME=value` in a
  `run.env` file for `run.sh`, or in a `-params-file`.
- `--help_full` prints the same list, `--help` its first group, `--help <name>`
  one parameter with its longer help text, and `--show_hidden` adds the
  parameters marked hidden below.
- A choice or a list is checked before any task runs.

## Input and output

Where the workflow finds its input and writes its results.

| Parameter | Default | Description |
| --- | --- | --- |
| `--input` | | Samplesheet CSV of the long-read samples: one row per FASTQ. |
| `--output_dir` | `results` | Output folder of the run's results and its record. |
| `--platform` | `ont_r10` | Platform of a samplesheet row whose platform cell is empty or absent. One of `ont_r9`, `ont_r10`, `pacbio_hifi`. |

### `--input`

```text
Reads: .fastq or .fq, plain or gzipped.

Samplesheet, CSV: one row per FASTQ. Rows sharing a sample name are one sample, its
files merged before any step.

data/
├── barcode01/
│   ├── fastq_runid_a.fastq.gz
│   └── fastq_runid_b.fastq.gz
└── hifi/
    └── hifi_reads.fastq.gz

Samplesheet columns:
  sample    required; the sample name, without spaces
  platform  ont_r9, ont_r10 or pacbio_hifi (default: --platform)
  fastq     required; one FASTQ, a relative path read against the launch folder
See assets/examples/samplesheet.csv.
```

## Read preparation

Merging each sample's files into one FASTQ and checking read quality.

| Parameter | Default | Description |
| --- | --- | --- |
| `--sequali_args` | `''` | Extra Sequali options for read QC. Give a value that starts with a dash with '=': --sequali_args='--adapter-file adapters.fa'. |

## Resource limits

Per-task resource limits. Nextflow lowers any larger request to these values.

| Parameter | Default | Description |
| --- | --- | --- |
| `--max_cpus` | `14` | Maximum number of CPUs a single task may use. |
| `--max_memory` | `30.GB` | Maximum memory a single task may use, including the increase on a retry. |

## Generic options

Help, version, publishing and log settings.

| Parameter | Default | Description |
| --- | --- | --- |
| `--help` | | Print the help. Give a parameter name to show that parameter in full. Hidden. |
| `--help_full` | `false` | Print the help with every parameter that is not hidden. Hidden. |
| `--show_hidden` | `false` | Include hidden parameters in the help. Hidden. |
| `--version` | `false` | Print the workflow name and version, then exit. Hidden. |
| `--publish_dir_mode` | `copy` | How results are placed in the output folder. One of `symlink`, `rellink`, `link`, `copy`, `copyNoFollow`, `move`. |
| `--monochrome_logs` | `false` | Strip ANSI color codes from the banner, the logs and the summaries. |
| `--config_profile_name` | | Name of the configuration profile in use. Hidden. |
| `--config_profile_description` | | Description of the configuration profile in use. Hidden. |
