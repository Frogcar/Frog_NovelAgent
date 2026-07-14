import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from backend.app.security.secrets import SecretStore, get_secret_store, model_config_secret_ref
from backend.migrations.versions import (
    v001_baseline,
    v002_domain_foundation,
    v003_conversation_tasks,
    v004_extraction_review,
    v005_long_term_memory,
    v006_story_thread_compatibility,
    v007_planning_workflow,
    v008_chapter_writing,
    v009_skills_and_chapter_batches,
    v010_project_stage_workspaces,
    v011_story_thread_sync_columns,
)

LATEST_SCHEMA_VERSION = 11
MIGRATIONS = (
    v001_baseline,
    v002_domain_foundation,
    v003_conversation_tasks,
    v004_extraction_review,
    v005_long_term_memory,
    v006_story_thread_compatibility,
    v007_planning_workflow,
    v008_chapter_writing,
    v009_skills_and_chapter_batches,
    v010_project_stage_workspaces,
    v011_story_thread_sync_columns,
)


class MigrationError(RuntimeError):
    def __init__(self, message: str, backup_path: Path | None = None) -> None:
        super().__init__(message)
        self.backup_path = backup_path


@dataclass(frozen=True)
class MigrationResult:
    previous_version: int
    current_version: int
    backup_path: Path | None


def migrate_database(database_path: Path, secret_store: SecretStore | None = None) -> MigrationResult:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    existed_before = database_path.exists() and database_path.stat().st_size > 0
    store = secret_store or get_secret_store()
    connection = sqlite3.connect(database_path, timeout=5)
    connection.row_factory = sqlite3.Row
    _configure_connection(connection)

    backup_path: Path | None = None
    staged_secret_refs: list[str] = []
    migration_committed = False
    try:
        previous_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        if previous_version > LATEST_SCHEMA_VERSION:
            raise MigrationError(f"Database schema {previous_version} is newer than supported {LATEST_SCHEMA_VERSION}")
        _configure_persistent_database(connection)
        if previous_version == LATEST_SCHEMA_VERSION:
            return MigrationResult(previous_version, previous_version, None)

        if existed_before and _has_user_tables(connection):
            backup_path = _create_backup(connection, database_path, previous_version)

        secret_references, staged_secret_refs = _stage_legacy_secrets(connection, store)
        connection.execute("BEGIN IMMEDIATE")
        try:
            for migration in MIGRATIONS:
                if migration.VERSION <= previous_version:
                    continue
                if migration.VERSION == v002_domain_foundation.VERSION:
                    migration.apply(connection, secret_references)
                else:
                    migration.apply(connection)
                _record_migration(connection, migration.VERSION, migration.NAME)
                connection.execute(f"PRAGMA user_version = {migration.VERSION}")
            connection.commit()
            migration_committed = True
        except Exception:
            connection.rollback()
            raise

        if backup_path is not None:
            sanitize_legacy_backup(backup_path)
        return MigrationResult(previous_version, LATEST_SCHEMA_VERSION, backup_path)
    except Exception as error:
        if not migration_committed:
            for reference in staged_secret_refs:
                store.delete(reference)
        if isinstance(error, MigrationError):
            if error.backup_path is None:
                error.backup_path = backup_path
            raise
        raise MigrationError(f"Database migration failed: {error}", backup_path) from error
    finally:
        connection.close()


def _stage_legacy_secrets(connection: sqlite3.Connection, store: SecretStore) -> tuple[dict[str, str], list[str]]:
    if not _table_has_column(connection, "model_configs", "apiKey"):
        return {}, []

    references: dict[str, str] = {}
    staged: list[str] = []
    for row in connection.execute("SELECT localId, apiKey FROM model_configs WHERE apiKey <> ''"):
        reference = model_config_secret_ref(row["localId"])
        value = row["apiKey"]
        store.set(reference, value)
        if store.get(reference) != value:
            raise RuntimeError(f"Credential verification failed for model config {row['localId']}")
        references[row["localId"]] = reference
        staged.append(reference)
    return references, staged


def _create_backup(connection: sqlite3.Connection, database_path: Path, current_version: int) -> Path:
    backup_dir = database_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"pre-migration-v{current_version}-to-v{LATEST_SCHEMA_VERSION}-{timestamp}.sqlite3"
    with closing(sqlite3.connect(backup_path)) as backup_connection:
        connection.backup(backup_connection)
    return backup_path


def _record_migration(connection: sqlite3.Connection, version: int, name: str) -> None:
    connection.execute(
        "INSERT OR REPLACE INTO schema_migrations(version, name, appliedAt) VALUES (?, ?, ?)",
        (version, name, datetime.now(UTC).isoformat()),
    )


def _has_user_tables(connection: sqlite3.Connection) -> bool:
    return (
        connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' LIMIT 1"
        ).fetchone()
        is not None
    )


def _table_has_column(connection: sqlite3.Connection, table: str, column: str) -> bool:
    table_exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    ).fetchone()
    if table_exists is None:
        return False
    return column in {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def _configure_connection(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")


def _configure_persistent_database(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA synchronous = NORMAL")
    connection.execute("PRAGMA busy_timeout = 5000")


def sanitize_legacy_backup(backup_path: Path) -> None:
    with closing(sqlite3.connect(backup_path)) as connection:
        if _table_has_column(connection, "model_configs", "apiKey"):
            connection.execute("UPDATE model_configs SET apiKey = '' WHERE apiKey <> ''")
            connection.commit()
            connection.execute("VACUUM")
