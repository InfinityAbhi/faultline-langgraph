# Contributing

Use Python 3.12 and install the locked environment with `uv sync --frozen`.
Run `make check` and `make test` before opening a change. Browser tests also
require `uv run playwright install chromium` (Linux: add `--with-deps`).

A behavior change needs a test at its public boundary. Changes to retrieval
ranking need a new benchmark report with the same dataset and query split.
Do not tune thresholds on test judgments. Preserve old measurements when
comparing experiments. Keep source data, credentials and private traces out
of commits.
