from backend.app.db.connection import get_database_path
from backend.app.db.migrations import MigrationResult, migrate_database
from backend.app.security.secrets import SecretStore


def initialize_database(secret_store: SecretStore | None = None) -> MigrationResult:
    return migrate_database(get_database_path(), secret_store)
