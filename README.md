# Faultline

[![Checks](https://github.com/InfinityAbhi/faultline-langgraph/actions/workflows/checks.yml/badge.svg)](https://github.com/InfinityAbhi/faultline-langgraph/actions/workflows/checks.yml)

A LangGraph research pipeline built around one question: **what happens when a parallel
agent fails?** A planner creates tasks, workers retrieve and write source-backed findings,
and a judge evaluates the combined result. Every branch has a bounded deadline, typed
output and persistent result.

The graph retries transient failures without rerunning successful workers. Permanent
failures remain visible. Missing evidence produces a partial or failed result.

```mermaid
flowchart TD
  P[Planner] --> D{Dispatch unfinished tasks}
  D --> W1[Worker 1]
  D --> W2[Worker 2]
  D --> W3[Worker N]
  W1 --> C[Collect typed results]
  W2 --> C
  W3 --> C
  C --> R{Retryable work remains?}
  R -->|Within budget| D
  R -->|No| J[Coverage gate and judge]
  J --> O[Complete / partial / failed]
```

## Run the failure demonstration

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --frozen
uv run faultline --scenario transient
uv run faultline --scenario permanent
uv run faultline --scenario timeout
uv run python examples/failure_matrix.py
```

The fixture backend exercises real graph scheduling, checkpointing, retrieval, validation
and retry decisions with deterministic responses. It does not measure model reasoning.
The fault matrix repeats each scenario five times:

| Injected condition | Outcome | Target attempts | Successful siblings rerun? |
|---|---|---:|---|
| None | Complete | 1 | No |
| Transient connection error | Complete | 2 | No |
| Permanent error | Partial | 1 | No |
| Repeated timeout | Partial | 3 | No |
| Invalid citation | Partial | 1 | No |
| Judge rejects findings | Failed | 1 | No |
| All workers fail | Failed | 1 each | N/A |

[Measured matrix](reports/failure-matrix.json) · [Transient trace](reports/transient.json) ·
[Experiment notes](docs/experiment.md) · [Operations](docs/operations.md)

## Use a model

The live backend accepts chat completions with JSON-schema output support. Included
sources describe retrieval operations. Supply your own source collection with
`--sources sources.json`: a list of objects with `id` and `text`.

```bash
export LLM_BASE_URL=http://127.0.0.1:11434/v1
export LLM_MODEL=llama3:latest
uv run faultline --backend live \
  --question "How should we operate a reliable retrieval service?" \
  --output artifacts/research.json
```

Set `LLM_API_KEY` for authenticated providers. Pydantic validates responses locally.
Portable wire schemas omit unsupported grammar length constraints while retaining
local validation. `.env.example` is documentation, not automatically loaded configuration.

[A local Llama 3 run](reports/local-model-llama3.json) completed three workers and the judge.
[An earlier Llama 3.2 run](reports/local-model.json) failed its coverage gate. These are
integration checks, not reasoning benchmarks. The completed run also contains a weakly
supported storage-design claim that the judge accepted, illustrating the limits of model
judgment and exact-quote checks. See the experiment notes.

## Resume across processes

```bash
uv run faultline --run-id review-001 --pause-before-judge
uv run faultline --run-id review-001 --resume
```

SQLite persists completed workers. The second command resumes at the judge. A completed
run can be read again without worker execution. A run ID cannot be reused for new input;
resume checks the question, backend/model, endpoint, sources and settings fingerprint.

## Reliability contract

- At most three concurrent workers, with one to six unique planned task IDs.
- Transient network errors, HTTP 429 and 5xx retry at most three times with exponential
  backoff. Authentication and invalid-input failures do not retry.
- Results/events merge by stable keys. A failed sibling cannot erase completed work.
- Source IDs and quotes must match retrieved evidence exactly.
- A coverage gate (default two thirds) precedes judgment. Judge errors fail closed.
  Complete status additionally requires every planned task to succeed.

Fault scenarios target the fixture's `resilience` task; arbitrary live plans may use other IDs.

```bash
make check
make test
uv run pip-audit
```

Tests verify execution overlap, error classifications, bounded retries, persisted recovery,
run-ID conflicts, provider protocol and judge failure. The implementation uses the
[LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) and
[checkpoint persistence](https://docs.langchain.com/oss/python/langgraph/persistence).
It is a reproducible systems experiment, not a new multi-agent algorithm or production certification.
