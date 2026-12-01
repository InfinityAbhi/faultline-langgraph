from pathlib import Path

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from faultline.backends import SOURCES, Backend
from faultline.graph import build_graph, fingerprint
from faultline.models import Settings, Source


async def run(
    question: str,
    backend: Backend,
    settings: Settings,
    database: Path,
    run_id: str,
    *,
    resume: bool = False,
    pause: bool = False,
    sources: list[Source] | None = None,
) -> dict:
    if not question.strip() or len(question) > 3000 or not run_id or len(run_id) > 100:
        raise ValueError("Supply a nonempty question (<=3000 chars) and run ID (<=100 chars)")
    sources = SOURCES if sources is None else sources
    database.parent.mkdir(parents=True, exist_ok=True)
    config = {"configurable": {"thread_id": run_id}, "max_concurrency": 3, "recursion_limit": 30}
    signature = fingerprint(question, backend, settings, sources)
    async with AsyncSqliteSaver.from_conn_string(str(database)) as saver:
        graph = build_graph(backend, settings, saver, sources=sources, pause_before_judge=pause)
        snapshot = await graph.aget_state(config)
        if resume:
            if not snapshot.values or snapshot.values.get("fingerprint") != signature:
                raise ValueError(
                    "No compatible checkpoint: question, model, sources and settings must match"
                )
            if not snapshot.next:
                return dict(snapshot.values)
            initial = None
        else:
            if snapshot.values:
                raise ValueError("Run ID already exists; use --resume or a fresh --run-id")
            initial = {"question": question, "fingerprint": signature, "results": {}, "events": {}}
        result = await graph.ainvoke(initial, config)
        snapshot = await graph.aget_state(config)
        if snapshot.next:
            result["status"] = "paused"
        return result
