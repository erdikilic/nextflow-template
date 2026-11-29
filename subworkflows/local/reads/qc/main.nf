/*
 * STAGE: READS:QC — read quality metrics for each sample
 *
 * Calls SEQUALI on every sample's merged FASTQ for an HTML and a JSON report,
 * and STATS (`seqkit stats`) for a table of read counts and lengths, and emits
 * the three files as one record per sample, keyed by `id`.
 */

nextflow.enable.types = true

include { SEQUALI } from '../../../../modules/local/sequali/main'
include { SEQKIT_STATS as STATS } from '../../../../modules/local/seqkit/stats/main'
include { Sample } from '../prepare/main'

workflow QC {
    take:
    samples: Channel<Sample>
    sequali_args: String // extra Sequali options

    main:
    reports = SEQUALI(samples, sequali_args)
    // No parameter tunes the statistics; the step's `args` input stays empty.
    stats = STATS(samples, '')
    qc = reports.join(stats, by: 'id')

    emit:
    reports: Channel<ReadQc> = qc
}

// The read-QC results of one sample.
record ReadQc {
    id: String
    html: Path
    json: Path
    stats: Path
}
