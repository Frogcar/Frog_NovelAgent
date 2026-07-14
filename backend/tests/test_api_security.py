import json
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.app.core.config import get_settings
from backend.app.main import create_app


class ApiSecurityTests(unittest.TestCase):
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
        os.environ["NOVEL_AGENT_AUTH_TOKEN"] = "test-startup-token"
        os.environ["NOVEL_AGENT_INSTANCE_ID"] = "test-instance"
        os.environ["NOVEL_AGENT_DATA_DIR"] = self._temp_dir.name
        os.environ["NOVEL_AGENT_RENDERER_ORIGIN"] = "http://127.0.0.1:5173"
        get_settings.cache_clear()
        self._client_context = TestClient(create_app(get_settings()))
        self.client = self._client_context.__enter__()

    def tearDown(self) -> None:
        self._client_context.__exit__(None, None, None)
        get_settings.cache_clear()
        for key, value in self._old_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._temp_dir.cleanup()

    def test_health_exposes_only_runtime_identity(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["service"], "novel-agent-backend")
        self.assertEqual(response.json()["apiVersion"], "v1")
        self.assertEqual(response.json()["instanceId"], "test-instance")
        self.assertNotIn("dataDir", response.json())

    def test_business_api_rejects_missing_or_invalid_token(self) -> None:
        missing = self.client.get("/api/v1/projects")
        invalid = self.client.get(
            "/api/v1/projects",
            headers={"Authorization": "Bearer wrong-token"},
        )

        self.assertEqual(missing.status_code, 401)
        self.assertEqual(missing.json()["code"], "unauthorized")
        self.assertEqual(invalid.status_code, 401)

    def test_business_api_accepts_startup_token(self) -> None:
        response = self.client.get(
            "/api/v1/projects",
            headers={"Authorization": "Bearer test-startup-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
        self.assertIn("X-Request-ID", response.headers)

    def test_mock_model_connection_endpoint_needs_no_real_key(self) -> None:
        headers = {"Authorization": "Bearer test-startup-token"}
        created = self.client.post(
            "/api/v1/model-configs",
            headers=headers,
            json={
                "name": "接口验收 Mock",
                "providerType": "mock",
                "baseUrl": "mock://local",
                "model": "mock-model",
            },
        )
        tested = self.client.post(f"/api/v1/model-configs/{created.json()['localId']}/test", headers=headers)

        self.assertEqual(created.status_code, 201)
        self.assertEqual(tested.status_code, 200)
        self.assertTrue(tested.json()["success"])
        self.assertEqual(tested.json()["modelInfo"]["modelId"], "mock-model")

    def test_conversation_sse_persists_history_and_terminal_job(self) -> None:
        headers = {"Authorization": "Bearer test-startup-token"}
        model = self.client.post(
            "/api/v1/model-configs",
            headers=headers,
            json={
                "name": "对话 Mock",
                "providerType": "mock",
                "baseUrl": "mock://local",
                "model": "mock-model",
            },
        ).json()
        self.client.post(f"/api/v1/model-configs/{model['localId']}/test", headers=headers)
        project = self.client.post(
            "/api/v1/projects",
            headers=headers,
            json={"title": "接口对话项目", "defaultModelConfigId": model["localId"]},
        ).json()
        conversation = self.client.post(
            f"/api/v1/projects/{project['localId']}/conversations",
            headers=headers,
            json={"title": "开篇讨论", "category": "brainstorm"},
        ).json()

        with self.client.stream(
            "POST",
            f"/api/v1/conversations/{conversation['localId']}/reply",
            headers=headers,
            json={"content": "请分析开篇冲突"},
        ) as response:
            events = [json.loads(line[6:]) for line in response.iter_lines() if line.startswith("data: ")]

        messages = self.client.get(
            f"/api/v1/conversations/{conversation['localId']}/messages",
            headers=headers,
        ).json()
        jobs = self.client.get(
            f"/api/v1/conversations/{conversation['localId']}/generation-jobs",
            headers=headers,
        ).json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"].split(";")[0], "text/event-stream")
        self.assertEqual(events[0]["type"], "job.created")
        self.assertEqual(events[-1]["type"], "job.completed")
        self.assertEqual([message["role"] for message in messages], ["user", "assistant"])
        self.assertEqual(jobs[0]["status"], "completed")


if __name__ == "__main__":
    unittest.main()
