import json
import os
import tempfile
import unittest

from backend.app.core.config import get_settings
from backend.app.db.connection import fetch_one
from backend.app.db.schema import initialize_database
from backend.app.schemas.memory import StageBackgroundInput
from backend.app.schemas.model_config import ModelConfigCreate
from backend.app.schemas.planning import ChapterPlanGenerationRequest, ChapterPlanInput, StageWorkspacePlanInput
from backend.app.schemas.project import ProjectCreate
from backend.app.schemas.skill import ProjectSkillSelection, SkillImportRequest
from backend.app.schemas.stage import StageCreate
from backend.app.schemas.writing import ChapterGenerationRequest
from backend.app.security.secrets import InMemorySecretStore
from backend.app.services import (
    model_config_service,
    planning_service,
    project_service,
    project_skill_service,
    skill_service,
    stage_background_service,
    stage_planning_service,
    stage_service,
    writing_service,
)
from backend.app.workflows.chapter_draft import ChapterDraftWorkflow


class StageWritingScopeTests(unittest.IsolatedAsyncioTestCase):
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

    async def test_stage_chapters_are_isolated_and_generation_inherits_stage_context_and_project_skill(self) -> None:
        model = model_config_service.create_model_config(
            ModelConfigCreate(
                name="Stage writing mock",
                providerType="mock",
                baseUrl="mock://local",
                model="mock-model",
                isDefault=True,
            ),
            self.secrets,
        )
        await model_config_service.test_model_config(model.localId, self.secrets)
        project = project_service.create_project(
            ProjectCreate(title="Stage writing", defaultModelConfigId=model.localId)
        )
        skill = skill_service.import_skill(
            SkillImportRequest(fileName="pace.md", content="# Pace\nUse short sentences at turning points.")
        )
        project_skill_service.replace_project_skills(
            project.localId,
            ProjectSkillSelection(skillIds=[skill.localId]),
        )

        first_stage = stage_service.create_stage(
            project.localId,
            StageCreate(stageNumber=1, name="Act one"),
        )
        second_stage = stage_service.create_stage(
            project.localId,
            StageCreate(stageNumber=2, name="Act two"),
        )
        first_plan = stage_planning_service.save_planning(
            first_stage.localId,
            StageWorkspacePlanInput(
                stageGoal="Discover the dream rule",
                coreConflict="Escape or investigate",
                startState="The rule is unknown",
                endState="The cost is proven",
                keyEvents="Cross once and bring an object back",
                foreshadowingPlan="Plant the mark left in reality",
                emotionCurve="Curiosity to dread",
                chapterCount=1,
                status="approved",
            ),
        )
        second_plan = stage_planning_service.save_planning(
            second_stage.localId,
            StageWorkspacePlanInput(
                stageGoal="Trace the real-world source",
                chapterCount=1,
                status="approved",
            ),
        )
        first_background = stage_background_service.create_background(
            first_stage.localId,
            StageBackgroundInput(
                name="Crossing cost",
                category="rule",
                content="Every carried object leaves a mark in reality.",
                status="approved",
            ),
        )
        stage_background_service.create_background(
            second_stage.localId,
            StageBackgroundInput(
                name="Later-stage secret",
                category="foreshadowing",
                content="This must not enter act one context.",
                status="approved",
            ),
        )
        stage_background_service.create_background(
            first_stage.localId,
            StageBackgroundInput(
                name="Unconfirmed idea",
                category="note",
                content="Draft-only material must not enter generation context.",
                status="draft",
            ),
        )
        generated_plans = await planning_service.generate_chapters(
            project.localId,
            ChapterPlanGenerationRequest(
                stagePlanId=first_plan.localId,
                chapterCount=1,
                startChapterNumber=1,
                instruction="Prove one rule",
            ),
        )
        first_chapter_plan = generated_plans[0]
        approved_values = first_chapter_plan.model_dump()
        approved_values["status"] = "approved"
        first_chapter_plan = planning_service.update_chapter(
            first_chapter_plan.localId,
            ChapterPlanInput.model_validate(approved_values),
        )
        second_chapter_plan = planning_service.create_chapter(
            project.localId,
            ChapterPlanInput(
                stagePlanId=second_plan.localId,
                chapterNumber=2,
                title="Real-world trace",
                status="approved",
            ),
        )
        plan_snapshot = fetch_one(
            "SELECT compiledSections, compilerVersion FROM context_snapshots WHERE localId = ?",
            (first_chapter_plan.contextSnapshotId,),
        )
        plan_sections = json.loads(str(plan_snapshot["compiledSections"]))
        plan_by_kind = {item["kind"]: item for item in plan_sections}
        self.assertEqual(plan_snapshot["compilerVersion"], "v2")
        self.assertIn("startState: The rule is unknown", plan_by_kind["stage_plan"]["content"])
        self.assertIn("foreshadowingPlan: Plant the mark left in reality", plan_by_kind["stage_plan"]["content"])
        self.assertEqual(plan_by_kind["stage_background"]["entityRefs"], [first_background.localId])
        self.assertNotIn("Later-stage secret", str(plan_sections))

        first_chapters = writing_service.list_chapters(project.localId, first_stage.localId)
        second_chapters = writing_service.list_chapters(project.localId, second_stage.localId)
        all_chapters = writing_service.list_chapters(project.localId)
        self.assertEqual([item.chapterPlanId for item in first_chapters], [first_chapter_plan.localId])
        self.assertEqual([item.chapterPlanId for item in second_chapters], [second_chapter_plan.localId])
        self.assertEqual([item.chapterNumber for item in all_chapters], [1, 2])

        started = writing_service.start_generation(
            first_chapters[0].localId,
            ChapterGenerationRequest(instruction="Keep the discovery tense."),
        )
        job = fetch_one("SELECT inputSummary FROM generation_jobs WHERE localId = ?", (started.job_id,))
        summary = json.loads(str(job["inputSummary"]))
        self.assertEqual([item["localId"] for item in summary["skills"]], [skill.localId])
        snapshot = fetch_one(
            "SELECT compiledSections FROM context_snapshots WHERE localId = ?",
            (summary["contextSnapshotId"],),
        )
        sections = json.loads(str(snapshot["compiledSections"]))
        by_kind = {item["kind"]: item for item in sections}
        self.assertIn("stage_plan", by_kind)
        self.assertIn("stage_background", by_kind)
        self.assertIn("chapter_plan", by_kind)
        self.assertIn("skill", by_kind)
        self.assertEqual(by_kind["stage_plan"]["entityRefs"], [first_plan.localId])
        self.assertEqual(by_kind["stage_background"]["entityRefs"], [first_background.localId])
        self.assertNotIn(second_plan.localId, str(sections))
        self.assertNotIn("Later-stage secret", str(sections))
        self.assertNotIn("Unconfirmed idea", str(sections))

        events = [event async for event in ChapterDraftWorkflow().stream(started.job_id)]
        self.assertEqual(events[-1].type, "job.completed")
        revision = writing_service.list_revisions(first_chapters[0].localId)[0]
        self.assertEqual([item.localId for item in revision.usedSkills], [skill.localId])


if __name__ == "__main__":
    unittest.main()
