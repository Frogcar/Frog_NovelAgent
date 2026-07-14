import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

from backend.app.core.config import get_settings
from backend.app.db.connection import get_database_path
from backend.app.db.migrations import LATEST_SCHEMA_VERSION
from backend.app.db.schema import initialize_database

EXPECTED_BASELINE_TABLES = {
    "background_items",
    "chapter_drafts",
    "chapter_plans",
    "chapter_revisions",
    "chapters",
    "characters",
    "conversations",
    "context_snapshots",
    "extracted_items",
    "extracted_item_sources",
    "generation_jobs",
    "generation_runs",
    "messages",
    "model_configs",
    "project_plans",
    "projects",
    "schema_migrations",
    "skills",
    "stage_plans",
    "background_item_character_links",
    "background_item_chapter_links",
    "character_relationships",
    "character_states",
    "story_threads",
    "timeline_events",
    "chapter_memory_candidates",
    "generation_run_skill_links",
    "chapter_batch_jobs",
    "chapter_batch_items",
    "stages",
    "project_skill_links",
}


class DatabaseStartupTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_data_dir = os.environ.get("NOVAL_AGENT_DATA_DIR")
        self._temp_dir = tempfile.TemporaryDirectory()
        os.environ["NOVAL_AGENT_DATA_DIR"] = self._temp_dir.name
        get_settings.cache_clear()

    def tearDown(self) -> None:
        get_settings.cache_clear()
        if self._old_data_dir is None:
            os.environ.pop("NOVAL_AGENT_DATA_DIR", None)
        else:
            os.environ["NOVAL_AGENT_DATA_DIR"] = self._old_data_dir
        self._temp_dir.cleanup()

    def test_empty_database_initializes_with_expected_tables(self) -> None:
        initialize_database()

        with closing(sqlite3.connect(get_database_path())) as connection:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'",
                )
            }
            schema_version = connection.execute("PRAGMA user_version").fetchone()[0]

        self.assertEqual(tables, EXPECTED_BASELINE_TABLES)
        self.assertEqual(schema_version, LATEST_SCHEMA_VERSION)

    def test_database_initialization_is_repeatable(self) -> None:
        initialize_database()
        initialize_database()

        with closing(sqlite3.connect(get_database_path())) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
