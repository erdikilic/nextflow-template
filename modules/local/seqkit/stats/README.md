# local/seqkit/stats

Runs `seqkit stats --all --tabular` on a sample's merged FASTQ: one row with the
read count, total bases, length minimum, mean, maximum, quartiles and N50. It is
the template's example of a tool with subcommands: one module per subcommand, at
`modules/local/<tool>/<subcommand>/`, with the process named
`<TOOL>_<SUBCOMMAND>`. The `READS:QC` stage includes it under the alias `STATS`,
so its task is `READS:QC:STATS`.

## Inputs and outputs

| Direction | Field   | Type     | Description                                   |
| --------- | ------- | -------- | --------------------------------------------- |
| input     | `id`    | `String` | Sample identifier                             |
| input     | `fastq` | `Path`   | Merged FASTQ of the sample, plain or gzipped  |
| input     | `args`  | `String` | Extra `seqkit stats` options (`''` for none)  |
| output    | `id`    | `String` | Sample identifier                             |
| output    | `stats` | `Path`   | `<id>.seqkit_stats.tsv`                       |
| topic     | —       | record   | `versions`: process, tool (`seqkit`), version |

## Usage

```nextflow
include { SEQKIT_STATS as STATS } from './modules/local/seqkit/stats/main'

stats = STATS(samples, '')   // samples: Channel of records with id and fastq
```

```bash
nextflow module run ./modules/local/seqkit/stats/main.nf --id S1 --fastq reads.fastq.gz --args= -with-docker
```

## Configuration

- `args` input: extra `seqkit stats` options, e.g. `--basename`; `''` for none.
  Outputs are named by `id`.
- Software: `quay.io/biocontainers/seqkit` or the conda spec in `environment.yml`.
