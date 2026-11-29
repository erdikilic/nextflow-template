/*
 * Stable paths and content digests for task inputs and run records
 *
 * A task input is hashed by its path and, for a folder, by the folder's own
 * attributes, so a file written at a run-dependent path or a folder edited inside
 * reruns or misses its readers. These functions give a written file a path
 * decided by its content, a folder a digest of its content, and a built index a
 * place beside its reference that later runs find. The file is shared byte for
 * byte by every workflow built from the template and pinned by its SHA-256.
 */

nextflow.enable.types = true

// A file holding `text` under the work directory, at a path decided by the text,
// written once and placed whole: linked, or moved where the filesystem has no
// hard links. Neither replaces a file a concurrent call put there first, so the
// file keeps the attributes a task hashed.
def stableText(name: String, text: String) -> Path {
    def target = file("${workflow.workDir}/stable/${text.md5()}/${name}")
    if (!target.exists()) {
        target.parent.mkdirs()
        def partial = file("${target}.${java.util.UUID.randomUUID()}.part")
        partial.text = text
        try {
            java.nio.file.Files.createLink(target, partial)
        }
        catch (_linked: Exception) {
            try {
                if (!target.exists()) {
                    java.nio.file.Files.move(partial, target)
                }
            }
            catch (moved: Exception) {
                if (!target.exists()) {
                    java.nio.file.Files.deleteIfExists(partial)
                    throw moved
                }
            }
        }
        java.nio.file.Files.deleteIfExists(partial)
    }
    return target
}

// A copy of a file at a path decided by its name and text alone.
def stableCopy(source: Path) -> Path {
    return stableText(source.name, source.text)
}

// MD5 over every file's relative path and bytes in path order, bytecode caches
// left out. A step that stages a folder takes this digest as a value input, so an
// edit inside the folder reaches the step's hash.
def contentDigest(dir: Path) -> String {
    def rows = files("${dir}/**", type: 'file', hidden: true)
        .findAll { f -> !"${f}".contains('/__pycache__/') }
        .collect { f ->
            def bytes = java.nio.file.Files.readString(java.nio.file.Path.of("${f}"), java.nio.charset.StandardCharsets.ISO_8859_1)
            "${dir.relativize(f)}\t${bytes.md5()}"
        }
        .toSorted()
    return rows.join('\n').md5()
}

// The built file `built` copied once to `kept`, through a partial file moved into
// place, so a later run finds it beside its reference with or without -resume.
def keepBeside(built: Path, kept: Path) -> Path {
    if (!kept.exists()) {
        def partial = kept.resolveSibling("${kept.name}.${java.util.UUID.randomUUID()}.part")
        built.copyTo("${partial}")
        java.nio.file.Files.move(partial, kept, java.nio.file.StandardCopyOption.ATOMIC_MOVE)
    }
    return kept
}
