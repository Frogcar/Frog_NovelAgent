from __future__ import annotations

import sqlite3

CONVERSATION_COLUMNS = """
  conversations.localId, conversations.projectId, conversations.stageId, conversations.category,
  conversations.title, conversations.createdAt, conversations.updatedAt,
  conversations.deletedAt,
  (SELECT COUNT(*) FROM messages
    WHERE messages.conversationId = conversations.localId
      AND messages.deletedAt IS NULL) AS messageCount,
  (SELECT MAX(messages.createdAt) FROM messages
    WHERE messages.conversationId = conversations.localId
      AND messages.deletedAt IS NULL) AS lastMessageAt
"""

MESSAGE_COLUMNS = """
  localId, projectId, conversationId, role, content, status, generationRunId,
  tokenUsage, modelConfigId, createdAt, updatedAt, deletedAt
"""


class ConversationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def project_exists(self, project_id: str) -> bool:
        return (
            self.connection.execute(
                "SELECT 1 FROM projects WHERE localId = ? AND deletedAt IS NULL",
                (project_id,),
            ).fetchone()
            is not None
        )

    def list(self, project_id: str, stage_id: str | None = None) -> list[dict[str, object]]:
        scope_condition = "conversations.stageId = ?" if stage_id else "conversations.stageId IS NULL"
        params: tuple[object, ...] = (project_id, stage_id) if stage_id else (project_id,)
        rows = self.connection.execute(
            f"""
            SELECT {CONVERSATION_COLUMNS}
            FROM conversations
            WHERE conversations.projectId = ? AND {scope_condition} AND conversations.deletedAt IS NULL
            ORDER BY COALESCE(lastMessageAt, conversations.updatedAt) DESC, conversations.localId
            """,
            params,
        ).fetchall()
        return [dict(row) for row in rows]

    def get_active(self, conversation_id: str, project_id: str | None = None) -> dict[str, object] | None:
        conditions = ["conversations.localId = ?", "conversations.deletedAt IS NULL"]
        params: list[object] = [conversation_id]
        if project_id is not None:
            conditions.append("conversations.projectId = ?")
            params.append(project_id)
        row = self.connection.execute(
            f"SELECT {CONVERSATION_COLUMNS} FROM conversations WHERE {' AND '.join(conditions)}",
            tuple(params),
        ).fetchone()
        return dict(row) if row else None

    def insert(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """
            INSERT INTO conversations (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
              deletedAt, projectId, stageId, category, title
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?)
            """,
            values,
        )

    def update(self, conversation_id: str, changes: dict[str, object], updated_at: str) -> None:
        assignments = [f"{field} = ?" for field in changes]
        values = list(changes.values())
        assignments.extend(["updatedAt = ?", "version = version + 1", "syncStatus = 'dirty'"])
        values.extend([updated_at, conversation_id])
        self.connection.execute(
            f"UPDATE conversations SET {', '.join(assignments)} WHERE localId = ? AND deletedAt IS NULL",
            tuple(values),
        )

    def archive(self, conversation_id: str, archived_at: str) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE conversations
            SET deletedAt = ?, updatedAt = ?, version = version + 1, syncStatus = 'dirty'
            WHERE localId = ? AND deletedAt IS NULL
            """,
            (archived_at, archived_at, conversation_id),
        )
        return cursor.rowcount == 1

    def touch(self, conversation_id: str, updated_at: str) -> None:
        self.connection.execute(
            "UPDATE conversations SET updatedAt = ?, version = version + 1 WHERE localId = ?",
            (updated_at, conversation_id),
        )

    def list_messages(
        self,
        conversation_id: str,
        *,
        limit: int,
        before: str | None = None,
    ) -> list[dict[str, object]]:
        before_clause = "AND createdAt < ?" if before else ""
        params: list[object] = [conversation_id]
        if before:
            params.append(before)
        params.append(limit)
        rows = self.connection.execute(
            f"""
            SELECT * FROM (
              SELECT {MESSAGE_COLUMNS}
              FROM messages
              WHERE conversationId = ? AND deletedAt IS NULL {before_clause}
              ORDER BY createdAt DESC, localId DESC
              LIMIT ?
            ) ORDER BY createdAt ASC, localId ASC
            """,
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_message(self, message_id: str, conversation_id: str | None = None) -> dict[str, object] | None:
        conditions = ["localId = ?", "deletedAt IS NULL"]
        params: list[object] = [message_id]
        if conversation_id is not None:
            conditions.append("conversationId = ?")
            params.append(conversation_id)
        row = self.connection.execute(
            f"SELECT {MESSAGE_COLUMNS} FROM messages WHERE {' AND '.join(conditions)}",
            tuple(params),
        ).fetchone()
        return dict(row) if row else None

    def insert_message(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """
            INSERT INTO messages (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
              deletedAt, projectId, conversationId, role, content, status,
              generationRunId, tokenUsage, modelConfigId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )

    def update_user_message(self, message_id: str, content: str, updated_at: str) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE messages
            SET content = ?, updatedAt = ?, version = version + 1, syncStatus = 'dirty'
            WHERE localId = ? AND role = 'user' AND deletedAt IS NULL
            """,
            (content, updated_at, message_id),
        )
        return cursor.rowcount == 1

    def archive_message(self, message_id: str, archived_at: str) -> bool:
        cursor = self.connection.execute(
            """
            UPDATE messages
            SET deletedAt = ?, updatedAt = ?, version = version + 1, syncStatus = 'dirty'
            WHERE localId = ? AND deletedAt IS NULL
            """,
            (archived_at, archived_at, message_id),
        )
        return cursor.rowcount == 1

    def get_ready_model(self, project_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            """
            SELECT model_configs.*
            FROM projects
            JOIN model_configs ON model_configs.localId = projects.defaultModelConfigId
            WHERE projects.localId = ? AND projects.deletedAt IS NULL
              AND model_configs.deletedAt IS NULL
              AND model_configs.lastTestStatus = 'success'
            """,
            (project_id,),
        ).fetchone()
        return dict(row) if row else None
