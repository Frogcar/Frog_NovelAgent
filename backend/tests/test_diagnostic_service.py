import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from backend.app.core.config import get_settings
from backend.app.db.schema import initialize_database
from backend.app.schemas.project import ProjectCreate
from backend.app.services import diagnostic_service, project_service


class DiagnosticServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVEL_AGENT_DATA_DIR")
        self._old_log_dir = os.environ.get("NOVEL_AGENT_LOG_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        root = Path(self._temp_dir.name)
        os.environ["NOVEL_AGENT_DATA_DIR"] = str(root / "data")
        os.environ["NOVEL_AGENT_LOG_DIR"] = str(root / "logs")
        get_settings.cache_clear()
        initialize_database()

    def tearDown(self) -> None:
        self._restore_environment("NOVEL_AGENT_DATA_DIR", self._old_data_dir)
        self._restore_environment("NOVEL_AGENT_LOG_DIR", self._old_log_dir)
        get_settings.cache_clear()
        self._temp_dir.cleanup()

    def test_bundle_contains_health_counts_without_content_or_secrets(self) -> None:
        secret = "sk-diagnostic-secret-must-not-appear"
        title = "不能出现在诊断包中的项目标题"
        project_service.create_project(ProjectCreate(title=title))
        settings = get_settings()
        settings.log_dir.mkdir(parents=True, exist_ok=True)
        (settings.log_dir / "sidecar.log").write_text(
            f"INFO startup\nERROR provider rejected {secret} for {title}\n",
            encoding="utf-8",
        )

        file_name, content = diagnostic_service.create_diagnostic_bundle()

        self.assertTrue(file_name.endswith(".noveldiagnostic"))
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            self.assertEqual(set(archive.namelist()), {"README.txt", "report.json"})
            extracted = b"\n".join(archive.read(name) for name in archive.namelist())
            report = json.loads(archive.read("report.json"))
        self.assertNotIn(secret.encode(), extracted)
        self.assertNotIn(title.encode(), extracted)
        self.assertNotIn(str(settings.data_dir).encode(), extracted)
        self.assertFalse(report["containsCredentials"])
        self.assertFalse(report["containsProjectContent"])
        self.assertEqual(report["database"]["integrity"], "ok")
        self.assertEqual(report["database"]["recordCounts"]["projects"], 1)
        self.assertEqual(report["logSummary"]["levels"], {"info": 1, "error": 1})
        self.assertFalse(report["logSummary"]["rawLogIncluded"])

    @staticmethod
    def _restore_environment(name: str, value: str | None) -> None:
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


if __name__ == "__main__":
    unittest.main()
