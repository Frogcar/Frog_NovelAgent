from typing import Any

from pydantic import BaseModel


class GenerationEvent(BaseModel):
    eventId: str
    jobId: str
    type: str
    timestamp: str
    sequence: int
    payload: dict[str, Any]

    def to_sse(self) -> str:
        return f"id: {self.eventId}\nevent: {self.type}\ndata: {self.model_dump_json()}\n\n"
