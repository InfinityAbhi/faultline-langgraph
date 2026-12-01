from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Task(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,31}$")
    question: str = Field(min_length=3, max_length=1000)


class Plan(StrictModel):
    tasks: list[Task] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({task.id for task in self.tasks}) != len(self.tasks):
            raise ValueError("Task IDs must be unique")
        return self


class Source(StrictModel):
    id: str
    text: str


class Finding(StrictModel):
    claim: str = Field(min_length=1, max_length=3000)
    source_id: str
    quote: str = Field(min_length=1, max_length=3000)


class WorkerOutput(StrictModel):
    findings: list[Finding] = Field(min_length=1, max_length=5)


class Judgment(StrictModel):
    accepted: bool
    rationale: str = Field(min_length=1, max_length=3000)


class WorkerResult(StrictModel):
    task_id: str
    attempt: int
    status: Literal["succeeded", "retryable", "failed"]
    output: WorkerOutput | None = None
    error: str | None = None


class Settings(StrictModel):
    max_attempts: int = Field(default=3, ge=1, le=5)
    timeout_seconds: float = Field(default=30, gt=0, le=120)
    backoff_seconds: float = Field(default=0.1, ge=0, le=5)
    minimum_coverage: float = Field(default=2 / 3, gt=0, le=1)
    scenario: Literal[
        "healthy",
        "transient",
        "permanent",
        "timeout",
        "invalid-citation",
        "judge-reject",
        "all-fail",
    ] = "healthy"
