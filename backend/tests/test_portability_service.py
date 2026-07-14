import io
import json
import os
import tempfile
import unittest
import zipfile

from fastapi import HTTPException

from backend.app.core.config import get_settings
from backend.app.db.connection import get_database_path
from backend.app.db.schema import initialize_database
from backend.app.schemas.conversation import ConversationCreate
from backend.app.schemas.memory import CanonEntryInput, CharacterInput, ProjectPlanningUpdate
from backend.app.schemas.model_config import ModelConfigCreate
from backend.app.schemas.planning import StageWorkspacePlanInput
from backend.app.schemas.project import ProjectCreate
from backend.app.schemas.skill import ProjectSkillSelection, SkillImportRequest
from backend.app.schemas.stage import StageCreate
from backend.app.security.secrets import InMemorySecretStore
from backend.app.services import (
    conversation_service,
    memory_service,
    model_config_service,
    portability_service,
    project_service,
    project_skill_service,
    skill_service,
    stage_planning_service,
    stage_service,
)

SECRET = "portable-secret-must-not-be-exported"


class PortabilityServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVEL_AGENT_DATA_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVEL_AGENT_DATA_DIR"] = self._temp_dir.name
        get_settings.cache_clear()
        self.secrets = InMemorySecretStore()
        initialize_database(self.secrets)
        model = model_config_service.create_model_config(
            ModelConfigCreate(
                name="Portable mock",
                providerType="mock",
                baseUrl="mock://local",
                apiKey=SECRET,
                model="mock-model",
                isDefault=True,
            ),
            self.secrets,
        )
        self.project = project_service.create_project(
            ProjectCreate(title="雨夜：邮路/测试", defaultModelConfigId=model.localId)
        )
        memory_service.update_project_plan(
            self.project.localId,
            ProjectPlanningUpdate(oneSentenceSummary="A courier crosses dream and reality."),
        )
        memory_service.create_character(
            self.project.localId,
            CharacterInput(name="Courier", summary="Carries objects into dreams."),
        )
        memory_service.create_canon(
            self.project.localId,
            CanonEntryInput(name="Dream rule", category="worldview", content="Every crossing has a cost."),
        )
        self.stage = stage_service.create_stage(
            self.project.localId,
            StageCreate(name="Act one"),
        )
        stage_planning_service.save_planning(
            self.stage.localId,
            StageWorkspacePlanInput(stageGoal="Establish the dream rules", chapterCount=8),
        )
        self.conversation = conversation_service.create_conversation(
            self.project.localId,
            ConversationCreate(title="Whole-book direction", category="brainstorm"),
        )
        skill = skill_service.import_skill(
            SkillImportRequest(fileName="style.md", content="# Style\nKeep the suspense restrained.")
        )
        project_skill_service.replace_project_skills(
            self.project.localId,
            ProjectSkillSelection(skillIds=[skill.localId]),
        )

    def tearDown(self) -> None:
        get_settings.cache_clear()
        if self._old_data_dir is None:
            os.environ.pop("NOVEL_AGENT_DATA_DIR", None)
        else:
            os.environ["NOVEL_AGENT_DATA_DIR"] = self._old_data_dir
        self._temp_dir.cleanup()

    def test_consistent_backup_restores_core_data_and_excludes_credentials(self) -> None:
        file_name, backup = portability_service.create_backup()
        self.assertTrue(file_name.endswith(".novelbackup"))
        self.assertNotIn(SECRET.encode(), backup)
        with zipfile.ZipFile(io.BytesIO(backup)) as archive:
            self.assertEqual(set(archive.namelist()), {"manifest.json", "database.sqlite3"})
            manifest = json.loads(archive.read("manifest.json"))
            self.assertFalse(manifest["containsCredentials"])
            self.assertEqual(manifest["projectCount"], 1)
            self.assertEqual(manifest["skillCount"], 1)

        project_service.create_project(ProjectCreate(title="恢复时应消失的项目"))
        self.assertEqual(len(project_service.list_projects()), 2)
        result = portability_service.restore_backup(backup)
        self.assertEqual(result.project_count, 1)
        self.assertEqual(result.chapter_count, 0)
        self.assertEqual(result.skill_count, 1)
        self.assertEqual(len(project_service.list_projects()), 1)
        restored_project = project_service.list_projects()[0]
        restored_stages = stage_service.list_stages(restored_project.localId)
        self.assertEqual([stage.name for stage in restored_stages], ["Act one"])
        self.assertEqual(
            stage_planning_service.get_planning(restored_stages[0].localId).stageGoal,
            "Establish the dream rules",
        )
        self.assertEqual(len(memory_service.list_characters(restored_project.localId, None, None)), 1)
        self.assertEqual(len(memory_service.list_canon(restored_project.localId, None, None)), 1)
        self.assertEqual(len(conversation_service.list_conversations(restored_project.localId)), 1)
        self.assertEqual(len(project_skill_service.list_project_skills(restored_project.localId)), 1)
        self.assertTrue((get_settings().data_dir / "backups" / result.safety_backup_name).exists())
        self.assertNotIn(SECRET.encode(), get_database_path().read_bytes())

    def test_tampered_backup_is_rejected_without_changing_current_database(self) -> None:
        _, backup = portability_service.create_backup()
        buffer = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(backup)) as source, zipfile.ZipFile(buffer, "w") as target:
            target.writestr("manifest.json", source.read("manifest.json"))
            target.writestr("database.sqlite3", source.read("database.sqlite3") + b"tampered")
        with self.assertRaises(HTTPException):
            portability_service.restore_backup(buffer.getvalue())
        self.assertEqual(len(project_service.list_projects()), 1)


if __name__ == "__main__":
    unittest.main()
