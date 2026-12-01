# Failure and recovery experiment

## Design

Test whether a failed worker discards completed work, timeouts exhaust a finite budget,
checkpoint recovery repeats workers, and the final result exposes missing evidence.

The fixture planner returns retrieval, resilience and operations tasks. LangGraph `Send`
fans out at concurrency three. Workers retrieve local records and return typed findings.
Results merge by task ID; events merge by task and attempt. Collection redispatches only
retryable tasks. Successful and permanently failed tasks are retained.

The seven-scenario matrix runs five repetitions each. Faults target `resilience`, except
`all-fail`. Fixture workers yield 30 ms to expose overlap. Experiments use a 100 ms deadline
and 10 ms initial backoff. Timing measures framework/checkpoint overhead under these
settings, not remote model latency.

Transient faults occur only on attempt one. Permanent and invalid-citation faults fail
once. Timeouts exhaust three attempts. Judge rejection fails after all workers finish.
Two-thirds coverage permits partial results but never complete status. All seven expected
outcomes held across the 35 recorded fixture runs.

Separate tests check overlapping start/finish intervals, pause before the judge, close
and reopen the checkpoint database, resume, and count backend calls. Completed workers
are not repeated at this boundary. This is not a claim of exactly-once external effects
under arbitrary process crashes.

## Live observations

The initial Llama 3.2 run produced invalid outputs; only half of six workers survived,
so the coverage gate rejected it. With concise instructions and all four source records
available, a Llama 3 run completed three workers. The model and prompt changed together:
this is not a controlled model comparison.

The successful run connects robust storage design to nDCG measurement although its
quote only discusses retrieval evaluation. The judge accepted the claim. This concrete
counterexample demonstrates that schema validity, exact quotations and a model judge
do not prove entailment. Complete means the execution contract passed. Consequential
uses need independent semantic evaluation or expert review.

## Limits and extensions

Sources are a small authored collection. Lexical-overlap retrieval is a tool for this
control-flow experiment. No agent performs external writes; there are no general reasoning
benchmark scores. Predictable fixture outcomes are not statistical reliability estimates
for arbitrary model/provider failures.

Next studies should include labeled entailment, independent judges, varied fault rates,
randomized delays, simultaneous failures, process termination during checkpoints and
task-side idempotency. Record token cost and end-to-end deadlines. Prompt iteration needs
a development split before held-out quality claims.

## References

- [LangGraph workflows](https://docs.langchain.com/oss/python/langgraph/workflows-agents)
- [State, reducers and Send](https://docs.langchain.com/oss/python/langgraph/graph-api)
- [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
