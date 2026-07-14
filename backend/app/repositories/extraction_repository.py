import json
import re
import sqlite3


class ExtractionRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_items(self, project_id: str, status: str | None = None) -> list[dict[str, object]]:
        conditions = ["item.projectId = ?", "item.stageId IS NULL", "item.deletedAt IS NULL"]
        params: list[object] = [project_id]
        if status:
            conditions.append("item.status = ?")
            params.append(status)
        rows = self.connection.execute(
            f"""
            SELECT item.*, GROUP_CONCAT(source.conversationId) AS sourceConversationIds,
              GROUP_CONCAT(source.messageId) AS sourceMessageIds
            FROM extracted_items AS item
            LEFT JOIN extracted_item_sources AS source ON source.extractedItemId = item.localId
            WHERE {" AND ".join(conditions)}
            GROUP BY item.localId
            ORDER BY item.createdAt DESC, item.localId DESC
            """,
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def list_stage_items(self, stage_id: str, status: str | None = None) -> list[dict[str, object]]:
        conditions = ["item.stageId = ?", "item.deletedAt IS NULL"]
        params: list[object] = [stage_id]
        if status:
            conditions.append("item.status = ?")
            params.append(status)
        rows = self.connection.execute(
            f"""
            SELECT item.*, GROUP_CONCAT(source.conversationId) AS sourceConversationIds,
              GROUP_CONCAT(source.messageId) AS sourceMessageIds
            FROM extracted_items AS item
            LEFT JOIN extracted_item_sources AS source ON source.extractedItemId = item.localId
            WHERE {" AND ".join(conditions)}
            GROUP BY item.localId
            ORDER BY item.createdAt DESC, item.localId DESC
            """,
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_item(self, item_id: str) -> dict[str, object] | None:
        rows = self.list_items_for_ids([item_id])
        return rows[0] if rows else None

    def list_items_for_ids(self, item_ids: list[str]) -> list[dict[str, object]]:
        if not item_ids:
            return []
        placeholders = ", ".join("?" for _ in item_ids)
        rows = self.connection.execute(
            f"""
            SELECT item.*, GROUP_CONCAT(source.conversationId) AS sourceConversationIds,
              GROUP_CONCAT(source.messageId) AS sourceMessageIds
            FROM extracted_items AS item
            LEFT JOIN extracted_item_sources AS source ON source.extractedItemId = item.localId
            WHERE item.localId IN ({placeholders}) AND item.deletedAt IS NULL
            GROUP BY item.localId
            """,
            tuple(item_ids),
        ).fetchall()
        return [dict(row) for row in rows]

    def insert_item(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """
            INSERT INTO extracted_items (
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, stageId, sourceType, sourceId, targetType, title, category, summary, content,
              structuredPayload, status, acceptedTargetId, reviewedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, 'conversation', NULL,
              ?, ?, ?, ?, ?, ?, 'pending', NULL, NULL)
            """,
            values,
        )

    def insert_sources(self, item_id: str, sources: list[tuple[str, str]], created_at: str) -> None:
        self.connection.executemany(
            "INSERT OR IGNORE INTO extracted_item_sources("
            "extractedItemId, conversationId, messageId, createdAt) VALUES (?, ?, ?, ?)",
            [(item_id, conversation_id, message_id, created_at) for conversation_id, message_id in sources],
        )

    def update_pending(self, item_id: str, changes: dict[str, object], updated_at: str) -> bool:
        assignments = [f"{field} = ?" for field in changes]
        values = list(changes.values())
        assignments.extend(["updatedAt = ?", "version = version + 1", "syncStatus = 'dirty'"])
        values.extend([updated_at, item_id])
        cursor = self.connection.execute(
            f"UPDATE extracted_items SET {', '.join(assignments)} "
            "WHERE localId = ? AND status = 'pending' AND deletedAt IS NULL",
            tuple(values),
        )
        return cursor.rowcount == 1

    def mark_reviewed(self, item_id: str, status: str, target_id: str | None, reviewed_at: str) -> None:
        self.connection.execute(
            """
            UPDATE extracted_items
            SET status = ?, acceptedTargetId = ?, reviewedAt = ?, updatedAt = ?,
              version = version + 1, syncStatus = 'dirty'
            WHERE localId = ?
            """,
            (status, target_id, reviewed_at, reviewed_at, item_id),
        )

    def get_project_plan(self, project_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM project_plans WHERE projectId = ? AND deletedAt IS NULL", (project_id,)
        ).fetchone()
        return dict(row) if row else None

    def upsert_project_plan(self, project_id: str, field: str, value: str, source_id: str, now: str) -> str:
        existing = self.get_project_plan(project_id)
        if existing is None:
            local_id = source_id + ":project-plan"
            self.connection.execute(
                f"""
                INSERT INTO project_plans(
                  localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
                  projectId, {field}, sourceType, sourceId)
                VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, 'extracted_item', ?)
                """,
                (local_id, now, now, project_id, value, source_id),
            )
            return local_id
        self.connection.execute(
            f"UPDATE project_plans SET {field} = ?, sourceType = 'extracted_item', sourceId = ?, "
            "updatedAt = ?, version = version + 1 WHERE localId = ?",
            (value, source_id, now, existing["localId"]),
        )
        return str(existing["localId"])

    def insert_background_item(
        self,
        project_id: str,
        item: dict[str, object],
        source_id: str,
        now: str,
        stage_id: str | None = None,
    ) -> str:
        target_id = source_id + ":background"
        self.connection.execute(
            """
            INSERT INTO background_items(localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, stageId, name, category, summary, content, sourceType, sourceId, confirmed,
              status, importance)
            VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 'extracted_item', ?, 1,
              'approved', 50)
            """,
            (
                target_id,
                now,
                now,
                project_id,
                stage_id,
                item["title"],
                item["category"],
                item["summary"],
                item["content"],
                source_id,
            ),
        )
        return target_id

    def insert_character(self, project_id: str, item: dict[str, object], source_id: str, now: str) -> str:
        target_id = source_id + ":character"
        payload = _payload(item)
        self.connection.execute(
            """
            INSERT INTO characters(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, name, roleType, summary, coreGoal, conflict, growthArc, secretOrTwist,
              extraNotes, sourceType, sourceId)
            VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, '', 'extracted_item', ?)
            """,
            (
                target_id,
                now,
                now,
                project_id,
                item["title"],
                item["category"],
                item["summary"],
                payload.get("coreGoal", ""),
                payload.get("conflict", ""),
                payload.get("growthArc", ""),
                payload.get("secretOrTwist", ""),
                source_id,
            ),
        )
        return target_id

    def insert_story_thread(self, project_id: str, item: dict[str, object], source_id: str, now: str) -> str:
        target_id = source_id + ":story-thread"
        self.connection.execute(
            """INSERT INTO story_threads(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, type, title, description, status, introducedChapterId, resolvedChapterId,
              importance
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, 'main', ?, ?, 'planned',
              NULL, NULL, 80)""",
            (target_id, now, now, project_id, item["title"], item["content"] or item["summary"]),
        )
        return target_id

    def insert_stage(self, project_id: str, item: dict[str, object], source_id: str, now: str) -> str:
        target_id = source_id + ":stage"
        payload = _payload(item)
        requested_number = int(payload.get("stageNumber") or 0)
        occupied = self.connection.execute(
            "SELECT 1 FROM stages WHERE projectId = ? AND stageNumber = ? "
            "AND deletedAt IS NULL AND status <> 'archived'",
            (project_id, requested_number),
        ).fetchone()
        if requested_number <= 0 or occupied:
            row = self.connection.execute(
                "SELECT COALESCE(MAX(stageNumber), 0) + 1 FROM stages "
                "WHERE projectId = ? AND deletedAt IS NULL AND status <> 'archived'",
                (project_id,),
            ).fetchone()
            requested_number = int(row[0])
        self.connection.execute(
            """INSERT INTO stages(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, stageNumber, name, summary, coreTask, expectedChapterCount,
              transitionFrom, transitionTo, status, sourceType, sourceId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?,
              'draft', 'extracted_item', ?)""",
            (
                target_id,
                now,
                now,
                project_id,
                requested_number,
                item["title"],
                payload.get("summary") or item["summary"],
                payload.get("coreTask") or item["content"],
                _first_non_negative_int(payload.get("expectedChapterCount")),
                payload.get("transitionFrom", ""),
                payload.get("transitionTo", ""),
                source_id,
            ),
        )
        return target_id


def _payload(item: dict[str, object]) -> dict[str, str]:
    try:
        value = json.loads(str(item.get("structuredPayload") or "{}"))
    except json.JSONDecodeError:
        return {}
    return {str(key): str(item_value) for key, item_value in value.items()} if isinstance(value, dict) else {}


def _first_non_negative_int(value: object) -> int:
    match = re.search(r"\d+", str(value or ""))
    return int(match.group()) if match else 0
