# Runtime boundaries

Use one writer per run ID. SQLite supports single-host experiments; distributed deployment
needs a supported PostgreSQL checkpointer and run-ownership locks. The CLI is not an
authenticated multi-tenant job service. Protect checkpoints, which persist source content
and findings, and configure retention.

Workers default to 30-second attempts, three attempts, exponential backoff starting at
100 ms and concurrency three. Plans have at most six tasks. Task count, attempt deadlines
and recursion limits bound execution. Output tokens are capped, but there is no monetary
budget ledger. Set provider quotas independently. Ollama may serialize requests even when
worker execution intervals overlap.

Expected network/validation errors become typed failures. Programming errors propagate.
Planner and judge errors fail the run; only transient worker errors automatically retry.
Fault scenarios assume fixture task IDs, not arbitrary live plans.

Current workers only read records. Adding external writes requires authorization and
service-side idempotency keys. Checkpoint replay does not ensure exactly-once external
side effects. Event timestamps use wall-clock time and may shift if the clock changes.

Sources and model responses are untrusted. Source-ID and quote checks do not prove
truth or stop every prompt injection. Keep privileged tools outside worker contexts
unless independently constrained. Monitor retries, coverage, output validation and judge
rejection separately from model answer quality.

The Dockerfile provides a non-root CLI runtime. It was not built locally because Docker
was unavailable; the Python package is checked on Linux in CI. Never commit provider
keys or private checkpoint databases.
