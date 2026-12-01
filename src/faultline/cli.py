import argparse
import asyncio
import json
import os
import uuid
from pathlib import Path

from faultline.backends import FixtureBackend, LiveBackend
from faultline.models import Settings, Source
from faultline.runner import run

QUESTION = "How should we operate a reliable retrieval service?"


def main():
    parser = argparse.ArgumentParser(
        description="Run a persistent planner / parallel workers / judge graph"
    )
    parser.add_argument("--question", default=QUESTION)
    parser.add_argument("--backend", choices=["fixture", "live"], default="fixture")
    parser.add_argument(
        "--scenario",
        choices=list(Settings.model_fields["scenario"].annotation.__args__),
        default="healthy",
    )
    parser.add_argument("--database", type=Path, default=Path("artifacts/checkpoints.db"))
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--pause-before-judge", action="store_true")
    parser.add_argument("--sources", type=Path, help="JSON list of source objects with id and text")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.resume and not args.run_id:
        parser.error("--resume requires --run-id")
    run_id = args.run_id or uuid.uuid4().hex
    sources = (
        [Source.model_validate(s) for s in json.loads(args.sources.read_text())]
        if args.sources
        else None
    )
    settings = Settings(
        scenario=args.scenario, timeout_seconds=0.1 if args.backend == "fixture" else 30
    )
    result = asyncio.run(
        run(
            args.question,
            FixtureBackend() if args.backend == "fixture" else LiveBackend(),
            settings,
            args.database,
            run_id,
            resume=args.resume,
            pause=args.pause_before_judge,
            sources=sources,
        )
    )
    report = {
        "run_id": run_id,
        "backend": args.backend,
        "model": os.environ.get("LLM_MODEL") if args.backend == "live" else None,
        **result,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
