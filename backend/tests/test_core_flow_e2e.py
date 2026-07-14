import json
import os
import tempfile
import unittest
from time import perf_counter

from backend.app.core.config import get_settings
from backend.app.db.connection import fetch_one, get_database_path
from backend.app.db.schema import initialize_database
from backend.app.schemas.conversation import ConversationCreate, SendMessageRequest
from backend.app.schemas.extraction import AcceptExtractedItems, ExtractionCreate, ExtractionType
from backend.app.schemas.model_config import ModelConfigCreate, ModelConfigUpdate
from backend.app.schemas.planning import StageWorkspacePlanGenerationRequest
from backend.app.schemas.project import ProjectCreate
from backend.app.schemas.skill import ProjectSkillSelection, SkillImportRequest
from backend.app.security.secrets import InMemorySecretStore
from backend.app.services import (
    conversation_service,
    extraction_service,
    generation_service,
    model_config_service,
    project_service,
    project_skill_service,
    skill_service,
    stage_planning_service,
    stage_service,
)
from backend.app.workflows.conversation_reply import ConversationReplyWorkflow

FIXED_SECRET = "stage-workspace-plaintext-secret-must-not-enter-sqlite"


class CoreFlowEndToEndTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVAL_AGENT_DATA_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVAL_AGENT_DATA_DIR"] = self._temp_dir.name
        get_settings.cache_clear()
        self.secrets = InMemorySecretStore()
        initialize_database(self.secrets)

    def tearDown(self) -> None:
        get_settings.cache_clear()
        if self._old_data_dir is None:
            os.environ.pop("NOVAL_AGENT_DATA_DIR", None)
        else:
            os.environ["NOVAL_AGENT_DATA_DIR"] = self._old_data_dir
        self._temp_dir.cleanup()

    async def test_empty_workspace_to_generated_stage_plan_with_failure_and_retry(self) -> None:
        started_at = perf_counter()
        model = model_config_service.create_model_config(
            ModelConfigCreate(
                name="Workspace model",
                providerType="mock",
                baseUrl="mock://offline",
                apiKey=FIXED_SECRET,
                model="mock-interrupted",
                isDefault=True,
            ),
            self.secrets,
        )
        self.assertTrue((await model_config_service.test_model_config(model.localId, self.secrets)).success)
        project = project_service.create_project(
            ProjectCreate(title="Dream courier", defaultModelConfigId=model.localId)
        )
        project_conversation = conversation_service.create_conversation(
            project.localId,
            ConversationCreate(title="Whole-book direction", category="brainstorm"),
        )

        failed = generation_service.start_conversation_reply(
            project_conversation.localId,
            SendMessageRequest(content="Define the premise and broad stages."),
        )
        failed_events = [event async for event in ConversationReplyWorkflow().stream(failed.job_id)]
        self.assertEqual(failed_events[-1].type, "job.failed")
        model_config_service.update_model_config(
            model.localId,
            ModelConfigUpdate(model="mock-model"),
            self.secrets,
        )
        await model_config_service.test_model_config(model.localId, self.secrets)
        generation_service.prepare_retry(failed.job_id)
        retried = [event async for event in ConversationReplyWorkflow().stream(failed.job_id, is_retry=True)]
        self.assertEqual(retried[-1].type, "job.completed")

        candidates = await extraction_service.create_extraction(
            project.localId,
            ExtractionCreate(
                conversationIds=[project_conversation.localId],
                extractionType=ExtractionType.PROJECT_WORKSPACE,
            ),
        )
        extraction_service.accept_extracted_items(
            project.localId,
            AcceptExtractedItems(extractedItemIds=[item.localId for item in candidates]),
        )
        stage = stage_service.list_stages(project.localId)[0]

        skill = skill_service.import_skill(
            SkillImportRequest(fileName="style.md", content="# Style\nKeep the suspense restrained.")
        )
        project_skill_service.replace_project_skills(
            project.localId,
            ProjectSkillSelection(skillIds=[skill.localId]),
        )
        stage_conversation = conversation_service.create_stage_conversation(
            stage.localId,
            ConversationCreate(title="Current stage", category="brainstorm"),
        )
        stage_reply = generation_service.start_conversation_reply(
            stage_conversation.localId,
            SendMessageRequest(content="Confirm the rules for this stage."),
        )
        stage_events = [event async for event in ConversationReplyWorkflow().stream(stage_reply.job_id)]
        self.assertEqual(stage_events[-1].type, "job.completed")
        background_candidates = await extraction_service.create_stage_extraction(
            stage.localId,
            ExtractionCreate(
                conversationIds=[stage_conversation.localId],
                extractionType=ExtractionType.STAGE_BACKGROUND,
            ),
        )
        extraction_service.accept_stage_extracted_items(
            stage.localId,
            AcceptExtractedItems(extractedItemIds=[item.localId for item in background_candidates]),
        )
        plan = await stage_planning_service.generate_planning(
            stage.localId,
            StageWorkspacePlanGenerationRequest(instruction="Strengthen the ending hook."),
        )

        progress = project_service.get_project(project.localId).progress
        self.assertTrue(progress.modelReady)
        self.assertTrue(progress.conversationStarted)
        self.assertTrue(progress.projectPlanEstablished)
        self.assertTrue(progress.stageCreated)
        self.assertTrue(progress.stagePlanningReady)
        self.assertEqual(plan.stageId, stage.localId)
        snapshot = fetch_one(
            "SELECT compiledSections, compilerVersion FROM context_snapshots WHERE localId = ?",
            (plan.contextSnapshotId,),
        )
        compiled = json.loads(str(snapshot["compiledSections"]))
        self.assertEqual(snapshot["compilerVersion"], "stage-v2")
        self.assertTrue(compiled["projectWorldview"])
        self.assertTrue(compiled["projectCharacters"])
        self.assertTrue(compiled["projectStoryThreads"])
        self.assertEqual(compiled["projectStoryThreads"][0]["status"], "planned")
        self.assertNotIn(FIXED_SECRET.encode(), get_database_path().read_bytes())
        print(f"STAGE_WORKSPACE_METRICS total_seconds={perf_counter() - started_at:.3f}")


if __name__ == "__main__":
    unittest.main()
