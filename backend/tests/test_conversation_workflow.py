import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

from backend.app.core.config import get_settings
from backend.app.db.connection import get_database_path
from backend.app.db.schema import initialize_database
from backend.app.schemas.conversation import ConversationCreate, ConversationUpdate, MessageUpdate, SendMessageRequest
from backend.app.schemas.extraction import AcceptExtractedItems, ExtractionCreate, ExtractionType
from backend.app.schemas.model_config import ModelConfigCreate, ModelConfigUpdate
from backend.app.schemas.project import ProjectCreate
from backend.app.security.secrets import InMemorySecretStore
from backend.app.services import (
    conversation_service,
    extraction_service,
    generation_service,
    model_config_service,
    project_service,
)
from backend.app.workflows.conversation_reply import ConversationReplyWorkflow


class ConversationWorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVEL_AGENT_DATA_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVEL_AGENT_DATA_DIR"] = self._temp_dir.name
        get_settings.cache_clear()
        self.secret_store = InMemorySecretStore()
        initialize_database(self.secret_store)

    def tearDown(self) -> None:
        get_settings.cache_clear()
        if self._old_data_dir is None:
            os.environ.pop("NOVEL_AGENT_DATA_DIR", None)
        else:
            os.environ["NOVEL_AGENT_DATA_DIR"] = self._old_data_dir
        self._temp_dir.cleanup()

    async def test_conversations_are_project_isolated_and_support_crud(self) -> None:
        first_project, _ = await self._create_ready_project("第一个项目")
        second_project, _ = await self._create_ready_project("第二个项目")
        first = conversation_service.create_conversation(
            first_project.localId,
            ConversationCreate(title="主线讨论", category="plot"),
        )
        second = conversation_service.create_conversation(
            second_project.localId,
            ConversationCreate(title="人物讨论", category="character"),
        )

        self.assertEqual(
            [item.localId for item in conversation_service.list_conversations(first_project.localId)], [first.localId]
        )
        self.assertEqual(
            [item.localId for item in conversation_service.list_conversations(second_project.localId)], [second.localId]
        )

        updated = conversation_service.update_conversation(
            first.localId,
            ConversationUpdate(title="第一卷主线", category="brainstorm"),
        )
        self.assertEqual(updated.title, "第一卷主线")
        self.assertEqual(updated.category, "brainstorm")

        started = generation_service.start_conversation_reply(
            first.localId,
            SendMessageRequest(content="原始作者消息"),
        )
        edited_message = conversation_service.update_message(
            first.localId,
            started.source_message.localId,
            MessageUpdate(content="修改后的作者消息"),
        )
        self.assertEqual(edited_message.content, "修改后的作者消息")
        self.assertEqual(conversation_service.list_messages(second.localId), [])
        conversation_service.archive_message(first.localId, edited_message.localId)
        self.assertEqual(conversation_service.list_messages(first.localId), [])

        conversation_service.archive_conversation(first.localId)
        self.assertEqual(conversation_service.list_conversations(first_project.localId), [])

    async def test_successful_stream_persists_only_complete_messages_and_run(self) -> None:
        project, _ = await self._create_ready_project("成功流")
        conversation = conversation_service.create_conversation(
            project.localId,
            ConversationCreate(title="开篇讨论"),
        )
        started = generation_service.start_conversation_reply(
            conversation.localId,
            SendMessageRequest(content="主角为什么要走进旧邮局？"),
        )

        events = [
            event
            async for event in ConversationReplyWorkflow(self.secret_store).stream(
                started.job_id,
                source_message=started.source_message,
            )
        ]
        messages = conversation_service.list_messages(conversation.localId)
        job = generation_service.get_generation_job(started.job_id)

        self.assertEqual(events[0].type, "job.created")
        self.assertEqual(events[-1].type, "job.completed")
        self.assertIn("generation.delta", [event.type for event in events])
        self.assertEqual([message.role for message in messages], ["user", "assistant"])
        self.assertIn("Mock", messages[-1].content)
        self.assertIsNotNone(messages[-1].generationRunId)
        self.assertEqual(job.status, "completed")
        self.assertGreater(job.inputTokens or 0, len("主角为什么要走进旧邮局？"))

    async def test_extraction_requires_review_and_acceptance_is_idempotent(self) -> None:
        project, _ = await self._create_ready_project("提炼确认")
        conversation = conversation_service.create_conversation(project.localId, ConversationCreate(title="梦境讨论"))
        started = generation_service.start_conversation_reply(
            conversation.localId,
            SendMessageRequest(content="主角能把物品带进梦境，并持续遭到追兵追赶。"),
        )
        _ = [event async for event in ConversationReplyWorkflow(self.secret_store).stream(started.job_id)]

        candidates = await extraction_service.create_extraction(
            project.localId,
            ExtractionCreate(conversationIds=[conversation.localId], extractionType=ExtractionType.SETTINGS),
        )
        self.assertEqual(len(candidates), 2)
        self.assertTrue(all(candidate.status == "pending" for candidate in candidates))
        self.assertEqual(conversation_service.list_messages(conversation.localId)[-1].role, "assistant")

        accepted = extraction_service.accept_extracted_items(
            project.localId,
            AcceptExtractedItems(extractedItemIds=[candidates[0].localId]),
        )
        accepted_again = extraction_service.accept_extracted_items(
            project.localId,
            AcceptExtractedItems(extractedItemIds=[candidates[0].localId]),
        )
        remaining = extraction_service.list_extracted_items(project.localId)

        self.assertEqual(accepted[0].status, "accepted")
        self.assertEqual(accepted[0].acceptedTargetId, accepted_again[0].acceptedTargetId)
        self.assertEqual(len(accepted[0].sourceMessageIds), 2)
        self.assertEqual([item.status for item in remaining].count("accepted"), 1)

    async def test_interrupted_stream_discards_partial_reply_and_retry_creates_new_run(self) -> None:
        project, config = await self._create_ready_project("断流重试", model="mock-interrupted")
        conversation = conversation_service.create_conversation(project.localId, ConversationCreate(title="断流测试"))
        started = generation_service.start_conversation_reply(
            conversation.localId,
            SendMessageRequest(content="测试断流后重试"),
        )

        failed_events = [event async for event in ConversationReplyWorkflow(self.secret_store).stream(started.job_id)]
        self.assertEqual(failed_events[-1].type, "job.failed")
        self.assertTrue(failed_events[-1].payload["partialDiscarded"])
        self.assertEqual(len(conversation_service.list_messages(conversation.localId)), 1)

        model_config_service.update_model_config(
            config.localId,
            ModelConfigUpdate(model="mock-model"),
            self.secret_store,
        )
        self.assertEqual(
            model_config_service.get_model_config(config.localId, self.secret_store).lastTestStatus,
            "untested",
        )
        await model_config_service.test_model_config(config.localId, self.secret_store)
        generation_service.prepare_retry(started.job_id)
        retried_events = [
            event async for event in ConversationReplyWorkflow(self.secret_store).stream(started.job_id, is_retry=True)
        ]

        self.assertEqual(retried_events[-1].type, "job.completed")
        self.assertEqual(len(conversation_service.list_messages(conversation.localId)), 2)
        with closing(sqlite3.connect(get_database_path())) as connection:
            runs = connection.execute(
                "SELECT status FROM generation_runs WHERE jobId = ? ORDER BY createdAt",
                (started.job_id,),
            ).fetchall()
        self.assertEqual([row[0] for row in runs], ["failed", "completed"])

    async def test_cancel_stops_upstream_and_does_not_persist_partial_assistant(self) -> None:
        project, _ = await self._create_ready_project("取消测试", model="mock-slow")
        conversation = conversation_service.create_conversation(project.localId, ConversationCreate(title="慢流"))
        started = generation_service.start_conversation_reply(
            conversation.localId,
            SendMessageRequest(content="请慢慢回复"),
        )
        events = []

        async for event in ConversationReplyWorkflow(self.secret_store).stream(started.job_id):
            events.append(event)
            if event.type == "generation.delta":
                generation_service.request_cancel(started.job_id)

        self.assertEqual(events[-1].type, "job.cancelled")
        self.assertEqual(generation_service.get_generation_job(started.job_id).status, "cancelled")
        self.assertEqual(
            [message.role for message in conversation_service.list_messages(conversation.localId)], ["user"]
        )

    async def test_disconnected_and_restarted_jobs_are_visible_as_interrupted(self) -> None:
        project, _ = await self._create_ready_project("恢复测试", model="mock-slow")
        conversation = conversation_service.create_conversation(project.localId, ConversationCreate(title="恢复"))
        started = generation_service.start_conversation_reply(
            conversation.localId,
            SendMessageRequest(content="连接即将中断"),
        )
        stream = ConversationReplyWorkflow(self.secret_store).stream(started.job_id)
        async for event in stream:
            if event.type == "generation.delta":
                await stream.aclose()
                break

        self.assertEqual(generation_service.get_generation_job(started.job_id).status, "interrupted")
        self.assertEqual(len(conversation_service.list_messages(conversation.localId)), 1)

        queued = generation_service.start_conversation_reply(
            conversation.localId,
            SendMessageRequest(content="模拟应用退出前排队"),
        )
        jobs, _ = generation_service.recover_interrupted_jobs()
        self.assertGreaterEqual(jobs, 1)
        self.assertEqual(generation_service.get_generation_job(queued.job_id).status, "interrupted")
        visible = generation_service.list_generation_jobs(conversation.localId)
        self.assertIn("interrupted", [job.status for job in visible])

    async def _create_ready_project(self, title: str, model: str = "mock-model"):
        config = model_config_service.create_model_config(
            ModelConfigCreate(
                name=f"{title}模型",
                providerType="mock",
                baseUrl="mock://local",
                model=model,
                isDefault=True,
            ),
            self.secret_store,
        )
        tested = await model_config_service.test_model_config(config.localId, self.secret_store)
        self.assertTrue(tested.success)
        project = project_service.create_project(ProjectCreate(title=title, defaultModelConfigId=config.localId))
        return project, config


if __name__ == "__main__":
    unittest.main()
