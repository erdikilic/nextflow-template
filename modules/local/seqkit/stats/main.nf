/*
 * PROCESS: SEQKIT_STATS — read counts and length statistics for one sample
 *
 * Runs `seqkit stats` on a sample's merged FASTQ and writes one tab-separated
 * row: read count, total bases, minimum, mean and maximum length, quartiles and
 * N50. A tool with several subcommands gets one module per subcommand, at
 * modules/local/<tool>/<subcommand>/, named <TOOL>_<SUBCOMMAND>.
 */

nextflow.enable.types = true

process SEQKIT_STATS {
    tag id
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container 'quay.io/biocontainers/seqkit:2.14.0--hb192632_0'

    input:
    record(
        id: String,
        fastq: Path
    )
    // Extra seqkit stats options, e.g. --basename.
    args: String

    output:
    record(
        id: id,
        stats: file('*.seqkit_stats.tsv'),
    )

    topic:
    record(process: task.process, tool: 'seqkit', version: eval('seqkit version | sed "s/^seqkit v//"')) >> 'versions'

    script:
    """
    seqkit stats \\
        ${args} \\
        --all \\
        --tabular \\
        --threads ${task.cpus} \\
        ${fastq} \\
        > ${id}.seqkit_stats.tsv
    """

    stub:
    """
    printf 'file\\tformat\\ttype\\tnum_seqs\\tsum_len\\n' > ${id}.seqkit_stats.tsv
    """
}
