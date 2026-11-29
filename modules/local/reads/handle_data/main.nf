/*
 * PROCESS: READS_HANDLE_DATA — merge a sample's FASTQs into one file
 *
 * A long-read sample often arrives as many FASTQs: a barcode folder of a
 * nanopore run (`fastq_runid_*.fastq.gz`) or a re-sequenced HiFi library. The
 * step concatenates every file of a sample into one gzipped FASTQ; `zcat -f`
 * reads plain and gzipped files alike, so mixed inputs merge.
 *
 * Each file is staged into its own numbered folder (`stageAs reads, '?/*'`), so
 * inputs that share a file name across run folders do not collide.
 */

nextflow.enable.types = true

process READS_HANDLE_DATA {
    tag id
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container 'quay.io/nf-core/ubuntu:22.04'

    input:
    record(
        id: String,
        reads: List<Path>
    )
    // Extra gzip options, e.g. -6.
    args: String

    stage:
    stageAs reads, '?/*'

    output:
    record(
        id: id,
        fastq: file('*.merged.fastq.gz'),
    )

    topic:
    record(process: task.process, tool: 'gzip', version: eval('gzip --version | head -n1 | sed "s/^gzip //"')) >> 'versions'

    script:
    """
    zcat -f ${reads.join(' ')} | gzip -c ${args} > ${id}.merged.fastq.gz
    """

    stub:
    """
    echo | gzip -c > ${id}.merged.fastq.gz
    """
}
