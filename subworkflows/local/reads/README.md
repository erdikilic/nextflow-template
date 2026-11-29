# local/reads

The `READS` scope: prepares each sample's reads and checks their quality. It
calls two stages, so its tasks are named `READS:PREPARE:HANDLE_DATA`,
`READS:QC:SEQUALI` and `READS:QC:STATS` under the calling workflow:

- [`PREPARE`](prepare/README.md) merges a sample's FASTQs into one file;
- [`QC`](qc/README.md) runs Sequali and `seqkit stats` on the merged reads.

## Inputs and outputs

| Direction | Name           | Type                   | Description                                     |
| --------- | -------------- | ---------------------- | ----------------------------------------------- |
| take      | `samples`      | `Channel<SampleReads>` | One record per sample with its input FASTQs     |
| take      | `sequali_args` | `String`               | Extra Sequali options (`''` for none)           |
| emit      | `samples`      | `Channel<Sample>`      | `id`, `platform` and the merged `fastq`         |
| emit      | `qc`           | `Channel<ReadQc>`      | `id`, Sequali `html` and `json`, seqkit `stats` |

## Usage

```nextflow
include { READS } from './subworkflows/local/reads/main'

reads = READS(samples, '')
reads.samples   // Channel<Sample>
reads.qc        // Channel<ReadQc>
```
