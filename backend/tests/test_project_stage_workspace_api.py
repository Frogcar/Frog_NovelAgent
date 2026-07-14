import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.app.core.config import get_settings
from backend.app.main import create_app


class ProjectStageWorkspaceApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_environment = {
            key: os.environ.get(key)
            for key in (
                "NOVEL_AGENT_AUTH_TOKEN",
                "NOVEL_AGENT_INSTANCE_ID",
                "NOVEL_AGENT_DATA_DIR",
                "NOVEL_AGENT_RENDERER_ORIGIN",
            )
        }
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVEL_AGENT_AUTH_TOKEN"] = "workspace-test-token"
        os.environ["NOVEL_AGENT_INSTANCE_ID"] = "workspace-test-instance"
        os.environ["NOVEL_AGENT_DATA_DIR"] = self._temp_dir.name
        os.environ["NOVEL_AGENT_RENDERER_ORIGIN"] = "http://127.0.0.1:5173"
        get_settings.cache_clear()
        self._client_context = TestClient(create_app(get_settings()))
        self.client = self._client_context.__enter__()
        self.headers = {"Authorization": "Bearer workspace-test-token"}

    def tearDown(self) -> None:
        self._client_context.__exit__(None, None, None)
        get_settings.cache_clear()
        for key, value in self._old_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._temp_dir.cleanup()

    def test_project_and_stage_workspace_endpoints_form_a_complete_review_flow(self) -> None:
        model = self._post(
            "/api/v1/model-configs",
            {
                "name": "Workspace mock",
                "providerType": "mock",
                "baseUrl": "mock://local",
                "model": "mock-model",
            },
            201,
        )
        tested = self._post(f"/api/v1/model-configs/{model['localId']}/test", {}, 200)
        self.assertTrue(tested["success"])
        project = self._post(
            "/api/v1/projects",
            {"title": "Workspace project", "defaultModelConfigId": model["localId"]},
            201,
        )
        project_id = project["localId"]

        skill = self._post(
            "/api/v1/skills/import",
            {"fileName": "workspace.md", "content": "# Style\nKeep clues consistent."},
            201,
        )
        selected = self.client.put(
            f"/api/v1/projects/{project_id}/skills",
            headers=self.headers,
            json={"skillIds": [skill["localId"]]},
        )
        self.assertEqual(selected.status_code, 200, selected.text)
        self.assertEqual([item["localId"] for item in selected.json()], [skill["localId"]])
        listed_skills = self.client.get(f"/api/v1/projects/{project_id}/skills", headers=self.headers)
        self.assertEqual([item["localId"] for item in listed_skills.json()], [skill["localId"]])

        project_conversation = self._post(
            f"/api/v1/projects/{project_id}/conversations",
            {"title": "Whole book", "category": "brainstorm"},
            201,
        )
        self._reply(project_conversation["localId"], "Define the premise and broad stages.")
        workspace_candidates = self._post(
            f"/api/v1/projects/{project_id}/extractions",
            {
                "conversationIds": [project_conversation["localId"]],
                "extractionType": "project_workspace",
            },
            201,
        )
        self.assertEqual(
            {item["targetType"] for item in workspace_candidates},
            {"project_plan", "story_thread", "character", "background_item", "stage"},
        )
        accepted_workspace = self._post(
            f"/api/v1/projects/{project_id}/extracted-items/accept",
            {"extractedItemIds": [item["localId"] for item in workspace_candidates]},
            200,
        )
        self.assertTrue(all(item["status"] == "accepted" for item in accepted_workspace))
        stages = self.client.get(f"/api/v1/projects/{project_id}/stages", headers=self.headers).json()
        self.assertEqual(len(stages), 1)
        stage_id = stages[0]["localId"]
        self.assertEqual(
            len(self.client.get(f"/api/v1/projects/{project_id}/characters", headers=self.headers).json()), 1
        )
        self.assertEqual(
            len(self.client.get(f"/api/v1/projects/{project_id}/story-threads", headers=self.headers).json()), 1
        )
        self.assertIsNotNone(self.client.get(f"/api/v1/projects/{project_id}/planning", headers=self.headers).json())

        stage_conversation = self._post(
            f"/api/v1/stages/{stage_id}/conversations",
            {"title": "Stage discussion", "category": "brainstorm"},
            201,
        )
        self.assertEqual(stage_conversation["stageId"], stage_id)
        listed_conversations = self.client.get(f"/api/v1/stages/{stage_id}/conversations", headers=self.headers).json()
        self.assertEqual([item["localId"] for item in listed_conversations], [stage_conversation["localId"]])
        self._reply(stage_conversation["localId"], "Confirm the rules for this stage.")
        stage_candidates = self._post(
            f"/api/v1/stages/{stage_id}/extractions",
            {
                "conversationIds": [stage_conversation["localId"]],
                "extractionType": "stage_background",
            },
            201,
        )
        self.assertEqual(len(stage_candidates), 1)
        self.assertEqual(stage_candidates[0]["stageId"], stage_id)
        accepted_background = self._post(
            f"/api/v1/stages/{stage_id}/extracted-items/accept",
            {"extractedItemIds": [stage_candidates[0]["localId"]]},
            200,
        )
        self.assertEqual(accepted_background[0]["status"], "accepted")
        backgrounds = self.client.get(f"/api/v1/stages/{stage_id}/background-items", headers=self.headers).json()
        self.assertEqual(len(backgrounds), 1)
        self.assertEqual(backgrounds[0]["stageId"], stage_id)
        manual_background = self._post(
            f"/api/v1/stages/{stage_id}/background-items",
            {"name": "Stage tone", "category": "style", "status": "draft"},
            201,
        )
        updated_background = self.client.put(
            f"/api/v1/stage-background-items/{manual_background['localId']}",
            headers=self.headers,
            json={"name": "Stage tone", "category": "style", "status": "approved"},
        )
        self.assertEqual(updated_background.status_code, 200, updated_background.text)
        archived_background = self.client.delete(
            f"/api/v1/stage-background-items/{manual_background['localId']}", headers=self.headers
        )
        self.assertEqual(archived_background.status_code, 204, archived_background.text)

        saved_plan = self.client.put(
            f"/api/v1/stages/{stage_id}/planning",
            headers=self.headers,
            json={"stageGoal": "Establish the rules", "chapterCount": 6},
        )
        self.assertEqual(saved_plan.status_code, 200, saved_plan.text)
        self.assertEqual(saved_plan.json()["stageId"], stage_id)
        loaded_plan = self.client.get(f"/api/v1/stages/{stage_id}/planning", headers=self.headers)
        self.assertEqual(loaded_plan.status_code, 200, loaded_plan.text)
        self.assertEqual(loaded_plan.json()["stageGoal"], "Establish the rules")

        stage_detail = self.client.get(f"/api/v1/stages/{stage_id}", headers=self.headers).json()
        self.assertEqual(stage_detail["conversationCount"], 1)
        self.assertEqual(stage_detail["backgroundCount"], 1)
        self.assertTrue(stage_detail["planningReady"])
        updated_stage = self.client.patch(
            f"/api/v1/stages/{stage_id}",
            headers=self.headers,
            json={"name": "Updated stage", "status": "completed"},
        )
        self.assertEqual(updated_stage.status_code, 200, updated_stage.text)
        self.assertEqual(updated_stage.json()["name"], "Updated stage")
        archived_stage = self.client.delete(f"/api/v1/stages/{stage_id}", headers=self.headers)
        self.assertEqual(archived_stage.status_code, 204, archived_stage.text)
        self.assertEqual(self.client.get(f"/api/v1/projects/{project_id}/stages", headers=self.headers).json(), [])

    def test_stage_planning_generation_uses_the_ready_project_model(self) -> None:
        model = self._post(
            "/api/v1/model-configs",
            {
                "name": "Planning mock",
                "providerType": "mock",
                "baseUrl": "mock://local",
                "model": "mock-model",
            },
            201,
        )
        self._post(f"/api/v1/model-configs/{model['localId']}/test", {}, 200)
        project = self._post(
            "/api/v1/projects",
            {"title": "Planning project", "defaultModelConfigId": model["localId"]},
            201,
        )
        stage = self._post(
            f"/api/v1/projects/{project['localId']}/stages",
            {"name": "Act one", "expectedChapterCount": 8},
            201,
        )

        generated_plan = self._post(
            f"/api/v1/stages/{stage['localId']}/planning/generate",
            {"instruction": "Strengthen the ending hook."},
            200,
        )

        self.assertEqual(generated_plan["stageId"], stage["localId"])
        self.assertEqual(generated_plan["sourceType"], "generation_run")
        self.assertGreater(generated_plan["chapterCount"], 0)

    def _post(self, path: str, payload: dict[str, object], status: int) -> object:
        response = self.client.post(path, headers=self.headers, json=payload)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def _reply(self, conversation_id: str, content: str) -> None:
        with self.client.stream(
            "POST",
            f"/api/v1/conversations/{conversation_id}/reply",
            headers=self.headers,
            json={"content": content},
        ) as response:
            _ = list(response.iter_lines())
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
