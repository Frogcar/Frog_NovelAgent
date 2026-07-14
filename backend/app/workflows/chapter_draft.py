import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass

from backend.app.agents.conversation_reply_graph import (
    ConversationReplyAttempt,
    ConversationReplyGraph,
    ConversationReplyGraphCallbacks,
)
from backend.app.db.connection import get_connection
from backend.app.prompts.chapter_draft import PROMPT_ID, PROMPT_VERSION, build_chapter_draft_prompt
from backend.app.providers import ProviderError, ProviderErrorCode
from backend.app.providers.types import TextGenerationRequest
from backend.app.repositories.conversation_repository import ConversationRepository
from backend.app.repositories.generation_repository import GenerationRepository
from backend.app.repositories.skill_repository import SkillRepository
from backend.app.repositories.writing_repository import WritingRepository
from backend.app.schemas.conversation import GenerationJobStatus
from backend.app.schemas.generation import GenerationEvent
from backend.app.schemas.writing import ChapterRevisionRead
from backend.app.services.common import new_local_id, utc_now
from backend.app.workflows.conversation_reply import (
    ConversationReplyWorkflow,
    EventBuilder,
    JobCancelled,
)


@dataclass(frozen=True)
class ChapterExecutionContext:
    job: dict[str, object]
    model: dict[str, object]
    snapshot: dict[str, object]
    chapter: dict[str, object]
    skills: list[dict[str, object]]


class ChapterDraftWorkflow(ConversationReplyWorkflow):
    async def stream(self, job_id: str) -> AsyncIterator[GenerationEvent]:
        events = EventBuilder(job_id)
        attempt = ConversationReplyAttempt()
        yield events.create("job.created", {"status": GenerationJobStatus.QUEUED.value})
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
            async for event in ConversationReplyGraph(job_id, callbacks).stream(attempt):
                yield event
        except JobCancelled:
            self._finish_chapter_terminal(
                job_id, attempt.run_id, GenerationJobStatus.CANCELLED, "cancelled", "用户取消了章节生成"
            )
            yield events.create(
                "job.cancelled",
                {
                    "status": "cancelled",
                    "message": "生成已取消，未完成正文没有写入版本历史。",
                    "partialDiscarded": bool(attempt.partial_text),
                },
            )
        except ProviderError as error:
            self._finish_chapter_terminal(
                job_id, attempt.run_id, GenerationJobStatus.FAILED, error.code.value, error.message
            )
            yield events.create(
                "job.failed",
                {
                    "status": "failed",
                    "code": error.code.value,
                    "message": error.message,
                    "retryable": error.retryable,
                    "partialDiscarded": bool(attempt.partial_text),
                },
            )
        except (asyncio.CancelledError, GeneratorExit):
            self._finish_chapter_terminal(
                job_id, attempt.run_id, GenerationJobStatus.INTERRUPTED, "interrupted", "桌面端断开了生成流"
            )
            raise
        except Exception:
            message = "章节生成出现未知错误，未完成正文没有写入版本历史。"
            self._finish_chapter_terminal(
                job_id,
                attempt.run_id,
                GenerationJobStatus.FAILED,
                ProviderErrorCode.UNKNOWN_PROVIDER_ERROR.value,
                message,
            )
            yield events.create(
                "job.failed",
                {
                    "status": "failed",
                    "code": ProviderErrorCode.UNKNOWN_PROVIDER_ERROR.value,
                    "message": message,
                    "retryable": True,
                    "partialDiscarded": bool(attempt.partial_text),
                },
            )

    def _load_context(self, job_id: str) -> ChapterExecutionContext:
        with get_connection() as connection:
            job = GenerationRepository(connection).get(job_id)
            if job is None or job.get("taskType") != PROMPT_ID:
                raise ProviderError(ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, "章节生成任务不存在")
            chapter = WritingRepository(connection).get_chapter(str(job.get("chapterId") or ""))
            if chapter is None:
                raise ProviderError(ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, "待生成章节不存在")
            model = ConversationRepository(connection).get_ready_model(str(job["projectId"]))
            if model is None:
                raise ProviderError(ProviderErrorCode.MODEL_NOT_FOUND, "项目默认模型尚未就绪")
            summary = json.loads(str(job.get("inputSummary") or "{}"))
            snapshot = connection.execute(
                "SELECT * FROM context_snapshots WHERE localId = ?", (summary.get("contextSnapshotId"),)
            ).fetchone()
            if snapshot is None:
                raise ProviderError(ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, "章节生成上下文快照不存在")
        skills = summary.get("skills") if isinstance(summary.get("skills"), list) else []
        return ChapterExecutionContext(
            job=job,
            model=dict(model),
            snapshot=dict(snapshot),
            chapter=chapter,
            skills=[item for item in skills if isinstance(item, dict)],
        )

    @staticmethod
    def _build_request(context: ChapterExecutionContext) -> TextGenerationRequest:
        sections = json.loads(str(context.snapshot["compiledSections"] or "[]"))
        prompt = build_chapter_draft_prompt(context.chapter, sections)
        return TextGenerationRequest(
            messages=[{"role": "system", "content": prompt}],
            temperature=float(context.model.get("temperature") or 0.7),
        )

    def _prepare_model(self, context: ChapterExecutionContext):
        run_id = new_local_id()
        now = utc_now()
        with get_connection() as connection:
            GenerationRepository(connection).insert_chapter_run(
                (
                    run_id,
                    now,
                    now,
                    context.job["localId"],
                    context.job["projectId"],
                    context.snapshot["localId"],
                    context.model.get("providerType") or "custom",
                    context.model.get("model") or "",
                    PROMPT_ID,
                    PROMPT_VERSION,
                    now,
                )
            )
            SkillRepository(connection).link_run_snapshots(run_id, context.skills, now)
        return run_id, self._create_provider(context.model)

    def _complete(
        self,
        context: ChapterExecutionContext,
        run_id: str,
        content: str,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> ChapterRevisionRead:
        now, revision_id = utc_now(), new_local_id()
        with get_connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            repository = WritingRepository(connection)
            current = repository.get_revision(str(context.chapter.get("currentRevisionId") or ""))
            repository.insert_revision(
                (
                    revision_id,
                    now,
                    now,
                    context.chapter["localId"],
                    repository.next_revision_number(str(context.chapter["localId"])),
                    content,
                    "",
                    "generated",
                    run_id,
                    current["localId"] if current else None,
                    len(__import__("re").findall(r"[\u4e00-\u9fff]|[A-Za-z0-9]+", content)),
                )
            )
            repository.set_current(str(context.chapter["localId"]), revision_id, "draft", now)
            generations = GenerationRepository(connection)
            generations.finish_run(
                run_id,
                status="completed",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                error_code=None,
                error_summary=None,
                finished_at=now,
            )
            generations.set_status(str(context.job["localId"]), "completed", now)
            row = repository.get_revision(revision_id)
        return ChapterRevisionRead(**row)  # type: ignore[arg-type]

    def _finish_chapter_terminal(
        self, job_id: str, run_id: str | None, status: GenerationJobStatus, code: str, message: str
    ) -> None:
        self._finish_terminal(job_id, run_id, status, None, None, code, message)
        with get_connection() as connection:
            job = GenerationRepository(connection).get(job_id)
            if job and job.get("chapterId"):
                chapter = WritingRepository(connection).get_chapter(str(job["chapterId"]))
                fallback = (
                    "approved"
                    if chapter and chapter.get("approvedRevisionId")
                    else "draft"
                    if chapter and chapter.get("currentRevisionId")
                    else "planned"
                )
                connection.execute(
                    "UPDATE chapters SET status = ?, updatedAt = ? WHERE localId = ?",
                    (fallback, utc_now(), job["chapterId"]),
                )
