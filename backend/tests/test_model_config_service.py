import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

from backend.app.core.config import get_settings
from backend.app.db.connection import get_database_path
from backend.app.db.schema import initialize_database
from backend.app.schemas.model_config import ModelConfigCreate, ModelConfigUpdate
from backend.app.security.secrets import InMemorySecretStore
from backend.app.services import model_config_service


class ModelConfigServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVEL_AGENT_DATA_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVEL_AGENT_DATA_DIR"] = self._temp_dir.name
        get_settings.cache_clear()
        initialize_database(InMemorySecretStore())
        self.secret_store = InMemorySecretStore()

    def tearDown(self) -> None:
        get_settings.cache_clear()
        if self._old_data_dir is None:
            os.environ.pop("NOVEL_AGENT_DATA_DIR", None)
        else:
            os.environ["NOVEL_AGENT_DATA_DIR"] = self._old_data_dir
        self._temp_dir.cleanup()

    def test_new_and_updated_keys_only_exist_in_secret_store(self) -> None:
        created = model_config_service.create_model_config(
            ModelConfigCreate(
                name="安全模型",
                baseUrl="https://example.invalid/v1",
                apiKey="first-secret-value",
                model="mock-model",
                isDefault=True,
            ),
            self.secret_store,
        )

        self.assertNotEqual(created.apiKeyMasked, "first-secret-value")
        updated = model_config_service.update_model_config(
            created.localId,
            ModelConfigUpdate(apiKey="second-secret-value"),
            self.secret_store,
        )
        self.assertNotEqual(updated.apiKeyMasked, "second-secret-value")

        with closing(sqlite3.connect(get_database_path())) as connection:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(model_configs)")}
            row = connection.execute(
                "SELECT secretRef FROM model_configs WHERE localId = ?",
                (created.localId,),
            ).fetchone()

        self.assertNotIn("apiKey", columns)
        self.assertIsNotNone(row[0])
        self.assertEqual(self.secret_store.get(row[0]), "second-secret-value")

    async def test_mock_connection_updates_status_and_capabilities(self) -> None:
        created = model_config_service.create_model_config(
            ModelConfigCreate(
                name="离线验收模型",
                providerType="mock",
                baseUrl="mock://local",
                model="mock-model",
            ),
            self.secret_store,
        )

        result = await model_config_service.test_model_config(created.localId, self.secret_store)
        refreshed = model_config_service.get_model_config(created.localId, self.secret_store)

        self.assertTrue(result.success)
        self.assertEqual(result.modelInfo.modelId if result.modelInfo else None, "mock-model")
        self.assertEqual(refreshed.lastTestStatus, "success")
        self.assertIsNotNone(refreshed.lastTestedAt)
        self.assertTrue(refreshed.capabilities.structuredOutput)
        self.assertFalse(refreshed.apiKeyConfigured)

    async def test_mock_connection_failure_persists_standard_error(self) -> None:
        created = model_config_service.create_model_config(
            ModelConfigCreate(
                name="限流模型",
                providerType="mock",
                baseUrl="mock://local",
                model="mock-rate-limited",
            ),
            self.secret_store,
        )

        result = await model_config_service.test_model_config(created.localId, self.secret_store)
        refreshed = model_config_service.get_model_config(created.localId, self.secret_store)

        self.assertFalse(result.success)
        self.assertEqual(result.errorCode, "rate_limited")
        self.assertTrue(result.retryable)
        self.assertEqual(refreshed.lastTestStatus, "failed")
        self.assertEqual(refreshed.lastTestErrorCode, "rate_limited")


if __name__ == "__main__":
    unittest.main()
