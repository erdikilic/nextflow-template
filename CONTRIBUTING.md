# Contributing

Thanks for contributing! A few conventions keep this repo consistent.

## Workflow

1. Branch from `main`: `feat/<topic>` or `fix/<topic>`.
2. Make your change following the rules in [`AGENTS.md`](AGENTS.md).
3. Run the checks locally (below).
4. Commit as `type(scope): summary`, the type one of `feat`, `fix`, `docs`,
   `test`, `ci`, `chore`; the commit-message hook refuses any other.
5. Open a pull request. CI is started by hand from the Actions tab.

```bash
just check    # every static check
just test     # pytest, bats, the stub run, the resume check
```

## Setup

[pixi](https://pixi.sh) installs the toolchain CI uses, from `pixi.lock`:

```bash
pixi run setup            # the git hooks
pixi run check            # the same as `just check`, inside the toolchain
pixi run test
```

Without pixi, put Nextflow, nf-test, pre-commit, pytest, bats and just on your
`PATH` and run the `just` recipes. `pixi task list` and `just` list the same names.

The Nextflow hooks run through `.github/scripts/with-nextflow.sh`: it uses the
pixi environment's Nextflow when `.pixi` holds one, otherwise the one on `PATH`,
and stops with a one-line message when that Nextflow is older than
`manifest.nextflowVersion`.

## Conventions

See [`AGENTS.md`](AGENTS.md) for the rules. In short: typed code formatted by
`nextflow lint -format`, one folder per component, record channels, a `versions`
topic entry and a `stub:` block in every process, tool options as a typed `args`
input, task names qualified by scope and stage with `withName:` selectors
anchored on their tail (`'.*:READS:QC:SEQUALI'`), and results published through
the `output {}` block in `main.nf`.
