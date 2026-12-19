from typing import TypedDict
from uuid import UUID


class RunState(TypedDict, total=False):
    subject: UUID
    run_id: UUID
    feedback: dict
    memory: bool
    experiment: bool
    issues: list[dict]
    model_tokens: int
    documents: list[dict]
    decisions: list[dict]
    ticket_ids: list[str]
    events: list[dict]
    paired: dict
    retention: dict
    model_ms: int
    provider: str
    model: str
    ai_provider: str
