import os
import tempfile
import unittest
from uuid import uuid4

from fastapi import HTTPException

from backend.app.core.config import get_settings
from backend.app.db.connection import execute
from backend.app.db.schema import initialize_database
from backend.app.schemas.model_config import ModelConfigCreate
from backend.app.schemas.project import (
    ProjectArchiveFilter,
    ProjectCreate,
    ProjectSortBy,
    SortOrder,
)
from backend.app.security.secrets import InMemorySecretStore
from backend.app.services import model_config_service, project_service
from backend.app.services.common import utc_now


class ProjectServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVAL_AGENT_DATA_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVAL_AGENT_DATA_DIR"] = self._temp_dir.name
        get_settings.cache_clear()
        initialize_database()

    def tearDown(self) -> None:
        get_settings.cache_clear()
        if self._old_data_dir is None:
            os.environ.pop("NOVAL_AGENT_DATA_DIR", None)
        else:
            os.environ["NOVAL_AGENT_DATA_DIR"] = self._old_data_dir
        self._temp_dir.cleanup()

    def test_project_archive_restore_search_and_sort(self) -> None:
        beta = project_service.create_project(ProjectCreate(title="Beta Archive", genre="悬疑"))
        alpha = project_service.create_project(ProjectCreate(title="Alpha Active", summary="成长故事"))

        project_service.archive_project(beta.localId)

        active_projects = project_service.list_projects()
        self.assertEqual([project.localId for project in active_projects], [alpha.localId])

        archived_projects = project_service.list_projects(
            archive_filter=ProjectArchiveFilter.ARCHIVED,
        )
        self.assertEqual([project.localId for project in archived_projects], [beta.localId])
        self.assertIsNotNone(archived_projects[0].deletedAt)

        restored = project_service.restore_project(beta.localId)
        self.assertIsNone(restored.deletedAt)

        search_results = project_service.list_projects(query="Beta")
        self.assertEqual([project.localId for project in search_results], [beta.localId])

        sorted_projects = project_service.list_projects(
            sort_by=ProjectSortBy.TITLE,
            sort_order=SortOrder.ASC,
        )
        self.assertEqual([project.title for project in sorted_projects], ["Alpha Active", "Beta Archive"])

    async def test_default_model_must_reference_an_active_config(self) -> None:
        with self.assertRaises(HTTPException) as context:
            project_service.create_project(
                ProjectCreate(title="Invalid model", defaultModelConfigId="missing-model"),
            )
        self.assertEqual(context.exception.status_code, 422)

        secret_store = InMemorySecretStore()
        model = model_config_service.create_model_config(
            ModelConfigCreate(
                name="测试模型",
                providerType="mock",
                baseUrl="mock://local",
                model="mock-model",
                isDefault=True,
            ),
            secret_store,
        )
        project = project_service.create_project(
            ProjectCreate(title="Configured project", defaultModelConfigId=model.localId),
        )

        self.assertTrue(project.progress.modelConfigured)
        self.assertFalse(project.progress.modelReady)

        await model_config_service.test_model_config(model.localId, secret_store)
        ready_project = project_service.get_project(project.localId)
        self.assertTrue(ready_project.progress.modelReady)

        model_config_service.archive_model_config(model.localId)
        missing_model_project = project_service.get_project(project.localId)
        self.assertFalse(missing_model_project.progress.modelConfigured)
        self.assertFalse(missing_model_project.progress.modelReady)

    def test_progress_is_derived_from_persisted_domain_data(self) -> None:
        project = project_service.create_project(ProjectCreate(title="Progress project"))
        self.assertEqual(project.progress.completedSteps, 1)

        conversation_id = self._insert_row(
            "conversations",
            {"projectId": project.localId, "category": "brainstorm", "title": "开篇讨论"},
        )
        self._insert_row(
            "messages",
            {
                "projectId": project.localId,
                "conversationId": conversation_id,
                "role": "user",
                "content": "主角在雨夜收到一封信。",
            },
        )
        self._insert_row("project_plans", {"projectId": project.localId})
        stage_id = self._insert_row(
            "stages",
            {"projectId": project.localId, "stageNumber": 1, "name": "First stage"},
        )
        self._insert_row(
            "stage_plans",
            {"projectId": project.localId, "stageId": stage_id, "name": "First stage planning"},
        )
        self._insert_row(
            "chapter_plans",
            {"projectId": project.localId, "chapterNumber": 1, "title": "雨夜来信"},
        )
        self._insert_row(
            "chapter_drafts",
            {
                "projectId": project.localId,
                "chapterNumber": 1,
                "title": "雨夜来信",
                "content": "雨落在旧邮局的铁皮屋顶上。",
                "status": "draft",
            },
        )
        self._insert_row(
            "chapters",
            {
                "projectId": project.localId,
                "chapterNumber": 1,
                "title": "雨夜来信",
                "status": "approved",
            },
        )

        refreshed = project_service.get_project(project.localId)
        self.assertTrue(refreshed.progress.conversationStarted)
        self.assertTrue(refreshed.progress.projectPlanEstablished)
        self.assertTrue(refreshed.progress.stageCreated)
        self.assertTrue(refreshed.progress.stagePlanningReady)
        self.assertTrue(refreshed.progress.chapterPlanned)
        self.assertTrue(refreshed.progress.draftGenerated)
        self.assertTrue(refreshed.progress.chapterApproved)
        self.assertEqual(refreshed.progress.completedSteps, 7)

    def _insert_row(self, table: str, values: dict[str, object]) -> str:
        local_id = str(uuid4())
        now = utc_now()
        row = {
            "localId": local_id,
            "cloudId": None,
            "userId": None,
            "syncStatus": "local_only",
            "version": 1,
            "createdAt": now,
            "updatedAt": now,
            "deletedAt": None,
            **values,
        }
        columns = ", ".join(row)
        placeholders = ", ".join("?" for _ in row)
        execute(
            f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
            tuple(row.values()),
        )
        return local_id


if __name__ == "__main__":
    unittest.main()
