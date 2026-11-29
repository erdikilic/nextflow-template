#!/usr/bin/env nextflow
/*
 * nextflow-template
 *
 * Entry script of a typed Nextflow workflow for long reads: the parameters, the
 * banner, the help and run summary drawn from nextflow_schema.json, the checks
 * made before any task, and the layout of --output_dir in the output block.
 * A workflow built from the template replaces the example steps and the
 * samplesheet record.
 */

nextflow.enable.types = true

include { NEXTFLOW_TEMPLATE } from './workflows/nextflow_template'
include { SamplesheetRow } from './subworkflows/local/input/check/main'
include { checkChoice ; helpPage ; logColors ; runSummary } from './subworkflows/local/utils/help'
include { stableText } from './subworkflows/local/utils/stable'

// Parameters the workflow script reads, in the order of the groups of
// nextflow_schema.json. Nextflow converts each command-line value to the declared
// type and rejects a parameter declared nowhere. Parameters only the configuration
// reads (output_dir, publish_dir_mode, max_cpus, max_memory) are declared in
// nextflow.config.
params {
    // Samplesheet of long-read inputs (see assets/examples/samplesheet.csv),
    // loaded as a channel of SamplesheetRow records: each row is converted to that
    // type, so an unknown platform or a missing FASTQ stops the run before it starts.
    // Nullable so that --help runs without it.
    input: Channel<SamplesheetRow>?

    // Platform of a samplesheet row whose platform cell is empty or whose
    // samplesheet has no platform column: ont_r9, ont_r10 or pacbio_hifi.
    platform: String = 'ont_r10'

    // Extra Sequali options, passed to its process as the typed `args` input.
    // Give a value that starts with a dash with `=`:
    // --sequali_args='--adapter-file adapters.fa'.
    sequali_args: String = ''

    // --help lists the input and output parameters; --help <name> shows one in full.
    help: String?

    // List every parameter that is not hidden.
    help_full: Boolean = false

    // With --help, include hidden parameters.
    show_hidden: Boolean = false

    // Print the workflow name and version, then exit.
    version: Boolean = false

    // Strip ANSI colors from the banner and the summaries. nextflow.config passes
    // the same value to nf-schema for its help and parameter summary.
    monochrome_logs: Boolean = false
}

workflow {

    main:
    def schema = "${moduleDir}/nextflow_schema.json"
    if (params.version) {
        println("${workflow.manifest.name} ${workflow.manifest.version}")
        exit(0, null)
    }
    def top = banner(params.monochrome_logs)
    if (params.help || params.help_full) {
        log.info(top + helpPage(schema, params.help, params.help_full, params.show_hidden))
        exit(0, null)
    }
    checkChoice('platform', params.platform, ['ont_r9', 'ont_r10', 'pacbio_hifi'])
    if (params.input == null) {
        error('Missing --input. Give a samplesheet CSV with the columns sample, platform and fastq.')
    }
    log.info(top)
    log.info(runSummary(schema))

    template = NEXTFLOW_TEMPLATE(params.input, params.platform, params.sequali_args)
    results = template.results

    publish:
    // Channels written to the output directory; the output block below says where
    // each one goes. Reads are published as samplesheet records so their index
    // file can be passed straight back to --input.
    reads = results.map { r -> record(sample: r.id, platform: r.platform, fastq: r.fastq) }
    qc = results.map { r -> record(sample: r.id, platform: r.platform, html: r.html, json: r.json) }
    stats = results.map { r -> record(sample: r.id, stats: r.stats) }
    counts = results.map { r -> record(sample: r.id, counts: r.counts) }
    versions = template.versions
    parameters = channel.value(stableText('params.json', paramsJson()))

    onComplete:
    // Runs when the workflow finishes, successfully or not.
    def color = logColors(params.monochrome_logs)
    def status = workflow.success
        ? "${color.green}Succeeded${color.reset}"
        : "${color.red}Failed${color.reset}"
    def rule = "${color.dim}${'-' * 62}${color.reset}"
    log.info(
        """
        ${rule}
        ${workflow.manifest.name} ${workflow.manifest.version} — ${status}
        ${rule}
        Duration    : ${workflow.duration}
        Completed   : ${workflow.complete}
        Exit status : ${workflow.exitStatus == null ? '-' : "${workflow.exitStatus}"}
        Work dir    : ${workflow.workDir}
        Results     : ${workflow.outputDir}
        Run record  : ${workflow.outputDir}/workflow_info
        ${rule}
        """.stripIndent()
    )

    onError:
    // Runs when the workflow fails, before onComplete.
    def reason = workflow.errorMessage ? ": ${workflow.errorMessage}" : ''
    log.error("Workflow failed${reason}")
}

/*
 * Outputs — layout of --output_dir (see docs/output.md)
 *
 * Each target publishes the files in the channel of the same name. The root is
 * `outputDir` (= --output_dir) and the copy mode is `workflow.output.mode`
 * (= --publish_dir_mode), both set in nextflow.config. Every channel target
 * has an index, which the end of a run names in place of the target's records.
 */

output {
    // One merged FASTQ per sample, indexed by a samplesheet in the input format.
    reads: Channel<SamplesheetRow> {
        label 'reads'
        path 'reads'
        index {
            path 'reads/samplesheet.csv'
            header true
        }
    }

    // Sequali read-QC reports, one HTML and one JSON per sample, indexed by a
    // table that links each sample to its two reports. The map form of `path`
    // gives every file its own target, here <sample>.sequali.<ext>.
    qc: Channel<Record> {
        label 'qc'
        path { r ->
            [
                (r.html): "qc/sequali/${r.sample}.sequali.html",
                (r.json): "qc/sequali/${r.sample}.sequali.json",
            ]
        }
        index {
            path 'qc/sequali/index.csv'
            header true
        }
    }

    // SeqKit read statistics, one table per sample, indexed by sample.
    stats: Channel<Record> {
        label 'qc'
        path 'qc/seqkit'
        index {
            path 'qc/seqkit/index.csv'
            header true
        }
    }

    // Per-sample output of the EXAMPLE step, indexed by sample.
    counts: Channel<Record> {
        label 'example'
        path 'example'
        index {
            path 'example/index.csv'
            header true
        }
    }

    // Version of every tool that ran, per task: workflow_info/versions.yml.
    versions: Value<Path> {
        label 'provenance'
        path 'workflow_info'
    }

    // Every parameter as resolved: workflow_info/params.json.
    parameters: Value<Path> {
        label 'provenance'
        path 'workflow_info'
    }
}

/*
 * Helpers of this workflow: its banner and params.json. The help, the run
 * summary and the choice checks are in subworkflows/local/utils/help.nf.
 */

// The banner above the help and the run summary: the drawn name, a rule, the
// tagline and the version, colored unless monochrome.
def banner(monochrome: Boolean) -> String {
    def color = logColors(monochrome)
    return """
${color.blue}                 _     __  _${color.reset}
${color.blue} _ _   ___ __ __| |_  / _|| | ___ __ __ __${color.reset}
${color.blue}| ' \\ / -_)\\ \\ /|  _||  _|| |/ _ \\\\ V  V /${color.reset}
${color.blue}|_||_|\\___|/_\\_\\ \\__||_|  |_|\\___/ \\_/\\_/${color.reset}   ${color.cyan}t e m p l a t e${color.reset}
${color.dim}${'-' * 50}${color.reset}
${color.green}a typed workflow template for long reads${color.reset}
${color.blue}${workflow.manifest.name}${color.reset} ${color.dim}${workflow.manifest.version}${color.reset}
"""
}

// Every parameter as resolved, as pretty-printed JSON sorted by name. Parameters
// the configuration declares are reachable only through the untyped params map,
// which the type checker cannot iterate, so this function is untyped. A parameter
// holding a channel (the samplesheet, loaded into records at launch) is left out;
// reads/samplesheet.csv records the samples as they ran.
def paramsJson() {
    def resolved = new java.util.TreeMap()
    params.each { name, value ->
        if (value == null || value instanceof Number || value instanceof Boolean) {
            resolved[name] = value
        }
        else if (value instanceof CharSequence || value instanceof Path || value instanceof nextflow.util.MemoryUnit) {
            resolved[name] = value.toString()
        }
    }
    return groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson(resolved)) + '\n'
}
