import json
import sqlite3

from backend.migrations.versions.v001_baseline import SYNC_COLUMNS

VERSION = 2
NAME = "credentials_and_domain_foundation"

MODEL_CONFIG_SCHEMA = f"""
CREATE TABLE model_configs (
  {SYNC_COLUMNS},
  name TEXT NOT NULL,
  providerType TEXT NOT NULL DEFAULT 'custom',
  baseUrl TEXT NOT NULL,
  secretRef TEXT,
  model TEXT NOT NULL,
  temperature REAL NOT NULL DEFAULT 0.7 CHECK(temperature >= 0 AND temperature <= 2),
  maxTokens INTEGER NOT NULL DEFAULT 4000 CHECK(maxTokens > 0),
  requestTimeoutSeconds INTEGER NOT NULL DEFAULT 60 CHECK(requestTimeoutSeconds > 0),
  capabilities TEXT NOT NULL DEFAULT '{{}}',
  lastTestStatus TEXT NOT NULL DEFAULT 'untested'
    CHECK(lastTestStatus IN ('untested', 'success', 'failed')),
  lastTestedAt TEXT,
  lastTestErrorCode TEXT,
  isOfficial INTEGER NOT NULL DEFAULT 0 CHECK(isOfficial IN (0, 1)),
  isDefault INTEGER NOT NULL DEFAULT 0 CHECK(isDefault IN (0, 1))
)
"""

DOMAIN_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS context_snapshots (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  taskType TEXT NOT NULL,
  entityRefs TEXT NOT NULL DEFAULT '[]',
  compiledSections TEXT NOT NULL DEFAULT '[]',
  estimatedTokens INTEGER NOT NULL DEFAULT 0 CHECK(estimatedTokens >= 0),
  wasTruncated INTEGER NOT NULL DEFAULT 0 CHECK(wasTruncated IN (0, 1)),
  compilerVersion TEXT NOT NULL,
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS generation_jobs (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  chapterId TEXT,
  taskType TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN (
    'queued', 'preparing_context', 'requesting_model', 'streaming',
    'validating', 'saving', 'completed', 'failed', 'cancelled', 'interrupted'
  )),
  inputSummary TEXT NOT NULL DEFAULT '{{}}',
  idempotencyKey TEXT,
  cancelRequested INTEGER NOT NULL DEFAULT 0 CHECK(cancelRequested IN (0, 1)),
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS generation_runs (
  {SYNC_COLUMNS},
  jobId TEXT NOT NULL,
  projectId TEXT NOT NULL,
  contextSnapshotId TEXT,
  providerType TEXT NOT NULL DEFAULT '',
  model TEXT NOT NULL DEFAULT '',
  promptId TEXT NOT NULL DEFAULT '',
  promptVersion TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK(status IN ('running', 'completed', 'failed', 'cancelled', 'interrupted')),
  inputTokens INTEGER,
  outputTokens INTEGER,
  errorCode TEXT,
  errorSummary TEXT,
  startedAt TEXT,
  finishedAt TEXT,
  FOREIGN KEY(jobId) REFERENCES generation_jobs(localId),
  FOREIGN KEY(projectId) REFERENCES projects(localId),
  FOREIGN KEY(contextSnapshotId) REFERENCES context_snapshots(localId)
);
CREATE TABLE IF NOT EXISTS chapters (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  chapterPlanId TEXT,
  chapterNumber INTEGER NOT NULL CHECK(chapterNumber > 0),
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'planned'
    CHECK(status IN ('planned', 'generating', 'draft', 'reviewing', 'approved')),
  currentRevisionId TEXT,
  approvedRevisionId TEXT,
  FOREIGN KEY(projectId) REFERENCES projects(localId),
  FOREIGN KEY(chapterPlanId) REFERENCES chapter_plans(localId)
);
CREATE TABLE IF NOT EXISTS chapter_revisions (
  {SYNC_COLUMNS},
  chapterId TEXT NOT NULL,
  revisionNumber INTEGER NOT NULL CHECK(revisionNumber > 0),
  content TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  origin TEXT NOT NULL CHECK(origin IN ('generated', 'manual', 'restored')),
  generationRunId TEXT,
  parentRevisionId TEXT,
  wordCount INTEGER NOT NULL DEFAULT 0 CHECK(wordCount >= 0),
  FOREIGN KEY(chapterId) REFERENCES chapters(localId),
  FOREIGN KEY(generationRunId) REFERENCES generation_runs(localId),
  FOREIGN KEY(parentRevisionId) REFERENCES chapter_revisions(localId)
);
CREATE TABLE IF NOT EXISTS background_item_character_links (
  backgroundItemId TEXT NOT NULL,
  characterId TEXT NOT NULL,
  createdAt TEXT NOT NULL,
  PRIMARY KEY(backgroundItemId, characterId),
  FOREIGN KEY(backgroundItemId) REFERENCES background_items(localId) ON DELETE CASCADE,
  FOREIGN KEY(characterId) REFERENCES characters(localId) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS background_item_chapter_links (
  backgroundItemId TEXT NOT NULL,
  chapterId TEXT NOT NULL,
  createdAt TEXT NOT NULL,
  PRIMARY KEY(backgroundItemId, chapterId),
  FOREIGN KEY(backgroundItemId) REFERENCES background_items(localId) ON DELETE CASCADE,
  FOREIGN KEY(chapterId) REFERENCES chapters(localId) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_model_configs_default_active
  ON model_configs(isDefault) WHERE isDefault = 1 AND deletedAt IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_chapters_project_number_active
  ON chapters(projectId, chapterNumber) WHERE deletedAt IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_chapter_revisions_number
  ON chapter_revisions(chapterId, revisionNumber);
CREATE UNIQUE INDEX IF NOT EXISTS uq_generation_jobs_idempotency
  ON generation_jobs(projectId, idempotencyKey) WHERE idempotencyKey IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_conversations_project ON conversations(projectId, deletedAt);
CREATE INDEX IF NOT EXISTS idx_messages_project_conversation ON messages(projectId, conversationId, createdAt);
CREATE INDEX IF NOT EXISTS idx_background_items_project ON background_items(projectId, deletedAt);
CREATE INDEX IF NOT EXISTS idx_characters_project ON characters(projectId, deletedAt);
CREATE INDEX IF NOT EXISTS idx_stage_plans_project ON stage_plans(projectId, deletedAt);
CREATE INDEX IF NOT EXISTS idx_chapter_plans_project ON chapter_plans(projectId, chapterNumber, deletedAt);
CREATE INDEX IF NOT EXISTS idx_chapters_project ON chapters(projectId, chapterNumber, deletedAt);
CREATE INDEX IF NOT EXISTS idx_generation_jobs_project_status ON generation_jobs(projectId, status, updatedAt);
"""


def apply(connection: sqlite3.Connection, secret_references: dict[str, str]) -> None:
    legacy_columns = {row[1] for row in connection.execute("PRAGMA table_info(model_configs)")}
    if "apiKey" in legacy_columns:
        _rebuild_model_configs(connection, secret_references)

    _execute_script(connection, DOMAIN_SCHEMA)
    _migrate_legacy_chapter_drafts(connection)
    _migrate_json_links(connection)


def _rebuild_model_configs(connection: sqlite3.Connection, secret_references: dict[str, str]) -> None:
    legacy_rows = connection.execute("SELECT * FROM model_configs").fetchall()
    connection.execute("ALTER TABLE model_configs RENAME TO model_configs_legacy_v1")
    connection.execute(MODEL_CONFIG_SCHEMA)

    for row in legacy_rows:
        connection.execute(
            """
            INSERT INTO model_configs (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              name, providerType, baseUrl, secretRef, model, temperature, maxTokens,
              requestTimeoutSeconds, capabilities, lastTestStatus, lastTestedAt,
              lastTestErrorCode, isOfficial, isDefault
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 60, '{}', 'untested', NULL, NULL, ?, ?)
            """,
            (
                row["localId"],
                row["cloudId"],
                row["userId"],
                row["syncStatus"],
                row["version"],
                row["createdAt"],
                row["updatedAt"],
                row["deletedAt"],
                row["name"],
                row["providerType"],
                row["baseUrl"],
                secret_references.get(row["localId"]),
                row["model"],
                row["temperature"],
                row["maxTokens"],
                row["isOfficial"],
                row["isDefault"],
            ),
        )

    connection.execute("DROP TABLE model_configs_legacy_v1")


def _migrate_json_links(connection: sqlite3.Connection) -> None:
    existing_characters = {row[0] for row in connection.execute("SELECT localId FROM characters")}
    existing_chapters = {row[0] for row in connection.execute("SELECT localId FROM chapters")}

    for row in connection.execute(
        "SELECT localId, relatedCharacterIds, relatedChapterIds, createdAt FROM background_items"
    ):
        for character_id in _parse_id_list(row["relatedCharacterIds"]):
            if character_id in existing_characters:
                connection.execute(
                    "INSERT OR IGNORE INTO background_item_character_links VALUES (?, ?, ?)",
                    (row["localId"], character_id, row["createdAt"]),
                )
        for chapter_id in _parse_id_list(row["relatedChapterIds"]):
            if chapter_id in existing_chapters:
                connection.execute(
                    "INSERT OR IGNORE INTO background_item_chapter_links VALUES (?, ?, ?)",
                    (row["localId"], chapter_id, row["createdAt"]),
                )


def _migrate_legacy_chapter_drafts(connection: sqlite3.Connection) -> None:
    rows = connection.execute("SELECT * FROM chapter_drafts ORDER BY createdAt, localId").fetchall()
    for row in rows:
        chapter_status = "approved" if row["status"] in {"approved", "completed"} else "draft"
        revision_id = f"{row['localId']}:revision:1"
        origin = "generated" if row["modelConfigId"] else "manual"
        word_count = len("".join(str(row["content"] or "").split()))
        connection.execute(
            """
            INSERT OR IGNORE INTO chapters (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, chapterPlanId, chapterNumber, title, status, currentRevisionId, approvedRevisionId
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["localId"],
                row["cloudId"],
                row["userId"],
                row["syncStatus"],
                row["version"],
                row["createdAt"],
                row["updatedAt"],
                row["deletedAt"],
                row["projectId"],
                row["chapterPlanId"],
                row["chapterNumber"],
                row["title"],
                chapter_status,
                revision_id,
                revision_id if chapter_status == "approved" else None,
            ),
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO chapter_revisions (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              chapterId, revisionNumber, content, summary, origin, generationRunId,
              parentRevisionId, wordCount
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, 1, ?, ?, ?, NULL, NULL, ?)
            """,
            (
                revision_id,
                row["createdAt"],
                row["updatedAt"],
                row["localId"],
                row["content"],
                row["summary"],
                origin,
                word_count,
            ),
        )


def _parse_id_list(value: object) -> list[str]:
    try:
        parsed = json.loads(str(value or "[]"))
    except json.JSONDecodeError:
        return []
    return [item for item in parsed if isinstance(item, str)] if isinstance(parsed, list) else []


def _execute_script(connection: sqlite3.Connection, script: str) -> None:
    for statement in script.split(";"):
        if statement.strip():
            connection.execute(statement)
