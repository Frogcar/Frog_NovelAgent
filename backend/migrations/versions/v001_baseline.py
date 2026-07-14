import sqlite3

VERSION = 1
NAME = "legacy_schema_baseline"

SYNC_COLUMNS = """
  localId TEXT PRIMARY KEY,
  cloudId TEXT,
  userId TEXT,
  syncStatus TEXT NOT NULL DEFAULT 'local_only',
  version INTEGER NOT NULL DEFAULT 1,
  createdAt TEXT NOT NULL,
  updatedAt TEXT NOT NULL,
  deletedAt TEXT
"""

BASELINE_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS projects (
  {SYNC_COLUMNS},
  title TEXT NOT NULL,
  genre TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '[]',
  narrativePerspective TEXT NOT NULL DEFAULT '',
  pace TEXT NOT NULL DEFAULT '',
  targetLength TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  defaultModelConfigId TEXT,
  currentStage TEXT NOT NULL DEFAULT 'project_created'
);
CREATE TABLE IF NOT EXISTS model_configs (
  {SYNC_COLUMNS},
  name TEXT NOT NULL,
  providerType TEXT NOT NULL DEFAULT 'custom',
  baseUrl TEXT NOT NULL,
  apiKey TEXT NOT NULL,
  model TEXT NOT NULL,
  temperature REAL NOT NULL DEFAULT 0.7,
  maxTokens INTEGER NOT NULL DEFAULT 4000,
  isOfficial INTEGER NOT NULL DEFAULT 0,
  isDefault INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS conversations (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  category TEXT NOT NULL,
  title TEXT NOT NULL,
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS messages (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  conversationId TEXT NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  tokenUsage TEXT,
  modelConfigId TEXT,
  FOREIGN KEY(projectId) REFERENCES projects(localId),
  FOREIGN KEY(conversationId) REFERENCES conversations(localId)
);
CREATE TABLE IF NOT EXISTS extracted_items (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  sourceType TEXT NOT NULL,
  sourceId TEXT,
  targetType TEXT NOT NULL,
  title TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL DEFAULT '',
  structuredPayload TEXT NOT NULL DEFAULT '{{}}',
  status TEXT NOT NULL DEFAULT 'pending',
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS project_plans (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL UNIQUE,
  oneSentenceSummary TEXT NOT NULL DEFAULT '',
  sellingPoints TEXT NOT NULL DEFAULT '',
  mainConflict TEXT NOT NULL DEFAULT '',
  protagonistGoal TEXT NOT NULL DEFAULT '',
  antagonistOrObstacle TEXT NOT NULL DEFAULT '',
  tone TEXT NOT NULL DEFAULT '',
  targetReaders TEXT NOT NULL DEFAULT '',
  narrativePerspective TEXT NOT NULL DEFAULT '',
  paceNotes TEXT NOT NULL DEFAULT '',
  endingDirection TEXT NOT NULL DEFAULT '',
  extraNotes TEXT NOT NULL DEFAULT '',
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS background_items (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  name TEXT NOT NULL,
  category TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL DEFAULT '',
  relatedCharacterIds TEXT NOT NULL DEFAULT '[]',
  relatedChapterIds TEXT NOT NULL DEFAULT '[]',
  sourceType TEXT NOT NULL DEFAULT 'manual',
  sourceId TEXT,
  confirmed INTEGER NOT NULL DEFAULT 1,
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS characters (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  name TEXT NOT NULL,
  roleType TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  coreGoal TEXT NOT NULL DEFAULT '',
  conflict TEXT NOT NULL DEFAULT '',
  relationships TEXT NOT NULL DEFAULT '',
  growthArc TEXT NOT NULL DEFAULT '',
  secretOrTwist TEXT NOT NULL DEFAULT '',
  extraNotes TEXT NOT NULL DEFAULT '',
  sourceType TEXT NOT NULL DEFAULT 'manual',
  sourceId TEXT,
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS skills (
  {SYNC_COLUMNS},
  name TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  fileName TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS stage_plans (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  name TEXT NOT NULL,
  chapterCount INTEGER NOT NULL DEFAULT 0,
  mainLine TEXT NOT NULL DEFAULT '',
  stageGoal TEXT NOT NULL DEFAULT '',
  mainCharacters TEXT NOT NULL DEFAULT '',
  keyEvents TEXT NOT NULL DEFAULT '',
  worldProgression TEXT NOT NULL DEFAULT '',
  emotionCurve TEXT NOT NULL DEFAULT '',
  endingHook TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  FOREIGN KEY(projectId) REFERENCES projects(localId)
);
CREATE TABLE IF NOT EXISTS chapter_plans (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  stagePlanId TEXT,
  chapterNumber INTEGER NOT NULL,
  title TEXT NOT NULL,
  chapterGoal TEXT NOT NULL DEFAULT '',
  conflict TEXT NOT NULL DEFAULT '',
  characters TEXT NOT NULL DEFAULT '',
  keyEvents TEXT NOT NULL DEFAULT '',
  revealedInfo TEXT NOT NULL DEFAULT '',
  foreshadowing TEXT NOT NULL DEFAULT '',
  endingHook TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  FOREIGN KEY(projectId) REFERENCES projects(localId),
  FOREIGN KEY(stagePlanId) REFERENCES stage_plans(localId)
);
CREATE TABLE IF NOT EXISTS chapter_drafts (
  {SYNC_COLUMNS},
  projectId TEXT NOT NULL,
  chapterPlanId TEXT,
  chapterNumber INTEGER NOT NULL,
  title TEXT NOT NULL,
  content TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft',
  modelConfigId TEXT,
  selectedSkillIds TEXT NOT NULL DEFAULT '[]',
  FOREIGN KEY(projectId) REFERENCES projects(localId),
  FOREIGN KEY(chapterPlanId) REFERENCES chapter_plans(localId)
);
CREATE TABLE IF NOT EXISTS schema_migrations (
  version INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  appliedAt TEXT NOT NULL
);
"""


def apply(connection: sqlite3.Connection) -> None:
    for statement in BASELINE_SCHEMA.split(";"):
        if statement.strip():
            connection.execute(statement)

    required_tables = {"projects", "model_configs", "conversations", "messages"}
    actual_tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'",
        )
    }
    missing = required_tables - actual_tables
    if missing:
        raise RuntimeError(f"Legacy database is missing required tables: {sorted(missing)}")
