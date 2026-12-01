"""Reproduce the fixture fault matrix without credentials or external services."""

import asyncio
import json
import statistics
import tempfile
import time
from pathlib import Path

from faultline.backends import FixtureBackend
from faultline.models import Settings
from faultline.runner import run


async def main():
    reports = Path("reports")
    reports.mkdir(exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "matrix.db"
        for scenario in Settings.model_fields["scenario"].annotation.__args__:
            trials = []
            for repeat in range(5):
                start = time.perf_counter()
                result = await run(
                    "How should we operate a reliable retrieval service?",
                    FixtureBackend(),
                    Settings(scenario=scenario, timeout_seconds=0.1, backoff_seconds=0.01),
                    database,
                    f"{scenario}-{repeat}",
                )
                trials.append(
                    {
                        "status": result["status"],
                        "elapsed_ms": (time.perf_counter() - start) * 1000,
                        "coverage": result["coverage"],
                        "attempts": len(result["events"]),
                    }
                )
                if repeat == 0:
                    (reports / f"{scenario}.json").write_text(json.dumps(result, indent=2) + "\n")
            rows.append(
                {
                    "scenario": scenario,
                    "trials": trials,
                    "median_ms": statistics.median(t["elapsed_ms"] for t in trials),
                }
            )
    report = {
        "backend": "deterministic fixture",
        "repeats": 5,
        "purpose": "Control-flow and fault-handling experiment, not a measure of LLM reasoning",
        "scenarios": rows,
    }
    (reports / "failure-matrix.json").write_text(json.dumps(report, indent=2) + "\n")
    for row in rows:
        print(row["scenario"], row["trials"][0]["status"], f"median={row['median_ms']:.1f}ms")


asyncio.run(main())
