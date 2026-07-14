import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from backend.app.db import migrations as migration_module
from backend.app.db.migrations import LATEST_SCHEMA_VERSION, MigrationError, migrate_database
from backend.app.security.secrets import InMemorySecretStore, model_config_secret_ref
from backend.migrations.versions import v001_baseline


class MigrationTests(unittest.TestCase):
    def test_legacy_database_is_backed_up_and_upgraded_without_data_loss(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "noval_agent.sqlite3"
            self._create_legacy_database(database_path)
            secret_store = InMemorySecretStore()

            result = migrate_database(database_path, secret_store)

            self.assertEqual(result.previous_version, 0)
            self.assertEqual(result.current_version, LATEST_SCHEMA_VERSION)
            self.assertIsNotNone(result.backup_path)
            self.assertTrue(result.backup_path.is_file())
            with closing(sqlite3.connect(result.backup_path)) as backup_connection:
                self.assertEqual(
                    backup_connection.execute("SELECT COUNT(*) FROM model_configs WHERE apiKey <> ''").fetchone()[0],
                    0,
                )
            self.assertNotIn(b"legacy-test-key", result.backup_path.read_bytes())
            self.assertEqual(secret_store.get(model_config_secret_ref("model-1")), "legacy-test-key")

            with closing(sqlite3.connect(database_path)) as connection:
                columns = {row[1] for row in connection.execute("PRAGMA table_info(model_configs)")}
                self.assertNotIn("apiKey", columns)
                self.assertIn("secretRef", columns)
                self.assertIn("maxTokens", columns)
                self.assertIn("requestTimeoutSeconds", columns)
                legacy_model_limits = connection.execute(
                    "SELECT maxTokens, requestTimeoutSeconds FROM model_configs WHERE localId = 'model-1'"
                ).fetchone()
                self.assertEqual(legacy_model_limits, (4000, 60))
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM chapters").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM chapter_drafts").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM chapter_revisions").fetchone()[0], 0)
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM background_item_character_links").fetchone()[0], 1
                )
                self.assertEqual(
                    connection.execute(
                        "SELECT relatedCharacterIds FROM background_items WHERE localId = 'background-1'"
                    ).fetchone()[0],
                    '["character-1"]',
                )
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], LATEST_SCHEMA_VERSION)
                self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")
                message_columns = {row[1] for row in connection.execute("PRAGMA table_info(messages)")}
                job_columns = {row[1] for row in connection.execute("PRAGMA table_info(generation_jobs)")}
                self.assertIn("status", message_columns)
                self.assertIn("generationRunId", message_columns)
                self.assertIn("conversationId", job_columns)
                self.assertIn("sourceMessageId", job_columns)
                migrated_message = connection.execute(
                    "SELECT content, status, generationRunId FROM messages WHERE localId = 'message-1'"
                ).fetchone()
                self.assertEqual(migrated_message, ("Legacy message", "completed", None))

    def test_v9_upgrade_removes_writing_workspace_and_preserves_project_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "noval_agent.sqlite3"
            self._create_v9_database(database_path)

            result = migrate_database(database_path, InMemorySecretStore())

            self.assertEqual(result.previous_version, 9)
            self.assertEqual(result.current_version, LATEST_SCHEMA_VERSION)
            self.assertIsNotNone(result.backup_path)
            with closing(sqlite3.connect(database_path)) as connection:
                for table in (
                    "stage_plans",
                    "chapter_plans",
                    "chapter_drafts",
                    "chapters",
                    "chapter_revisions",
                    "background_item_chapter_links",
                    "chapter_batch_jobs",
                    "chapter_batch_items",
                    "chapter_memory_candidates",
                    "timeline_events",
                    "character_states",
                    "generation_jobs",
                    "generation_runs",
                    "generation_run_skill_links",
                    "context_snapshots",
                ):
                    self.assertEqual(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0, table)

                for table in (
                    "model_configs",
                    "projects",
                    "project_plans",
                    "characters",
                    "background_items",
                    "conversations",
                    "messages",
                    "skills",
                ):
                    self.assertEqual(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 1, table)

                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], LATEST_SCHEMA_VERSION)
                tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                self.assertIn("stages", tables)
                self.assertIn("project_skill_links", tables)
                self.assertIn("stageId", {row[1] for row in connection.execute("PRAGMA table_info(conversations)")})
                self.assertIn("stageId", {row[1] for row in connection.execute("PRAGMA table_info(background_items)")})

    def test_v9_upgrade_repairs_missing_long_term_memory_tables(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "noval_agent.sqlite3"
            self._create_v9_database(database_path)
            with closing(sqlite3.connect(database_path)) as connection:
                connection.execute("DROP TABLE timeline_events")
                connection.execute("DROP TABLE character_states")
                connection.commit()

            result = migrate_database(database_path, InMemorySecretStore())

            self.assertEqual(result.previous_version, 9)
            self.assertEqual(result.current_version, LATEST_SCHEMA_VERSION)
            with closing(sqlite3.connect(database_path)) as connection:
                tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                self.assertIn("timeline_events", tables)
                self.assertIn("character_states", tables)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM timeline_events").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM character_states").fetchone()[0], 0)

    def test_empty_database_initializes_directly_at_latest_schema(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "noval_agent.sqlite3"

            result = migrate_database(database_path, InMemorySecretStore())

            self.assertEqual(result.previous_version, 0)
            self.assertEqual(result.current_version, LATEST_SCHEMA_VERSION)
            with closing(sqlite3.connect(database_path)) as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], LATEST_SCHEMA_VERSION)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM stages").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM project_skill_links").fetchone()[0], 0)

    def test_v10_upgrade_repairs_legacy_story_thread_sync_columns(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "noval_agent.sqlite3"
            with closing(sqlite3.connect(database_path)) as connection:
                connection.executescript(
                    """
                    CREATE TABLE schema_migrations (
                      version INTEGER PRIMARY KEY,
                      name TEXT NOT NULL,
                      appliedAt TEXT NOT NULL
                    );
                    CREATE TABLE story_threads (
                      localId TEXT PRIMARY KEY,
                      projectId TEXT NOT NULL,
                      title TEXT NOT NULL,
                      summary TEXT NOT NULL DEFAULT '',
                      status TEXT NOT NULL DEFAULT 'planned',
                      createdAt TEXT NOT NULL,
                      updatedAt TEXT NOT NULL,
                      deletedAt TEXT,
                      type TEXT NOT NULL DEFAULT 'main',
                      description TEXT NOT NULL DEFAULT '',
                      introducedChapterId TEXT,
                      resolvedChapterId TEXT,
                      importance INTEGER NOT NULL DEFAULT 50
                    );
                    INSERT INTO story_threads(
                      localId, projectId, title, summary, status, createdAt, updatedAt
                    ) VALUES ('thread-1', 'project-1', '主线', '旧数据', 'planned', 'now', 'now');
                    PRAGMA user_version = 10;
                    """
                )

            result = migrate_database(database_path, InMemorySecretStore())

            self.assertEqual(result.previous_version, 10)
            self.assertEqual(result.current_version, LATEST_SCHEMA_VERSION)
            with closing(sqlite3.connect(database_path)) as connection:
                columns = {row[1] for row in connection.execute("PRAGMA table_info(story_threads)")}
                self.assertTrue({"cloudId", "userId", "syncStatus", "version"}.issubset(columns))
                self.assertEqual(
                    connection.execute(
                        "SELECT title, summary, syncStatus, version FROM story_threads WHERE localId = 'thread-1'"
                    ).fetchone(),
                    ("主线", "旧数据", "local_only", 1),
                )

    def test_secret_store_failure_preserves_legacy_database_and_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "noval_agent.sqlite3"
            self._create_legacy_database(database_path)

            with self.assertRaises(MigrationError) as context:
                migrate_database(database_path, InMemorySecretStore(fail_on_set=True))

            self.assertIsNotNone(context.exception.backup_path)
            self.assertTrue(context.exception.backup_path.is_file())
            with closing(sqlite3.connect(database_path)) as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)
                self.assertEqual(
                    connection.execute("SELECT apiKey FROM model_configs WHERE localId = 'model-1'").fetchone()[0],
                    "legacy-test-key",
                )

    def test_domain_constraints_reject_duplicate_active_chapter_numbers(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "noval_agent.sqlite3"
            migrate_database(database_path, InMemorySecretStore())
            with closing(sqlite3.connect(database_path)) as connection:
                connection.execute("PRAGMA foreign_keys = ON")
                self._insert_project(connection)
                self._insert_chapter(connection, "chapter-1")
                with self.assertRaises(sqlite3.IntegrityError):
                    self._insert_chapter(connection, "chapter-2")

    def _create_legacy_database(self, database_path: Path) -> None:
        with closing(sqlite3.connect(database_path)) as connection:
            connection.row_factory = sqlite3.Row
            v001_baseline.apply(connection)
            self._insert_project(connection)
            connection.execute(
                """
                INSERT INTO model_configs (
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
                  name, providerType, baseUrl, apiKey, model, temperature, maxTokens, isOfficial, isDefault
                ) VALUES ('model-1', NULL, NULL, 'local_only', 1, '2026-07-10T00:00:00+00:00',
                  '2026-07-10T00:00:00+00:00', NULL, 'Legacy', 'custom', 'https://example.invalid/v1',
                  'legacy-test-key', 'mock-model', 0.7, 4000, 0, 1)
                """
            )
            connection.execute(
                """
                INSERT INTO conversations (
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
                  deletedAt, projectId, category, title
                ) VALUES ('conversation-1', NULL, NULL, 'local_only', 1,
                  '2026-07-10T00:00:00+00:00', '2026-07-10T00:00:00+00:00', NULL,
                  'project-1', 'brainstorm', 'Legacy conversation')
                """
            )
            connection.execute(
                """
                INSERT INTO messages (
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
                  deletedAt, projectId, conversationId, role, content, tokenUsage, modelConfigId
                ) VALUES ('message-1', NULL, NULL, 'local_only', 1,
                  '2026-07-10T00:00:00+00:00', '2026-07-10T00:00:00+00:00', NULL,
                  'project-1', 'conversation-1', 'user', 'Legacy message', NULL, NULL)
                """
            )
            connection.execute(
                """
                INSERT INTO characters (
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
                  projectId, name, roleType, summary, coreGoal, conflict, relationships,
                  growthArc, secretOrTwist, extraNotes, sourceType, sourceId
                ) VALUES ('character-1', NULL, NULL, 'local_only', 1, '2026-07-10T00:00:00+00:00',
                  '2026-07-10T00:00:00+00:00', NULL, 'project-1', 'Character', '', '', '', '', '', '',
                  '', '', 'manual', NULL)
                """
            )
            connection.execute(
                """
                INSERT INTO chapter_drafts (
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
                  projectId, chapterPlanId, chapterNumber, title, content, summary, status,
                  modelConfigId, selectedSkillIds
                ) VALUES ('draft-1', NULL, NULL, 'local_only', 1, '2026-07-10T00:00:00+00:00',
                  '2026-07-10T00:00:00+00:00', NULL, 'project-1', NULL, 1, 'Legacy chapter',
                  'Legacy content', 'Legacy summary', 'completed', NULL, '[]')
                """
            )
            connection.execute(
                """
                INSERT INTO background_items (
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
                  projectId, name, category, summary, content, relatedCharacterIds, relatedChapterIds,
                  sourceType, sourceId, confirmed
                ) VALUES ('background-1', NULL, NULL, 'local_only', 1, '2026-07-10T00:00:00+00:00',
                  '2026-07-10T00:00:00+00:00', NULL, 'project-1', 'Legacy setting', 'worldview', '', '',
                  '["character-1"]', '["draft-1"]', 'manual', NULL, 1)
                """
            )
            connection.commit()

    def _create_v9_database(self, database_path: Path) -> None:
        with (
            patch.object(migration_module, "LATEST_SCHEMA_VERSION", 9),
            patch.object(migration_module, "MIGRATIONS", migration_module.MIGRATIONS[:-2]),
        ):
            migrate_database(database_path, InMemorySecretStore())

        with closing(sqlite3.connect(database_path)) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            self._insert_sync(
                connection,
                "model_configs",
                "model-v9",
                {"name": "Model", "baseUrl": "mock://local", "model": "mock-model"},
            )
            self._insert_sync(
                connection,
                "projects",
                "project-v9",
                {"title": "Project", "defaultModelConfigId": "model-v9"},
            )
            self._insert_sync(connection, "project_plans", "plan-v9", {"projectId": "project-v9"})
            self._insert_sync(
                connection,
                "characters",
                "character-v9",
                {"projectId": "project-v9", "name": "Character"},
            )
            self._insert_sync(
                connection,
                "background_items",
                "background-v9",
                {
                    "projectId": "project-v9",
                    "name": "World",
                    "category": "worldview",
                    "relatedChapterIds": '["chapter-v9"]',
                },
            )
            self._insert_sync(
                connection,
                "conversations",
                "conversation-v9",
                {"projectId": "project-v9", "category": "brainstorm", "title": "Project conversation"},
            )
            self._insert_sync(
                connection,
                "messages",
                "message-v9",
                {
                    "projectId": "project-v9",
                    "conversationId": "conversation-v9",
                    "role": "user",
                    "content": "Preserve me",
                },
            )
            self._insert_sync(
                connection,
                "skills",
                "skill-v9",
                {"name": "Skill", "content": "Keep continuity", "contentHash": "hash"},
            )
            self._insert_sync(
                connection,
                "context_snapshots",
                "context-v9",
                {
                    "projectId": "project-v9",
                    "taskType": "stage_plan_generation",
                    "entityRefs": "[]",
                    "compiledSections": "[]",
                    "compilerVersion": "v9",
                },
            )
            self._insert_sync(
                connection,
                "generation_jobs",
                "job-v9",
                {
                    "projectId": "project-v9",
                    "taskType": "chapter_draft",
                    "status": "completed",
                    "inputSummary": "{}",
                },
            )
            self._insert_sync(
                connection,
                "generation_runs",
                "run-v9",
                {"jobId": "job-v9", "projectId": "project-v9", "status": "completed"},
            )
            connection.execute(
                "INSERT INTO generation_run_skill_links VALUES (?, ?, ?, ?, ?)",
                ("run-v9", "skill-v9", "hash", 4, "2026-07-13T00:00:00+00:00"),
            )
            self._insert_sync(
                connection,
                "stage_plans",
                "stage-plan-v9",
                {"projectId": "project-v9", "name": "Legacy stage", "stageNumber": 1},
            )
            self._insert_sync(
                connection,
                "chapter_plans",
                "chapter-plan-v9",
                {
                    "projectId": "project-v9",
                    "stagePlanId": "stage-plan-v9",
                    "chapterNumber": 1,
                    "title": "Legacy plan",
                },
            )
            self._insert_sync(
                connection,
                "chapter_drafts",
                "draft-v9",
                {"projectId": "project-v9", "chapterPlanId": "chapter-plan-v9", "chapterNumber": 1, "title": "Draft"},
            )
            self._insert_sync(
                connection,
                "chapters",
                "chapter-v9",
                {"projectId": "project-v9", "chapterPlanId": "chapter-plan-v9", "chapterNumber": 1, "title": "Chapter"},
            )
            self._insert_sync(
                connection,
                "chapter_revisions",
                "revision-v9",
                {"chapterId": "chapter-v9", "revisionNumber": 1, "origin": "generated", "generationRunId": "run-v9"},
            )
            connection.execute(
                "UPDATE chapters SET currentRevisionId = 'revision-v9', "
                "approvedRevisionId = 'revision-v9' WHERE localId = 'chapter-v9'"
            )
            connection.execute(
                "INSERT INTO background_item_chapter_links VALUES (?, ?, ?)",
                ("background-v9", "chapter-v9", "2026-07-13T00:00:00+00:00"),
            )
            self._insert_sync(
                connection,
                "chapter_memory_candidates",
                "memory-v9",
                {
                    "projectId": "project-v9",
                    "chapterId": "chapter-v9",
                    "sourceRevisionId": "revision-v9",
                    "kind": "chapter_summary",
                    "title": "Summary",
                },
            )
            self._insert_sync(
                connection,
                "timeline_events",
                "timeline-v9",
                {
                    "projectId": "project-v9",
                    "chapterId": "chapter-v9",
                    "title": "Event",
                    "sourceRevisionId": "revision-v9",
                },
            )
            self._insert_sync(
                connection,
                "character_states",
                "state-v9",
                {
                    "projectId": "project-v9",
                    "characterId": "character-v9",
                    "chapterId": "chapter-v9",
                    "sourceRevisionId": "revision-v9",
                },
            )
            self._insert_sync(
                connection,
                "chapter_batch_jobs",
                "batch-v9",
                {"projectId": "project-v9", "totalCount": 1},
            )
            self._insert_sync(
                connection,
                "chapter_batch_items",
                "batch-item-v9",
                {"batchId": "batch-v9", "chapterId": "chapter-v9", "position": 0},
            )
            connection.commit()

    @staticmethod
    def _insert_sync(
        connection: sqlite3.Connection,
        table: str,
        local_id: str,
        values: dict[str, object],
    ) -> None:
        columns = [
            "localId",
            "cloudId",
            "userId",
            "syncStatus",
            "version",
            "createdAt",
            "updatedAt",
            "deletedAt",
            *values,
        ]
        parameters = [
            local_id,
            None,
            None,
            "local_only",
            1,
            "2026-07-13T00:00:00+00:00",
            "2026-07-13T00:00:00+00:00",
            None,
            *values.values(),
        ]
        placeholders = ", ".join("?" for _ in columns)
        connection.execute(
            f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
            parameters,
        )

    def _insert_project(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            INSERT INTO projects (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              title, genre, tags, narrativePerspective, pace, targetLength, summary,
              defaultModelConfigId, currentStage
            ) VALUES ('project-1', NULL, NULL, 'local_only', 1, '2026-07-10T00:00:00+00:00',
              '2026-07-10T00:00:00+00:00', NULL, 'Legacy project', '', '[]', '', '', '', '', NULL,
              'project_created')
            """
        )

    def _insert_chapter(self, connection: sqlite3.Connection, local_id: str) -> None:
        connection.execute(
            """
            INSERT INTO chapters (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, chapterPlanId, chapterNumber, title, status, currentRevisionId, approvedRevisionId
            ) VALUES (?, NULL, NULL, 'local_only', 1, '2026-07-10T00:00:00+00:00',
              '2026-07-10T00:00:00+00:00', NULL, 'project-1', NULL, 1, 'Chapter', 'planned', NULL, NULL)
            """,
            (local_id,),
        )
