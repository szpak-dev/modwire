# Extraction measurements

`ModwireApplication.generate_map` reads a source tree and builds a Code Map.
Measure the same source selection on both sides of a comparison. A faster scan
that skipped a directory may have done less work.

## Project scans

Run `make big-projects` from the repository root to scan the
[pinned source roots](../../tests/extraction/big_projects/projects.json).
The first run downloads the repositories. Each project runs in a single language.
Repeated scans must produce equal Code Maps and matching extraction counts.

Each run has a directory under `.dev/benchmarks/big-projects/ordinary/`.

| File | What to check |
| --- | --- |
| `run.json` | Run status, source revision and digest, configuration and environment |
| `<language>/<project>/<repetition>.json` | Project revision, source selection, workers, file counts and timing |
| `timings.json` | Per-project medians and differences from the preceding compatible run |

`scan_seconds` measures elapsed time during map generation. `cpu_seconds` includes
the host and its child processes. Parallel workers can consume several CPU seconds
in one second of elapsed time. Repository setup and comparisons between maps fall
outside the timed call.

See [Contributing](../how-to/contributing.md) for run history and alternating comparisons.

## Single source tree

Run a small scan against the tutorial from the repository root.

```console
uv run python -m tests.extraction.scan_benchmark.run --language python --root docs/_examples/tutorial --repeat 3
```

The JSON output lists each duration in `runs_seconds` and their median in
`median_seconds`. Check the `extraction` counts before comparing timings.
The tutorial contains two Python files. Both should appear in `files_built`.

Use `--excluded-pattern` to measure a narrower scope. A directory skipped before
traversal increments `directories_pruned`. Its descendants never enter
`files_excluded` because the scanner never visits them.
