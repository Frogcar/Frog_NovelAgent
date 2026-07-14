import unittest
from collections.abc import AsyncIterator
from uuid import uuid4

from backend.app.agents.conversation_reply_graph import (
    ConversationReplyAttempt,
    ConversationReplyGraph,
    ConversationReplyGraphCallbacks,
)
from backend.app.providers.mock import MockProvider
from backend.app.providers.types import StreamChunk, TextGenerationRequest, Usage
from backend.app.schemas.conversation import GenerationJobStatus, MessageRead
from backend.app.schemas.generation import GenerationEvent


class ConversationReplyGraphTests(unittest.IsolatedAsyncioTestCase):
    async def test_graph_streams_transitions_and_persists_only_after_validation(self) -> None:
        sequence = 0
        completed: list[str] = []

        def event(event_type: str, payload: dict[str, object]) -> GenerationEvent:
            nonlocal sequence
            result = GenerationEvent(
                eventId=str(uuid4()),
                jobId="job-1",
                type=event_type,
                timestamp="2026-07-10T00:00:00+00:00",
                sequence=sequence,
                payload=payload,
            )
            sequence += 1
            return result

        async def consume(
            _job_id: str,
            _provider: MockProvider,
            _request: TextGenerationRequest,
        ) -> AsyncIterator[StreamChunk | None]:
            yield StreamChunk(text="你好")
            yield None
            yield StreamChunk(text="。", usage=Usage(input_tokens=2, output_tokens=1, total_tokens=3))

        def complete(_context: object, run_id: str, content: str, *_tokens: int | None) -> MessageRead:
            completed.append(f"{run_id}:{content}")
            return MessageRead(
                localId="message-1",
                projectId="project-1",
                conversationId="conversation-1",
                role="assistant",
                content=content,
                status="completed",
                generationRunId=run_id,
                tokenUsage=None,
                modelConfigId="model-1",
                createdAt="2026-07-10T00:00:00+00:00",
                updatedAt="2026-07-10T00:00:00+00:00",
                deletedAt=None,
            )

        callbacks = ConversationReplyGraphCallbacks(
            load_context=lambda _job_id: {"history": []},
            build_request=lambda _context: TextGenerationRequest(
                messages=[{"role": "user", "content": "测试"}], temperature=0.7
            ),
            prepare_model=lambda _context: ("run-1", MockProvider(model="mock-model")),
            consume_stream=consume,
            ensure_not_cancelled=lambda _job_id: None,
            complete=complete,
            transition=lambda status: event("job.status_changed", {"status": status.value}),
            emit=event,
        )

        events = [
            event async for event in ConversationReplyGraph("job-1", callbacks).stream(ConversationReplyAttempt())
        ]

        self.assertEqual(completed, ["run-1:你好。"])
        self.assertEqual(
            [event.type for event in events],
            [
                "job.status_changed",
                "job.status_changed",
                "job.status_changed",
                "generation.delta",
                "heartbeat",
                "generation.usage",
                "generation.delta",
                "job.status_changed",
                "job.status_changed",
                "job.completed",
            ],
        )
        self.assertEqual(events[0].payload["status"], GenerationJobStatus.PREPARING_CONTEXT.value)
        self.assertEqual(events[-1].payload["status"], GenerationJobStatus.COMPLETED.value)
