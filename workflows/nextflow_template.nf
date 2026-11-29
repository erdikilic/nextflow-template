/*
 * WORKFLOW: NEXTFLOW_TEMPLATE — call the scopes in order
 *
 * The workflow calls three scopes: INPUT checks the samplesheet, READS prepares
 * each sample's reads and checks their quality, SAMPLE analyzes them. A scope
 * calls stages and a stage calls steps, so every task is named by its call path,
 * for example NEXTFLOW_TEMPLATE:READS:QC:SEQUALI.
 *
 * Every step takes the fields it needs from a sample record and returns a record
 * keyed by `id`. The workflow joins those records back by `id`, so one channel
 * carries every result of a sample. It also reads the `versions` topic, once, and
 * writes every tool version into one versions.yml.
 */

nextflow.enable.types = true

include { INPUT } from '../subworkflows/local/input/main'
include { Platform ; SamplesheetRow } from '../subworkflows/local/input/check/main'
include { READS } from '../subworkflows/local/reads/main'
include { SAMPLE } from '../subworkflows/local/sample/main'
include { stableText } from '../subworkflows/local/utils/stable'

workflow NEXTFLOW_TEMPLATE {
    take:
    rows: Channel<SamplesheetRow>
    platform: String // platform of a row whose platform cell is empty
    sequali_args: String // extra Sequali options

    main:
    // 1. Check the samplesheet rows and group multi-file samples.
    samples = INPUT(rows, platform)

    // 2. Merge each sample's files into one FASTQ and check its quality.
    reads = READS(samples, sequali_args)

    // 3. Per-sample analysis, a stand-in for a workflow's own stages.
    counts = SAMPLE(reads.samples)

    // 4. One record per sample with every result. join(by:) takes one field, so a
    // result keyed on several fields joins on a derived `key` field, e.g.
    // map { r -> r + record(key: "${r.id}/${r.reference}") } on both sides.
    results = reads.samples
        .join(reads.qc, by: 'id')
        .join(counts, by: 'id')

    // 5. Every tool version, collated per task. The topic closes once every task
    // sending to it has ended, and is read in this one place.
    versions = channel.topic('versions')
        .map { v -> "${v.process}\t${v.tool}\t${v.version}" }
        .unique()
        .collect()
        .map { rows_seen -> stableText('versions.yml', collateVersions(rows_seen.toSorted())) }

    emit:
    results: Channel<SampleResult> = results
    versions: Value<Path> = versions
}

// Every result the workflow produces for one sample.
record SampleResult {
    id: String
    platform: Platform
    fastq: Path
    html: Path
    json: Path
    stats: Path
    counts: Path
}

// Tab-separated `process tool version` rows as YAML, one block per task name with
// one `tool: 'version'` line per tool. Versions are quoted, since 3.10 reads back
// as 3.1.
def collateVersions(rows: List<String>) -> String {
    def parsed = rows.collect { row -> row.tokenize('\t') }
    def process_names = parsed.collect { p -> p[0] }.toSet().toSorted()
    def blocks = process_names.collect { name ->
        def tools = parsed
            .findAll { p -> p[0] == name }
            .collect { p -> "  ${p[1]}: '${p.size() > 2 ? p[2].replace("'", "''") : ''}'" }
            .toSorted()
        "${name}:\n" + tools.join('\n')
    }
    return blocks.join('\n') + '\n'
}
