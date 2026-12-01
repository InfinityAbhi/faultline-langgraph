import asyncio

import pytest
from pydantic import ValidationError

from faultline.backends import FixtureBackend
from faultline.graph import merge_by_key
from faultline.models import Plan, Settings, Task
from faultline.runner import run

QUESTION = "How should we operate a reliable retrieval service?"


@pytest.mark.parametrize(
    "scenario,status,attempts",
    [
        ("healthy", "complete", 1),
        ("transient", "complete", 2),
        ("permanent", "partial", 1),
        ("timeout", "partial", 3),
        ("invalid-citation", "partial", 1),
        ("judge-reject", "failed", 1),
        ("all-fail", "failed", 1),
    ],
)
async def test_fault_matrix(tmp_path, scenario, status, attempts):
    result = await run(
        QUESTION,
        FixtureBackend(),
        Settings(scenario=scenario, timeout_seconds=0.08, backoff_seconds=0),
        tmp_path / "runs.db",
        scenario,
    )
    assert result["status"] == status
    assert result["results"]["resilience"]["attempt"] == attempts
    if scenario != "all-fail":
        assert result["results"]["retrieval"]["attempt"] == 1
        assert result["results"]["operations"]["attempt"] == 1
    if status == "partial":
        assert result["coverage"] == 2 / 3
        assert all(f["source_id"] != "nonexistent-source" for f in result["findings"])
    if scenario == "transient":
        assert result["events"]["resilience:1"]["status"] == "retryable"
        assert result["events"]["resilience:2"]["status"] == "succeeded"


async def test_workers_actually_overlap(tmp_path):
    result = await run(QUESTION, FixtureBackend(), Settings(), tmp_path / "runs.db", "parallel")
    events = list(result["events"].values())
    assert max(e["started_at"] for e in events) < min(e["finished_at"] for e in events)


async def test_resume_retains_worker_results_and_is_idempotent(tmp_path):
    class Counting(FixtureBackend):
        calls = 0

        async def work(self, task, evidence):
            self.calls += 1
            return await super().work(task, evidence)

    backend = Counting()
    arguments = (QUESTION, backend, Settings(), tmp_path / "runs.db", "resume")
    paused = await run(*arguments, pause=True)
    assert paused["status"] == "paused" and backend.calls == 3
    resumed = await run(*arguments, resume=True)
    assert resumed["status"] == "complete" and backend.calls == 3
    assert resumed["events"] == paused["events"]
    assert (await run(*arguments, resume=True)) == resumed
    with pytest.raises(ValueError, match="already exists"):
        await run(*arguments)
    with pytest.raises(ValueError, match="compatible checkpoint"):
        await run("different question", *arguments[1:], resume=True)


async def test_planner_timeout_is_explicit_failure(tmp_path):
    class Slow(FixtureBackend):
        async def plan(self, question):
            await asyncio.sleep(1)

    result = await run(QUESTION, Slow(), Settings(timeout_seconds=0.01), tmp_path / "x.db", "slow")
    assert result["status"] == "failed" and result["error"] == "planner_failed"
    assert not result["results"]


async def test_judge_error_never_approves(tmp_path):
    class Broken(FixtureBackend):
        async def judge(self, question, findings):
            raise ValueError("malformed judgment")

    result = await run(QUESTION, Broken(), Settings(), tmp_path / "x.db", "judge")
    assert result["status"] == "failed" and not result["judgment"]["accepted"]


def test_unique_plan_ids_and_replay_reducer():
    with pytest.raises(ValidationError):
        Plan(tasks=[Task(id="same", question="one"), Task(id="same", question="two")])
    assert merge_by_key({"task:1": 1}, {"task:1": 2}) == {"task:1": 2}
