# Tasks

## Stages and tools

| Task                        | Tool                    | Does                                                   |
| --------------------------- | ----------------------- | ------------------------------------------------------ |
| `INPUT:CHECK`               | none (channel logic)    | checks the samplesheet rows and groups them per sample |
| `READS:PREPARE:HANDLE_DATA` | gzip (`zcat`, `gzip`)   | merges a sample's FASTQs into one file                 |
| `READS:QC:SEQUALI`          | Sequali                 | read-QC report, HTML and JSON                          |
| `READS:QC:STATS`            | SeqKit (`seqkit stats`) | read count, bases, lengths and N50                     |
| `SAMPLE:EXAMPLE`            | coreutils (`wc`)        | a stand-in for the analysis steps                      |

## Task names

Every task is named by its call path: the named workflow, the scope, the stage
and the step, `NEXTFLOW_TEMPLATE:READS:QC:SEQUALI`. The step is the name the
stage includes the process under: `READS:QC:STATS` runs `SEQKIT_STATS`, included
as `STATS`. A workflow that includes this one puts its own alias in front.

<details>
<summary>Task tree (4 processes)</summary>

```text
NEXTFLOW_TEMPLATE
├─ INPUT
│  └─ CHECK
├─ READS
│  ├─ PREPARE ─ HANDLE_DATA
│  └─ QC ─ SEQUALI · STATS
└─ SAMPLE ─ EXAMPLE
```

</details>

## Custom selectors

A `withName:` selector in a config file passed with `-c` anchors on the tail of
the task path, so it matches a direct run and an including workflow alike:

```groovy
process {
    withName: '.*:READS:QC:SEQUALI' {
        cpus = 8
    }
}
```

A partial path (`'READS:QC:SEQUALI'`) matches nothing; a plain process name
(`SEQKIT_STATS`) matches every alias of the process. See
[usage.md](usage.md#resource-limits).

## Print the task names

```bash
bin/task_tree.py            # indented tree, with the process behind each alias
bin/task_tree.py --flat     # one qualified name per line, for grep
bin/task_tree.py --compact  # the tree above
```

The tool follows the workflow's calls, not a run log, so it lists every task
whichever branches a run takes. `tests/python/test_readme_task_tree.py` checks
the tree above and every task name the README and these pages give.
