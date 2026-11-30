# Contributing

Use the runtimes pinned in [the language contracts](../../language-capabilities.yaml).
For Ruby's rejection test, also install the version in
[`runtime.rejected_versions`](../../language-capabilities/contracts/ruby.yaml) and set
`MODWIRE_TEST_REJECTED_RUBY` to its absolute executable path. Keep the supported
Ruby on `PATH`; CI provisions both versions from that contract.

Install the locked development environment and run the repository checks before
proposing a change:

```console
uv sync --all-groups --locked
make host-check
```

`make big-projects` automatically saves every run under
`.dev/benchmarks/big-projects/ordinary/`. Each run records the source revision and
digest, pinned project revisions, runtimes, worker counts, selected source digests,
and every project's scan and CPU timings. Failed and interrupted runs retain their
completed measurements. `timings.json` compares each project with its preceding
compatible completed run; individual samples remain available alongside it.

Inspect saved runs with:

```console
uv run python -m scripts.benchmarks.big_projects history
```

History prints each ordinary run's project medians, ranges, sample counts, failures,
and changes from the preceding compatible run.

For an alternating comparison against a revision, use
`uv run python -m scripts.benchmarks.big_projects run --baseline-ref REVISION --no-deadline`.
This saves both source snapshots and each attempt's timings and process resources.
`--no-deadline` lets slow scans finish; use separate runs for profiling because
profiler overhead changes elapsed time. Compare the same pinned sources, runtimes,
and concurrency, and retain inconsistent results instead of reporting only faster
attempts.

For a deliberate language-wide concurrency experiment, add `--allow-worker-change`.
The run manifest records that choice, and each sample retains its worker count.
Source-selection checks still apply. Qualify a worker policy across all three
projects for its language before adopting it.

Documentation changes must also keep `make docs-check` warning-free. Regenerate the
documentation dependency lock with `make docs-lock` after changing
`docs/requirements.in`.
