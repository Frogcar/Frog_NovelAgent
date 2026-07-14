import os
import tempfile
import unittest

from backend.app.core.config import get_settings
from backend.app.db.connection import get_connection
from backend.app.db.schema import initialize_database
from backend.app.schemas.memory import (
    CanonEntryInput,
    CharacterInput,
    CharacterRelationshipInput,
    ContextPreviewRequest,
    ProjectPlanningUpdate,
    StoryThreadInput,
)
from backend.app.schemas.project import ProjectCreate
from backend.app.services import memory_service, project_service


class MemoryServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVAL_AGENT_DATA_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVAL_AGENT_DATA_DIR"] = self._temp_dir.name
        get_settings.cache_clear()
        initialize_database()
        self.project = project_service.create_project(ProjectCreate(title="Memory project"))

    def tearDown(self) -> None:
        get_settings.cache_clear()
        if self._old_data_dir is None:
            os.environ.pop("NOVAL_AGENT_DATA_DIR", None)
        else:
            os.environ["NOVAL_AGENT_DATA_DIR"] = self._old_data_dir
        self._temp_dir.cleanup()

    def test_compiler_includes_only_approved_content_and_explains_budget_omissions(self) -> None:
        memory_service.update_project_plan(
            self.project.localId,
            ProjectPlanningUpdate(oneSentenceSummary="A precise formal premise"),
        )
        approved = memory_service.create_canon(
            self.project.localId,
            CanonEntryInput(name="Hard rule", category="rule", content="x" * 600, importance=100),
        )
        memory_service.create_canon(
            self.project.localId,
            CanonEntryInput(name="Draft rule", category="rule", content="must not compile", status="draft"),
        )
        memory_service.create_thread(
            self.project.localId,
            StoryThreadInput(type="main", title="Active thread", description="y" * 600, status="active"),
        )

        preview = memory_service.preview_context(
            self.project.localId,
            ContextPreviewRequest(contextWindowTokens=512, reservedOutputTokens=256),
        )

        included = "\n".join(section.content for section in preview.sections)
        omitted = "\n".join(section.title for section in preview.omitted)
        self.assertIn(approved.localId, [ref for section in preview.sections for ref in section.entityRefs])
        self.assertNotIn("must not compile", included)
        self.assertTrue(preview.wasTruncated)
        self.assertTrue(omitted)

    def test_project_content_can_be_edited_and_permanently_deleted(self) -> None:
        canon = memory_service.create_canon(
            self.project.localId,
            CanonEntryInput(name="Old world", category="worldview", summary="before"),
        )
        updated_canon = memory_service.update_canon(
            canon.localId,
            CanonEntryInput(name="New world", category="worldview", summary="after"),
        )
        self.assertEqual(updated_canon.name, "New world")

        first = memory_service.create_character(self.project.localId, CharacterInput(name="A"))
        second = memory_service.create_character(self.project.localId, CharacterInput(name="B"))
        relationship = memory_service.create_relationship(
            self.project.localId,
            CharacterRelationshipInput(
                fromCharacterId=first.localId,
                toCharacterId=second.localId,
                relationshipType="ally",
            ),
        )
        updated_relationship = memory_service.update_relationship(
            relationship.localId,
            CharacterRelationshipInput(
                fromCharacterId=first.localId,
                toCharacterId=second.localId,
                relationshipType="rival",
            ),
        )
        self.assertEqual(updated_relationship.relationshipType, "rival")

        thread = memory_service.create_thread(
            self.project.localId,
            StoryThreadInput(type="main", title="Old thread", status="active"),
        )
        updated_thread = memory_service.update_thread(
            thread.localId,
            StoryThreadInput(type="main", title="New thread", status="resolved"),
        )
        self.assertEqual(updated_thread.title, "New thread")

        memory_service.delete_canon(canon.localId)
        memory_service.delete_thread(thread.localId)
        memory_service.delete_character(first.localId)

        with get_connection() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT localId FROM background_items WHERE localId = ?", (canon.localId,)
                ).fetchone()
            )
            self.assertIsNone(
                connection.execute("SELECT localId FROM story_threads WHERE localId = ?", (thread.localId,)).fetchone()
            )
            self.assertIsNone(
                connection.execute("SELECT localId FROM characters WHERE localId = ?", (first.localId,)).fetchone()
            )
            self.assertIsNone(
                connection.execute(
                    "SELECT localId FROM character_relationships WHERE localId = ?", (relationship.localId,)
                ).fetchone()
            )

    def test_compiler_preserves_full_project_context_and_planned_story_threads(self) -> None:
        memory_service.update_project_plan(
            self.project.localId,
            ProjectPlanningUpdate(
                oneSentenceSummary="一名信使寻找失踪的城市。",
                sellingPoints="双时间线谜题",
                antagonistOrObstacle="会改写记忆的雨",
                narrativePerspective="第三人称限知",
                endingDirection="信使选择保留真实记忆",
            ),
        )
        memory_service.create_canon(
            self.project.localId,
            CanonEntryInput(name="记忆雨", category="worldview", content="雨会覆盖最近一天的记忆。"),
        )
        first = memory_service.create_character(
            self.project.localId,
            CharacterInput(
                name="林舟",
                aliases=["邮差"],
                roleType="主角",
                coreGoal="找回城市",
                secretOrTwist="曾主动删除记忆",
            ),
        )
        second = memory_service.create_character(self.project.localId, CharacterInput(name="许雾"))
        memory_service.create_relationship(
            self.project.localId,
            CharacterRelationshipInput(
                fromCharacterId=first.localId,
                toCharacterId=second.localId,
                relationshipType="互相利用",
                description="两人都隐瞒了雨夜真相。",
            ),
        )
        memory_service.create_thread(
            self.project.localId,
            StoryThreadInput(
                type="main",
                title="寻找失城",
                description="追踪每场记忆雨留下的坐标。",
                status="planned",
            ),
        )

        preview = memory_service.preview_context(
            self.project.localId,
            ContextPreviewRequest(contextWindowTokens=20_000, reservedOutputTokens=2_000),
        )

        compiled = "\n".join(f"{section.title}\n{section.content}" for section in preview.sections)
        kinds = {section.kind for section in preview.sections}
        self.assertIn("sellingPoints: 双时间线谜题", compiled)
        self.assertIn("narrativePerspective: 第三人称限知", compiled)
        self.assertIn("秘密或反转: 曾主动删除记忆", compiled)
        self.assertIn("林舟 对 许雾 的关系：互相利用", compiled)
        self.assertIn("寻找失城", compiled)
        self.assertIn("状态: planned", compiled)
        self.assertIn("character_relationship", kinds)
        self.assertIn("story_thread", kinds)


if __name__ == "__main__":
    unittest.main()
