/*
 * Help, run summary, choice checks and log colors of the entry script
 *
 * The help and the run summary come from nextflow_schema.json through nf-schema,
 * reshaped: the usage lines and the input guide go on top, a bare --help keeps
 * the first parameter group and names the others, the plugin's wrapped hints are
 * dropped and its summary footer is reworded. A workflow's own banner
 * stays in its main.nf. The file is shared byte for byte by every workflow built
 * from the template and pinned by its SHA-256.
 */

nextflow.enable.types = true

include { paramsHelp ; paramsSummaryLog } from 'plugin/nf-schema'

// The help printed under the banner. A bare --help arrives as "true" and lists
// the first parameter group under the input forms, --help_full every group; any
// other value names one parameter, and `input` prints the whole input guide.
def helpPage(schema: String, help: String?, full: Boolean, hidden: Boolean) -> String {
    def topic = help && help != 'true' ? help : null
    def text = paramsHelp(
        fullHelp: full,
        showHidden: hidden,
        parameter: topic,
        parameters_schema: schema,
    )
    def guide = inputGuide(schema)
    if (topic == null) {
        def groups = full ? groupsOnly(text) : firstGroup(groupsOnly(text))
        return usage() + "\nInput:\n" + indented(inputTypes(guide), 2) + groups
    }
    return usage() + (topic == 'input' ? withGuide(text, guide) : text)
}

// The run summary printed under the banner, its footer naming the workflow's
// defaults in place of a word the repository does not use.
def runSummary(schema: String) -> String {
    return paramsSummaryLog(parameters_schema: schema).replaceAll(/from the \S+ defaults/, 'from the workflow defaults') + '\n'
}

// The usage lines under the banner of --help.
def usage() -> String {
    return """
Usage:
  nextflow run ${workflow.manifest.name} -profile docker --input samplesheet.csv --output_dir results

  --help          the input forms and the input and output parameters
  --help <name>   one parameter in full, with its help text
  --help_full     every parameter that is not hidden
  --show_hidden   with --help or --help_full, the hidden parameters too
  --version       the workflow name and version
"""
}

// The input guide: the input forms, then the samplesheet columns from the line
// `Samplesheet columns:` on. It is the help_text of `input` in nextflow_schema.json,
// which --help input and docs/parameters.md print whole.
def inputGuide(schema: String) -> String {
    def json = new groovy.json.JsonSlurper().parseText(file(schema).text) as Map
    def input = json['$defs']['input_output_options']['properties']['input'] as Map
    return input['help_text']
}

// The input forms of the guide, printed under the usage lines of --help, with a
// pointer to the samplesheet columns in place of them.
def inputTypes(guide: String) -> String {
    def lines = guide.readLines()
    def columns = (0..<lines.size()).find { i -> lines[i] == 'Samplesheet columns:' }
    def forms = columns == null ? lines : lines.subList(0, columns)
    return forms.join('\n') + (columns == null ? '' : '\nSamplesheet columns: --help input, or docs/usage.md.')
}

// Each line of `text` behind `width` spaces, blank lines left empty.
def indented(text: String, width: Integer) -> String {
    return text.readLines().collect { line -> line ? ' ' * width + line : line }.join('\n') + '\n'
}

// The help of --help input with its help_text as written, since nf-schema rewraps
// it and so breaks the trees and the columns.
def withGuide(text: String, guide: String) -> String {
    def lines = text.readLines()
    def plain = lines.collect { line -> line.replaceAll(/\033\[[0-9;]*m/, '').trim() }.toList()
    def start = (0..<plain.size()).find { i -> plain[i].startsWith('help_text') }
    def end = (0..<plain.size()).findAll { i -> plain[i] ==~ /-{3,}/ }.toList().max()
    if (start == null || end == null || end <= start) {
        return text
    }
    return (lines.subList(0, start) + ['    help_text  :'] + indented(guide, 6).readLines() + lines.subList(end, lines.size())).join('\n')
}

// The help from its first parameter group on, without nf-schema's own hints:
// it wraps them to the terminal width and keeps only their last lines, and
// usage() gives the same hints whole.
def groupsOnly(text: String) -> String {
    def lines = text.readLines().findAll { line -> !line.contains('!! Hiding') }.toList()
    def first = (0..<lines.size() - 1).find { i -> lines[i + 1].startsWith('  --') }
    return first == null ? text : '\n' + lines.subList(first, lines.size()).join('\n')
}

// The first parameter group of the help, the input and output parameters, then
// the titles of the other groups, which --help_full lists. A group title is a
// line after a blank one and before a parameter.
def firstGroup(text: String) -> String {
    def lines = text.readLines()
    if (lines.size() < 3) {
        return text
    }
    def plain = lines.collect { line -> line.replaceAll(/\033\[[0-9;]*m/, '') }.toList()
    def titles = (1..<lines.size() - 1).findAll { i -> !plain[i - 1].trim() && plain[i] && plain[i + 1].startsWith('  --') }.toList()
    if (titles.size() < 2) {
        return text
    }
    def others = titles.subList(1, titles.size()).collect { i -> '  ' + plain[i].trim() }.toList()
    def rule = (0..<plain.size()).findAll { i -> plain[i] ==~ /-{3,}/ }.toList().max()
    def tail = rule == null ? [] : lines.subList(rule, lines.size())
    return (lines.subList(0, titles[1]) + ['The other groups, listed by --help_full:'] + others + [''] + tail).join('\n')
}

// Stops the run when a choice parameter holds a value outside `allowed`. The
// allowed lists equal the parameter's `enum` in nextflow_schema.json, which
// bin/check_project.py checks.
def checkChoice(name: String, value: String, allowed: List<String>) {
    if (!allowed.contains(value)) {
        error("Invalid --${name} '${value}'. Use ${spokenList(allowed, 'or')}.")
    }
}

// Stops the run when an item of a comma-separated list parameter is outside
// `allowed`.
def checkList(name: String, value: String, allowed: List<String>) {
    def unknown = value.tokenize(',').collect { item -> item.trim() }.findAll { item -> !allowed.contains(item) }.toList()
    if (unknown) {
        error("Invalid --${name} item '${unknown.first()}'. Use any of ${allowed.join(', ')}, comma-separated.")
    }
}

// Items joined with commas and the last one with `word`: "a, b or c".
def spokenList(items: List<String>, word: String) -> String {
    if (items.size() < 2) {
        return items.join('')
    }
    return items.subList(0, items.size() - 1).join(', ') + " ${word} " + items.last()
}

// ANSI color codes, blank when --monochrome_logs is set.
def logColors(monochrome: Boolean) -> Map<String, String> {
    return [
        reset: monochrome ? '' : "\033[0m",
        red: monochrome ? '' : "\033[0;31m",
        green: monochrome ? '' : "\033[0;32m",
        cyan: monochrome ? '' : "\033[0;36m",
        blue: monochrome ? '' : "\033[0;34m",
        dim: monochrome ? '' : "\033[2m",
    ]
}
