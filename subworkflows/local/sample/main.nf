/*
 * SCOPE: SAMPLE — per-sample analysis of the prepared reads
 *
 * Calls EXAMPLE directly on every sample, a stand-in for the analysis steps of a
 * real workflow. A scope may call a step without a stage between them; add
 * stages under subworkflows/local/sample/ as the analysis grows.
 */

nextflow.enable.types = true

include { SAMPLE_EXAMPLE as EXAMPLE } from '../../../modules/local/sample/example/main'
include { Sample } from '../reads/prepare/main'

workflow SAMPLE {
    take:
    samples: Channel<Sample>

    main:
    // No parameter tunes the example step; its `args` input stays empty.
    counts = EXAMPLE(samples, '')

    emit:
    counts: Channel<LineCounts>
}

// The EXAMPLE output of one sample.
record LineCounts {
    id: String
    counts: Path
}
