from collections.abc import AsyncIterator

from backend.app.db.connection import get_connection
from backend.app.repositories.chapter_batch_repository import ChapterBatchRepository
from backend.app.schemas.generation import GenerationEvent
from backend.app.schemas.writing import ChapterGenerationRequest
from backend.app.services import writing_service
from backend.app.services.common import utc_now
from backend.app.workflows.chapter_draft import ChapterDraftWorkflow
from backend.app.workflows.conversation_reply import EventBuilder


class ChapterBatchWorkflow:
    async def stream(self, batch_id: str) -> AsyncIterator[GenerationEvent]:
        events = EventBuilder(batch_id)
        batch = self._load_batch(batch_id)
        if batch["status"] not in {"queued", "paused"}:
            yield events.create("batch.failed", {"message": "连续生成任务当前不可运行"})
            return
        with get_connection() as connection:
            ChapterBatchRepository(connection).set_batch_running(batch_id, utc_now())
        yield events.create("batch.started", {"status": "running"})
        previous_revision_id = self._last_completed_revision(batch_id)

        while True:
            if self._is_cancelled(batch_id):
                self._cancel_remaining(batch_id)
                yield events.create("batch.cancelled", {"status": "cancelled"})
                return
            item = self._next_pending(batch_id)
            if item is None:
                with get_connection() as connection:
                    ChapterBatchRepository(connection).finish_completed(batch_id, utc_now())
                yield events.create("batch.completed", {"status": "completed"})
                return
            with get_connection() as connection:
                ChapterBatchRepository(connection).set_item_running(batch_id, str(item["localId"]), utc_now())
            yield events.create(
                "batch.chapter_started",
                {"itemId": item["localId"], "chapterId": item["chapterId"], "position": item["position"]},
            )
            try:
                batch = self._load_batch(batch_id)
                started = writing_service.start_generation(
                    str(item["chapterId"]),
                    ChapterGenerationRequest(
                        instruction=str(batch.get("instruction") or ""),
                        selectedSkillIds=list(batch.get("selectedSkillIds") or []),
                    ),
                    previous_revision_id=previous_revision_id,
                )
                with get_connection() as connection:
                    ChapterBatchRepository(connection).set_child_job(
                        batch_id, str(item["localId"]), started.job_id, utc_now()
                    )
                terminal = ""
                terminal_payload: dict[str, object] = {}
                async for child_event in ChapterDraftWorkflow().stream(started.job_id):
                    if child_event.type in {"generation.delta", "job.status_changed"}:
                        yield events.create(
                            "batch.child_event",
                            {
                                "chapterId": item["chapterId"],
                                "type": child_event.type,
                                "payload": child_event.payload,
                            },
                        )
                    if child_event.type in {"job.completed", "job.failed", "job.cancelled"}:
                        terminal, terminal_payload = child_event.type, child_event.payload
                if terminal != "job.completed":
                    if self._is_cancelled(batch_id) or terminal == "job.cancelled":
                        self._cancel_remaining(batch_id)
                        yield events.create("batch.cancelled", {"status": "cancelled"})
                        return
                    message = str(terminal_payload.get("message") or "本章生成失败")
                    self._pause(batch_id, str(item["localId"]), message)
                    yield events.create(
                        "batch.paused",
                        {"status": "paused", "chapterId": item["chapterId"], "message": message},
                    )
                    return
                revision_data = terminal_payload.get("message")
                revision_id = str(revision_data.get("localId") if isinstance(revision_data, dict) else "")
                if not revision_id:
                    raise RuntimeError("连续生成子任务未返回已保存版本")
                revision = writing_service.ensure_revision_summary(revision_id)
                with get_connection() as connection:
                    ChapterBatchRepository(connection).complete_item(
                        batch_id, str(item["localId"]), revision.localId, utc_now()
                    )
                previous_revision_id = revision.localId
                yield events.create(
                    "batch.chapter_completed",
                    {
                        "itemId": item["localId"],
                        "chapterId": item["chapterId"],
                        "revisionId": revision.localId,
                        "summary": revision.summary,
                    },
                )
            except Exception as error:
                message = str(error) or "连续生成章节失败"
                self._pause(batch_id, str(item["localId"]), message)
                yield events.create(
                    "batch.paused",
                    {"status": "paused", "chapterId": item["chapterId"], "message": message},
                )
                return

    @staticmethod
    def _load_batch(batch_id: str) -> dict[str, object]:
        with get_connection() as connection:
            row = ChapterBatchRepository(connection).get(batch_id)
        if row is None:
            raise ValueError("连续生成任务不存在")
        return row

    @staticmethod
    def _next_pending(batch_id: str) -> dict[str, object] | None:
        with get_connection() as connection:
            return ChapterBatchRepository(connection).next_pending(batch_id)

    @staticmethod
    def _is_cancelled(batch_id: str) -> bool:
        with get_connection() as connection:
            return ChapterBatchRepository(connection).is_cancel_requested(batch_id)

    @staticmethod
    def _cancel_remaining(batch_id: str) -> None:
        with get_connection() as connection:
            ChapterBatchRepository(connection).cancel_remaining(batch_id, utc_now())

    @staticmethod
    def _pause(batch_id: str, item_id: str, message: str) -> None:
        with get_connection() as connection:
            ChapterBatchRepository(connection).pause_failed(batch_id, item_id, message[:1_000], utc_now())

    @staticmethod
    def _last_completed_revision(batch_id: str) -> str | None:
        with get_connection() as connection:
            row = connection.execute(
                "SELECT revisionId FROM chapter_batch_items WHERE batchId = ? AND status = 'completed' "
                "ORDER BY position DESC LIMIT 1",
                (batch_id,),
            ).fetchone()
        return str(row[0]) if row and row[0] else None
