import asyncio
import hashlib
import json
import time
from typing import Annotated, TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import ValidationError

from faultline.backends import SOURCES, Backend, retrieve
from faultline.models import (
    Judgment,
    Plan,
    Settings,
    Source,
    Task,
    WorkerOutput,
    WorkerResult,
)


def merge_by_key(left: dict, right: dict) -> dict:
    """Stable keys make checkpoint replay overwrite an attempt rather than duplicate it."""
    return {**left, **right}


class State(TypedDict, total=False):
    question: str
    fingerprint: str
    plan: dict
    results: Annotated[dict[str, dict], merge_by_key]
    events: Annotated[dict[str, dict], merge_by_key]
    judgment: dict
    status: str
    coverage: float
    findings: list[dict]
    error: str


def validate_evidence(output: WorkerOutput, evidence: list[Source]) -> None:
    corpus = {source.id: source.text for source in evidence}
    for finding in output.findings:
        if finding.source_id not in corpus or finding.quote not in corpus[finding.source_id]:
            raise ValueError("Citation is not an exact quote from the worker's retrieved sources")


def fingerprint(question: str, backend: Backend, settings: Settings, sources: list[Source]) -> str:
    data = {
        "question": question,
        "backend": backend.name,
        "model": getattr(backend, "model", None),
        "endpoint": getattr(backend, "base", None),
        "settings": settings.model_dump(),
        "sources": [s.model_dump() for s in sources],
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def build_graph(
    backend: Backend,
    settings: Settings,
    checkpointer=None,
    *,
    sources: list[Source] | None = None,
    pause_before_judge: bool = False,
):
    sources = SOURCES if sources is None else sources
    if not sources or len({s.id for s in sources}) != len(sources):
        raise ValueError("Sources must be nonempty with unique IDs")

    async def planner(state: State):
        try:
            async with asyncio.timeout(settings.timeout_seconds):
                plan = await backend.plan(state["question"])
            plan = Plan.model_validate(plan)
            return {"plan": plan.model_dump(), "status": "running"}
        except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError):
            return {"status": "failed", "error": "planner_failed", "plan": {"tasks": []}}

    def dispatch(state: State):
        if state.get("error"):
            return END
        sends = []
        for task in state["plan"]["tasks"]:
            previous = state.get("results", {}).get(task["id"])
            if previous is None or previous["status"] == "retryable":
                sends.append(
                    Send(
                        "worker",
                        {
                            "task": task,
                            "attempt": 1 if previous is None else previous["attempt"] + 1,
                        },
                    )
                )
        return sends or "judge"

    async def worker(payload: dict):
        task = Task.model_validate(payload["task"])
        attempt = payload["attempt"]
        if attempt > 1:
            await asyncio.sleep(min(settings.backoff_seconds * 2 ** (attempt - 2), 5))
        start = time.time()
        status, error, output = "succeeded", None, None
        try:
            async with asyncio.timeout(settings.timeout_seconds):
                scenario = settings.scenario
                target = task.id == "resilience"
                if scenario == "all-fail" or (target and scenario == "permanent"):
                    raise ValueError("Injected permanent failure")
                if target and scenario == "transient" and attempt < 2:
                    raise ConnectionError("Injected transient failure")
                if target and scenario == "timeout":
                    await asyncio.sleep(settings.timeout_seconds * 2)
                evidence = retrieve(task.question, sources)
                output = WorkerOutput.model_validate(await backend.work(task, evidence))
                if target and scenario == "invalid-citation":
                    output.findings[0].source_id = "nonexistent-source"
                validate_evidence(output, evidence)
        except (
            TimeoutError,
            ConnectionError,
            httpx.TimeoutException,
            httpx.NetworkError,
        ) as exception:
            status = "retryable" if attempt < settings.max_attempts else "failed"
            error = type(exception).__name__
            output = None
        except httpx.HTTPStatusError as exception:
            transient = (
                exception.response.status_code == 429 or exception.response.status_code >= 500
            )
            status = "retryable" if transient and attempt < settings.max_attempts else "failed"
            error, output = f"http_{exception.response.status_code}", None
        except (ValueError, ValidationError, KeyError, IndexError) as exception:
            status, error, output = "failed", type(exception).__name__, None
        result = WorkerResult(
            task_id=task.id, attempt=attempt, status=status, error=error, output=output
        )
        event = {
            "task_id": task.id,
            "attempt": attempt,
            "started_at": start,
            "finished_at": time.time(),
            "status": status,
            "error": error,
        }
        return {
            "results": {task.id: result.model_dump()},
            "events": {f"{task.id}:{attempt}": event},
        }

    def collect(state: State):
        return {}

    async def judge(state: State):
        complete = [
            WorkerResult.model_validate(r)
            for r in state["results"].values()
            if r["status"] == "succeeded"
        ]
        coverage = len(complete) / len(state["plan"]["tasks"])
        findings = [finding for result in complete for finding in result.output.findings]
        if coverage < settings.minimum_coverage:
            judgment = Judgment(accepted=False, rationale="Insufficient successful worker coverage")
        else:
            try:
                async with asyncio.timeout(settings.timeout_seconds):
                    judgment = Judgment.model_validate(
                        await backend.judge(state["question"], findings)
                    )
                if settings.scenario == "judge-reject":
                    judgment = Judgment(accepted=False, rationale="Injected judgment rejection")
            except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError):
                judgment = Judgment(accepted=False, rationale="Judge unavailable or invalid output")
        status = "failed" if not judgment.accepted else ("complete" if coverage == 1 else "partial")
        return {
            "judgment": judgment.model_dump(),
            "coverage": coverage,
            "status": status,
            "findings": [finding.model_dump() for finding in findings],
        }

    graph = StateGraph(State)
    graph.add_node("planner", planner)
    graph.add_node("worker", worker)
    graph.add_node("collect", collect)
    graph.add_node("judge", judge)
    graph.add_edge(START, "planner")
    graph.add_conditional_edges("planner", dispatch, ["worker", "judge", END])
    graph.add_edge("worker", "collect")
    graph.add_conditional_edges("collect", dispatch, ["worker", "judge"])
    graph.add_edge("judge", END)
    return graph.compile(
        checkpointer=checkpointer, interrupt_before=["judge"] if pause_before_judge else []
    )
