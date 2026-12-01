import json

import httpx
import pytest

from faultline.backends import LiveBackend
from faultline.models import Settings
from faultline.runner import run
from faultline.schemas import wire_schema


def test_portable_schema_retains_types_and_required_fields():
    original = {
        "type": "object",
        "required": ["claim"],
        "properties": {"claim": {"type": "string", "maxLength": 3000}},
    }
    transformed = wire_schema(original)
    assert transformed["properties"]["claim"] == {"type": "string"}
    assert transformed["required"] == ["claim"]
    assert "maxLength" in original["properties"]["claim"]


async def test_live_protocol_through_graph_with_transient_http_failure(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_BASE_URL", "https://model.example/v1")
    monkeypatch.setenv("LLM_MODEL", "test")
    calls = {"Plan": 0, "WorkerOutput": 0, "Judgment": 0}

    def handle(request):
        body = json.loads(request.content)
        name = body["response_format"]["json_schema"]["name"]
        calls[name] += 1
        if name == "Plan":
            content = {"tasks": [{"id": "task", "question": "What should we evaluate?"}]}
        elif name == "WorkerOutput":
            if calls[name] == 1:
                return httpx.Response(429, json={"error": "rate limited"})
            content = {
                "findings": [
                    {
                        "claim": "Evaluate retrieval independently.",
                        "source_id": "retrieval",
                        "quote": "Evaluate retrieval separately from generation.",
                    }
                ]
            }
        else:
            content = {"accepted": True, "rationale": "Evidence supports the claim"}
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(content)}}]}
        )

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs),
    )
    result = await run(
        "What should we evaluate?",
        LiveBackend(),
        Settings(backoff_seconds=0),
        tmp_path / "runs.db",
        "http",
    )
    assert result["status"] == "complete"
    assert calls == {"Plan": 1, "WorkerOutput": 2, "Judgment": 1}


@pytest.mark.parametrize("status,expected_calls", [(401, 1), (503, 3)])
async def test_http_failure_classification(monkeypatch, tmp_path, status, expected_calls):
    from faultline.backends import FixtureBackend

    class Broken(FixtureBackend):
        calls = 0

        async def work(self, task, evidence):
            self.calls += 1
            response = httpx.Response(
                status, request=httpx.Request("POST", "https://model.example")
            )
            response.raise_for_status()

    backend = Broken()
    result = await run(
        "Check failures", backend, Settings(backoff_seconds=0), tmp_path / "x.db", "errors"
    )
    assert result["status"] == "failed"
    assert backend.calls == 3 * expected_calls
