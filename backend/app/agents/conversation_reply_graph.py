from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from backend.app.providers import ProviderError, ProviderErrorCode
from backend.app.providers.base import ModelProvider
from backend.app.providers.types import StreamChunk, TextGenerationRequest
from backend.app.schemas.conversation import GenerationJobStatus, MessageRead
from backend.app.schemas.generation import GenerationEvent


@dataclass
class ConversationReplyAttempt:
    """一次可观察但不持久化的图执行状态。"""

    context: Any | None = None
    request: TextGenerationRequest | None = None
    provider: ModelProvider | None = None
    run_id: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    partial_text: str = ""


class ConversationReplyGraphState(TypedDict):
    attempt: ConversationReplyAttempt


@dataclass(frozen=True)
class ConversationReplyGraphCallbacks:
    load_context: Callable[[str], Any]
    build_request: Callable[[Any], TextGenerationRequest]
    prepare_model: Callable[[Any], tuple[str, ModelProvider]]
    consume_stream: Callable[[str, ModelProvider, TextGenerationRequest], AsyncIterator[StreamChunk | None]]
    ensure_not_cancelled: Callable[[str], None]
    complete: Callable[[Any, str, str, int | None, int | None], MessageRead]
    transition: Callable[[GenerationJobStatus], GenerationEvent]
    emit: Callable[[str, dict[str, object]], GenerationEvent]


class ConversationReplyGraph:
    """用 LangGraph 编排单轮创作回复，不开放工具调用或自主路由。"""

    def __init__(self, job_id: str, callbacks: ConversationReplyGraphCallbacks) -> None:
        self._job_id = job_id
        self._callbacks = callbacks
        graph = StateGraph(ConversationReplyGraphState)
        graph.add_node("prepare_context", self._prepare_context)
        graph.add_node("request_model", self._request_model)
        graph.add_node("stream_reply", self._stream_reply)
        graph.add_node("validate_reply", self._validate_reply)
        graph.add_node("save_reply", self._save_reply)
        graph.add_edge(START, "prepare_context")
        graph.add_edge("prepare_context", "request_model")
        graph.add_edge("request_model", "stream_reply")
        graph.add_edge("stream_reply", "validate_reply")
        graph.add_edge("validate_reply", "save_reply")
        graph.add_edge("save_reply", END)
        self._graph = graph.compile(name="conversation_reply")

    async def stream(self, attempt: ConversationReplyAttempt) -> AsyncIterator[GenerationEvent]:
        async for value in self._graph.astream({"attempt": attempt}, stream_mode="custom"):
            yield GenerationEvent.model_validate(value)

    async def _prepare_context(self, state: ConversationReplyGraphState) -> dict[str, object]:
        attempt = state["attempt"]
        self._callbacks.ensure_not_cancelled(self._job_id)
        self._write(self._callbacks.transition(GenerationJobStatus.PREPARING_CONTEXT))
        attempt.context = self._callbacks.load_context(self._job_id)
        attempt.request = self._callbacks.build_request(attempt.context)
        return {}

    async def _request_model(self, state: ConversationReplyGraphState) -> dict[str, object]:
        attempt = state["attempt"]
        self._callbacks.ensure_not_cancelled(self._job_id)
        self._write(self._callbacks.transition(GenerationJobStatus.REQUESTING_MODEL))
        attempt.run_id, attempt.provider = self._callbacks.prepare_model(attempt.context)
        return {}

    async def _stream_reply(self, state: ConversationReplyGraphState) -> dict[str, object]:
        attempt = state["attempt"]
        if attempt.provider is None or attempt.request is None:
            raise RuntimeError("创作回复缺少已准备的模型请求。")
        self._callbacks.ensure_not_cancelled(self._job_id)
        self._write(self._callbacks.transition(GenerationJobStatus.STREAMING))
        async for item in self._callbacks.consume_stream(self._job_id, attempt.provider, attempt.request):
            if item is None:
                self._write(self._callbacks.emit("heartbeat", {}))
                continue
            if item.usage is not None:
                attempt.input_tokens = item.usage.input_tokens
                attempt.output_tokens = item.usage.output_tokens
                self._write(
                    self._callbacks.emit(
                        "generation.usage",
                        {
                            "inputTokens": item.usage.input_tokens,
                            "outputTokens": item.usage.output_tokens,
                            "totalTokens": item.usage.total_tokens,
                        },
                    )
                )
            if item.text:
                attempt.partial_text += item.text
                self._write(self._callbacks.emit("generation.delta", {"text": item.text}))
        return {}

    async def _validate_reply(self, state: ConversationReplyGraphState) -> dict[str, object]:
        attempt = state["attempt"]
        self._callbacks.ensure_not_cancelled(self._job_id)
        if not attempt.partial_text.strip():
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "模型没有返回可保存的文本内容。",
            )
        self._write(self._callbacks.transition(GenerationJobStatus.VALIDATING))
        return {}

    async def _save_reply(self, state: ConversationReplyGraphState) -> dict[str, object]:
        attempt = state["attempt"]
        if attempt.context is None or attempt.run_id is None:
            raise RuntimeError("创作回复缺少保存所需的执行上下文。")
        self._write(self._callbacks.transition(GenerationJobStatus.SAVING))
        message = self._callbacks.complete(
            attempt.context,
            attempt.run_id,
            attempt.partial_text,
            attempt.input_tokens,
            attempt.output_tokens,
        )
        self._write(
            self._callbacks.emit(
                "job.completed",
                {"status": GenerationJobStatus.COMPLETED.value, "message": message.model_dump(mode="json")},
            )
        )
        return {}

    @staticmethod
    def _write(event: GenerationEvent) -> None:
        get_stream_writer()(event.model_dump(mode="json"))
