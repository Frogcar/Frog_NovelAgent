import sqlite3

MODEL_CONFIG_COLUMNS = """
  localId, cloudId, userId, name, providerType, baseUrl, secretRef, model,
  temperature, maxTokens, requestTimeoutSeconds, capabilities, lastTestStatus,
  lastTestedAt, lastTestErrorCode, isOfficial, isDefault, syncStatus, version,
  createdAt, updatedAt, deletedAt
"""


class ModelConfigRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_active(self) -> list[dict[str, object]]:
        rows = self.connection.execute(
            f"""
            SELECT {MODEL_CONFIG_COLUMNS}
            FROM model_configs
            WHERE deletedAt IS NULL
            ORDER BY isDefault DESC, updatedAt DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]

    def get_active(self, local_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            f"""
            SELECT {MODEL_CONFIG_COLUMNS}
            FROM model_configs
            WHERE localId = ? AND deletedAt IS NULL
            """,
            (local_id,),
        ).fetchone()
        return dict(row) if row else None

    def clear_default(self) -> None:
        self.connection.execute("UPDATE model_configs SET isDefault = 0 WHERE deletedAt IS NULL")

    def insert(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """
            INSERT INTO model_configs (
              localId, cloudId, userId, name, providerType, baseUrl, secretRef,
              model, temperature, capabilities,
              lastTestStatus, lastTestedAt, lastTestErrorCode, isOfficial, isDefault,
              syncStatus, version, createdAt, updatedAt, deletedAt
            ) VALUES (?, NULL, NULL, ?, ?, ?, ?, ?, ?, '{}',
              'untested', NULL, NULL, 0, ?, 'local_only', 1, ?, ?, NULL)
            """,
            values,
        )

    def record_connection_test(
        self,
        local_id: str,
        *,
        status: str,
        tested_at: str,
        error_code: str | None,
        capabilities: str,
    ) -> None:
        self.update(
            local_id,
            {
                "lastTestStatus": status,
                "lastTestedAt": tested_at,
                "lastTestErrorCode": error_code,
                "capabilities": capabilities,
            },
            tested_at,
        )

    def update(self, local_id: str, changes: dict[str, object], updated_at: str) -> None:
        assignments = [f"{key} = ?" for key in changes]
        values = list(changes.values())
        assignments.extend(["updatedAt = ?", "version = version + 1", "syncStatus = 'dirty'"])
        values.extend([updated_at, local_id])
        self.connection.execute(
            f"UPDATE model_configs SET {', '.join(assignments)} WHERE localId = ? AND deletedAt IS NULL",
            tuple(values),
        )

    def archive(self, local_id: str, archived_at: str) -> None:
        self.connection.execute(
            """
            UPDATE model_configs
            SET deletedAt = ?, updatedAt = ?, version = version + 1, syncStatus = 'dirty', isDefault = 0
            WHERE localId = ? AND deletedAt IS NULL
            """,
            (archived_at, archived_at, local_id),
        )
