import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import suppress
from dataclasses import dataclass
from time import monotonic
from uuid import uuid4

from backend.app.agents.conversation_reply_graph import (
    ConversationReplyAttempt,
    ConversationReplyGraph,
    ConversationReplyGraphCallbacks,
)
from backend.app.db.connection import get_connection
from backend.app.prompts.conversation_reply import PROMPT_ID, PROMPT_VERSION, build_conversation_request
from backend.app.providers import ProviderConfig, ProviderError, ProviderErrorCode, create_provider
from backend.app.providers.base import ModelProvider
from backend.app.providers.types import StreamChunk, TextGenerationRequest
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.generation_repository import GenerationRepository
from backend.app.repositories.skill_repository import SkillRepository
from backend.app.schemas.conversation import GenerationJobStatus, MessageRead
from backend.app.schemas.generation import GenerationEvent
from backend.app.security.secrets import SecretStore, get_secret_store
from backend.app.services.common import new_local_id, utc_now
from backend.app.services.conversation_service import message_from_row
from backend.app.workflows.job_state import TERMINAL_STATUSES, validate_transition

HEARTBEAT_SECONDS = 10.0
CANCEL_POLL_SECONDS = 0.1
_STREAM_END = object()


class JobCancelled(Exception):
    pass


@dataclass(frozen=True)
class ExecutionContext:
    job: dict[str, object]
    model: dict[str, object]
    history: list[dict[str, object]]
    conversation: dict[str, object]
    stage_name: str | None
    skills: list[dict[str, object]]
    formal_context: str


class EventBuilder:
    def __init__(self, job_id: str) -> None:
        self.job_id = job_id
        self.sequence = 0

    def create(self, event_type: str, payload: dict[str, object]) -> GenerationEvent:
        event = GenerationEvent(
            eventId=str(uuid4()),
            jobId=self.job_id,
            type=event_type,
            timestamp=utc_now(),
            sequence=self.sequence,
            payload=payload,
        )
        self.sequence += 1
        return event


class ConversationReplyWorkflow:
    def __init__(self, secret_store: SecretStore | None = None) -> None:
        self._secret_store = secret_store or get_secret_store()

    async def stream(
        self,
        job_id: str,
        *,
        source_message: MessageRead | None = None,
        is_retry: bool = False,
    ) -> AsyncIterator[GenerationEvent]:
        events = EventBuilder(job_id)
        attempt = ConversationReplyAttempt()
        initial_type = "job.status_changed" if is_retry else "job.created"
        initial_payload: dict[str, object] = {"status": GenerationJobStatus.QUEUED.value}
        if source_message is not None:
            initial_payload["sourceMessage"] = source_message.model_dump(mode="json")
        yield events.create(initial_type, initial_payload)

        try:
            callbacks = ConversationReplyGraphCallbacks(
                load_context=self._load_context,
                build_request=self._build_request,
                prepare_model=self._prepare_model,
                consume_stream=self._consume_provider_stream,
                ensure_not_cancelled=self._raise_if_cancelled,
                complete=self._complete,
                transition=lambda target: self._transition_event(job_id, target, events),
                emit=events.create,
            )
            graph = ConversationReplyGraph(job_id, callbacks)
            async for event in graph.stream(attempt):
                yield event
        except JobCancelled:
            self._finish_terminal(
                job_id,
                attempt.run_id,
                GenerationJobStatus.CANCELLED,
                attempt.input_tokens,
                attempt.output_tokens,
                "cancelled",
                "用户取消了生成任务。",
            )
            yield events.create(
                "job.cancelled",
                {
                    "status": GenerationJobStatus.CANCELLED.value,
                    "message": "生成已取消；作者消息已保存，未完成回复未写入历史。",
                    "partialDiscarded": bool(attempt.partial_text),
                },
            )
        except ProviderError as error:
            self._finish_terminal(
                job_id,
                attempt.run_id,
                GenerationJobStatus.FAILED,
                attempt.input_tokens,
                attempt.output_tokens,
                error.code.value,
                error.message,
            )
            yield events.create(
                "job.failed",
                {
                    "status": GenerationJobStatus.FAILED.value,
                    "code": error.code.value,
                    "message": error.message,
                    "retryable": error.retryable,
                    "userMessageSaved": True,
                    "partialDiscarded": bool(attempt.partial_text),
                },
            )
        except (asyncio.CancelledError, GeneratorExit):
            self._mark_interrupted(job_id, attempt.run_id, attempt.input_tokens, attempt.output_tokens)
            raise
        except Exception:
            message = "生成任务出现未知错误；作者消息已保存，可以重试。"
            self._finish_terminal(
                job_id,
                attempt.run_id,
                GenerationJobStatus.FAILED,
                attempt.input_tokens,
                attempt.output_tokens,
                ProviderErrorCode.UNKNOWN_PROVIDER_ERROR.value,
                message,
            )
            yield events.create(
                "job.failed",
                {
                    "status": GenerationJobStatus.FAILED.value,
                    "code": ProviderErrorCode.UNKNOWN_PROVIDER_ERROR.value,
                    "message": message,
                    "retryable": True,
                    "userMessageSaved": True,
                    "partialDiscarded": bool(attempt.partial_text),
                },
            )

    def _load_context(self, job_id: str) -> ExecutionContext:
        with get_connection() as connection:
            generations = GenerationRepository(connection)
            job = generations.get(job_id)
            if job is None:
                raise ProviderError(ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, "生成任务不存在。")
            conversation_id = str(job.get("conversationId") or "")
            conversations = ConversationRepository(connection)
            conversation = conversations.get_active(conversation_id, str(job["projectId"]))
            if conversation is None:
                raise ProviderError(ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, "创作会话已归档，无法继续生成。")
            model = conversations.get_ready_model(str(job["projectId"]))
            if model is None:
                raise ProviderError(ProviderErrorCode.MODEL_NOT_FOUND, "项目默认模型未就绪，请重新测试或选择模型。")
            history = conversations.list_messages(conversation_id, limit=50)
            stage_name = None
            if conversation.get("stageId"):
                stage = connection.execute(
                    "SELECT name FROM stages WHERE localId = ? AND deletedAt IS NULL",
                    (conversation["stageId"],),
                ).fetchone()
                stage_name = str(stage[0]) if stage else "当前阶段"
            skills = SkillRepository(connection).list_for_project(str(job["projectId"]))
            formal_context = self._load_formal_context(
                connection,
                str(job["projectId"]),
                str(conversation.get("stageId") or "") or None,
            )
        return ExecutionContext(
            job=job,
            model=model,
            history=history,
            conversation=conversation,
            stage_name=stage_name,
            skills=skills,
            formal_context=formal_context,
        )

    @staticmethod
    def _build_request(context: ExecutionContext) -> TextGenerationRequest:
        return build_conversation_request(
            context.history,
            temperature=float(context.model.get("temperature") or 0.7),
            stage_name=context.stage_name,
            skills=context.skills,
            formal_context=context.formal_context,
        )

    @staticmethod
    def _load_formal_context(connection, project_id: str, stage_id: str | None) -> str:
        project_plan = connection.execute(
            "SELECT * FROM project_plans WHERE projectId = ? AND deletedAt IS NULL",
            (project_id,),
        ).fetchone()
        characters = connection.execute(
            "SELECT name, roleType, summary, coreGoal FROM characters "
            "WHERE projectId = ? AND deletedAt IS NULL AND status = 'approved' ORDER BY importance DESC LIMIT 30",
            (project_id,),
        ).fetchall()
        threads = connection.execute(
            "SELECT type, title, description FROM story_threads "
            "WHERE projectId = ? AND deletedAt IS NULL AND status IN ('planned', 'active') LIMIT 30",
            (project_id,),
        ).fetchall()
        scope_backgrounds = connection.execute(
            "SELECT name, category, summary, content FROM background_items "
            "WHERE projectId = ? AND stageId IS NULL AND deletedAt IS NULL AND status = 'approved' "
            "ORDER BY importance DESC LIMIT 40",
            (project_id,),
        ).fetchall()
        value: dict[str, object] = {
            "projectPlanning": dict(project_plan) if project_plan else None,
            "mainCharacters": [dict(row) for row in characters],
            "storyThreads": [dict(row) for row in threads],
            "projectWorldview": [dict(row) for row in scope_backgrounds],
        }
        if stage_id:
            stage = connection.execute(
                "SELECT * FROM stages WHERE localId = ? AND deletedAt IS NULL", (stage_id,)
            ).fetchone()
            backgrounds = connection.execute(
                "SELECT name, category, summary, content FROM background_items "
                "WHERE stageId = ? AND deletedAt IS NULL AND status = 'approved' "
                "ORDER BY importance DESC LIMIT 60",
                (stage_id,),
            ).fetchall()
            value["currentStage"] = dict(stage) if stage else None
            value["stageBackgrounds"] = [dict(row) for row in backgrounds]
        return json.dumps(value, ensure_ascii=False)[:20_000]

    def _prepare_model(self, context: ExecutionContext) -> tuple[str, ModelProvider]:
        return self._create_run(context), self._create_provider(context.model)

    def _create_provider(self, model: dict[str, object]) -> ModelProvider:
        secret_ref = str(model.get("secretRef") or "")
        api_key = self._secret_store.get(secret_ref) or "" if secret_ref else ""
        return create_provider(
            ProviderConfig(
                provider_type=str(model.get("providerType") or "custom"),
                base_url=str(model.get("baseUrl") or ""),
                api_key=api_key,
                model=str(model.get("model") or ""),
            )
        )

    def _create_run(self, context: ExecutionContext) -> str:
        run_id = new_local_id()
        now = utc_now()
        with get_connection() as connection:
            GenerationRepository(connection).insert_run(
                (
                    run_id,
                    now,
                    now,
                    str(context.job["localId"]),
                    str(context.job["projectId"]),
                    str(context.model.get("providerType") or "custom"),
                    str(context.model.get("model") or ""),
                    PROMPT_ID,
                    PROMPT_VERSION,
                    now,
                )
            )
            SkillRepository(connection).link_run(run_id, context.skills, now)
        return run_id

    async def _consume_provider_stream(
        self,
        job_id: str,
        provider: ModelProvider,
        request: TextGenerationRequest,
    ) -> AsyncIterator[StreamChunk | None]:
        queue: asyncio.Queue[object] = asyncio.Queue()
        producer = asyncio.create_task(self._pump_stream(provider, request, queue))
        last_event_at = monotonic()
        try:
            while True:
                self._raise_if_cancelled(job_id)
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=CANCEL_POLL_SECONDS)
                except TimeoutError:
                    if monotonic() - last_event_at >= HEARTBEAT_SECONDS:
                        last_event_at = monotonic()
                        yield None
                    continue
                if item is _STREAM_END:
                    return
                if isinstance(item, Exception):
                    raise item
                if not isinstance(item, StreamChunk):
                    raise ProviderError(
                        ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                        "Provider 返回了无法识别的流式事件。",
                    )
                last_event_at = monotonic()
                yield item
        finally:
            if not producer.done():
                producer.cancel()
            with suppress(asyncio.CancelledError):
                await producer

    async def _pump_stream(
        self,
        provider: ModelProvider,
        request: TextGenerationRequest,
        queue: asyncio.Queue[object],
    ) -> None:
        try:
            async for chunk in provider.stream_text(request):
                await queue.put(chunk)
        except Exception as error:
            await queue.put(error)
        finally:
            await queue.put(_STREAM_END)

    def _transition_event(
        self,
        job_id: str,
        target: GenerationJobStatus,
        events: EventBuilder,
    ) -> GenerationEvent:
        with get_connection() as connection:
            repository = GenerationRepository(connection)
            row = repository.get(job_id)
            if row is None:
                raise RuntimeError("生成任务不存在")
            current = GenerationJobStatus(str(row["status"]))
            validate_transition(current, target)
            repository.set_status(job_id, target.value, utc_now())
        return events.create("job.status_changed", {"status": target.value})

    def _raise_if_cancelled(self, job_id: str) -> None:
        with get_connection() as connection:
            if GenerationRepository(connection).is_cancel_requested(job_id):
                raise JobCancelled

    def _complete(
        self,
        context: ExecutionContext,
        run_id: str,
        content: str,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> MessageRead:
        now = utc_now()
        message_id = new_local_id()
        usage = json.dumps(
            {
                key: value
                for key, value in {"inputTokens": input_tokens, "outputTokens": output_tokens}.items()
                if value is not None
            }
        )
        with get_connection() as connection:
            generations = GenerationRepository(connection)
            row = generations.get(str(context.job["localId"]))
            if row is None:
                raise RuntimeError("生成任务不存在")
            validate_transition(GenerationJobStatus(str(row["status"])), GenerationJobStatus.COMPLETED)
            conversations = ConversationRepository(connection)
            conversations.insert_message(
                (
                    message_id,
                    now,
                    now,
                    str(context.job["projectId"]),
                    str(context.job["conversationId"]),
                    "assistant",
                    content,
                    "completed",
                    run_id,
                    usage,
                    str(context.model["localId"]),
                )
            )
            generations.finish_run(
                run_id,
                status="completed",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                error_code=None,
                error_summary=None,
                finished_at=now,
            )
            generations.set_status(str(context.job["localId"]), GenerationJobStatus.COMPLETED.value, now)
            conversations.touch(str(context.job["conversationId"]), now)
            message = conversations.get_message(message_id)
        if message is None:
            raise RuntimeError("AI 消息保存后无法读取")
        return message_from_row(message)

    def _finish_terminal(
        self,
        job_id: str,
        run_id: str | None,
        status: GenerationJobStatus,
        input_tokens: int | None,
        output_tokens: int | None,
        error_code: str,
        error_summary: str,
    ) -> None:
        now = utc_now()
        with get_connection() as connection:
            repository = GenerationRepository(connection)
            row = repository.get(job_id)
            if row is None or GenerationJobStatus(str(row["status"])) in TERMINAL_STATUSES:
                return
            if run_id:
                repository.finish_run(
                    run_id,
                    status=status.value,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    error_code=error_code,
                    error_summary=error_summary,
                    finished_at=now,
                )
            repository.set_status(job_id, status.value, now)

    def _mark_interrupted(
        self,
        job_id: str,
        run_id: str | None,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> None:
        self._finish_terminal(
            job_id,
            run_id,
            GenerationJobStatus.INTERRUPTED,
            input_tokens,
            output_tokens,
            "interrupted",
            "客户端断开或应用关闭，任务未完成。",
        )
