# ruff: noqa: E501

import json
import sqlite3


class MemoryRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def project_exists(self, project_id: str) -> bool:
        return (
            self.connection.execute(
                "SELECT 1 FROM projects WHERE localId = ? AND deletedAt IS NULL", (project_id,)
            ).fetchone()
            is not None
        )

    def get_project_plan(self, project_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM project_plans WHERE projectId = ? AND deletedAt IS NULL", (project_id,)
        ).fetchone()
        return dict(row) if row else None

    def upsert_project_plan(self, project_id: str, changes: dict[str, object], now: str, local_id: str) -> None:
        existing = self.get_project_plan(project_id)
        if existing is not None and not changes:
            return
        if existing is None:
            columns = ["localId", "createdAt", "updatedAt", "projectId", *changes]
            placeholders = ", ".join("?" for _ in columns)
            self.connection.execute(
                f"INSERT INTO project_plans ({', '.join(columns)}, cloudId, userId, syncStatus, version, deletedAt, sourceType, sourceId) "
                f"VALUES ({placeholders}, NULL, NULL, 'local_only', 1, NULL, 'manual', NULL)",
                (local_id, now, now, project_id, *changes.values()),
            )
            return
        assignments = [f"{field} = ?" for field in changes]
        self.connection.execute(
            f"UPDATE project_plans SET {', '.join(assignments)}, updatedAt = ?, version = version + 1, syncStatus = 'dirty' "
            "WHERE localId = ?",
            (*changes.values(), now, existing["localId"]),
        )

    def list_canon(self, project_id: str, query: str | None, status: str | None) -> list[dict[str, object]]:
        return self._list("background_items", project_id, query, status, "name", project_scope=True)

    def list_stage_backgrounds(
        self,
        stage_id: str,
        query: str | None,
        status: str | None,
        category: str | None,
    ) -> list[dict[str, object]]:
        conditions = ["stageId = ?"]
        params: list[object] = [stage_id]
        self._append_status_filters(conditions, params, status)
        if category:
            conditions.append("category = ?")
            params.append(category)
        if query:
            conditions.append("(name LIKE ? OR summary LIKE ? OR content LIKE ?)")
            term = f"%{query.strip()}%"
            params.extend([term, term, term])
        rows = self.connection.execute(
            f"SELECT * FROM background_items WHERE {' AND '.join(conditions)} ORDER BY importance DESC, updatedAt DESC",
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def list_characters(self, project_id: str, query: str | None, status: str | None) -> list[dict[str, object]]:
        return self._list("characters", project_id, query, status, "name")

    def _list(
        self,
        table: str,
        project_id: str,
        query: str | None,
        status: str | None,
        text_field: str,
        *,
        project_scope: bool = False,
    ) -> list[dict[str, object]]:
        conditions = ["projectId = ?"]
        params: list[object] = [project_id]
        if project_scope:
            conditions.append("stageId IS NULL")
        self._append_status_filters(conditions, params, status)
        if query:
            conditions.append(f"({text_field} LIKE ? OR summary LIKE ?)")
            params.extend([f"%{query.strip()}%", f"%{query.strip()}%"])
        rows = self.connection.execute(
            f"SELECT * FROM {table} WHERE {' AND '.join(conditions)} ORDER BY importance DESC, updatedAt DESC",
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _append_status_filters(conditions: list[str], params: list[object], status: str | None) -> None:
        if status == "archived":
            conditions.extend(["status = ?", "deletedAt IS NOT NULL"])
            params.append(status)
            return
        conditions.append("deletedAt IS NULL")
        if status:
            conditions.append("status = ?")
            params.append(status)

    def insert_canon(self, project_id: str, payload: dict[str, object], local_id: str, now: str) -> None:
        self.connection.execute(
            """INSERT INTO background_items(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, name, category, summary, content, relatedCharacterIds, relatedChapterIds,
              sourceType, sourceId, confirmed, status, importance
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, '[]', '[]', 'manual', NULL, ?, ?, ?)""",
            (
                local_id,
                now,
                now,
                project_id,
                payload["name"],
                payload["category"],
                payload["summary"],
                payload["content"],
                int(payload["status"] == "approved"),
                payload["status"],
                payload["importance"],
            ),
        )

    def insert_stage_background(
        self,
        project_id: str,
        stage_id: str,
        payload: dict[str, object],
        local_id: str,
        now: str,
    ) -> None:
        self.connection.execute(
            """INSERT INTO background_items(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, stageId, name, category, summary, content, relatedCharacterIds,
              relatedChapterIds, sourceType, sourceId, confirmed, status, importance
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, '[]', '[]',
              'manual', NULL, ?, ?, ?)""",
            (
                local_id,
                now,
                now,
                project_id,
                stage_id,
                payload["name"],
                payload["category"],
                payload["summary"],
                payload["content"],
                int(payload["status"] == "approved"),
                payload["status"],
                payload["importance"],
            ),
        )

    def get_stage_project_id(self, stage_id: str) -> str | None:
        row = self.connection.execute(
            "SELECT projectId FROM stages WHERE localId = ? AND deletedAt IS NULL AND status <> 'archived'",
            (stage_id,),
        ).fetchone()
        return str(row[0]) if row else None

    def get_stage_background(self, local_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM background_items WHERE localId = ? AND stageId IS NOT NULL AND deletedAt IS NULL",
            (local_id,),
        ).fetchone()
        return dict(row) if row else None

    def insert_character(self, project_id: str, payload: dict[str, object], local_id: str, now: str) -> None:
        self.connection.execute(
            """INSERT INTO characters(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, name, roleType, summary, coreGoal, conflict, relationships, growthArc, secretOrTwist,
              extraNotes, sourceType, sourceId, aliases, status, importance
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, 'manual', NULL, ?, ?, ?)""",
            (
                local_id,
                now,
                now,
                project_id,
                payload["name"],
                payload["roleType"],
                payload["summary"],
                payload["coreGoal"],
                payload["conflict"],
                payload["growthArc"],
                payload["secretOrTwist"],
                payload["extraNotes"],
                json.dumps(payload["aliases"], ensure_ascii=False),
                payload["status"],
                payload["importance"],
            ),
        )

    def update_entity(self, table: str, local_id: str, changes: dict[str, object], now: str) -> bool:
        if "aliases" in changes:
            changes["aliases"] = json.dumps(changes["aliases"], ensure_ascii=False)
        assignments = [f"{field} = ?" for field in changes]
        cursor = self.connection.execute(
            f"UPDATE {table} SET {', '.join(assignments)}, updatedAt = ?, version = version + 1, syncStatus = 'dirty' "
            "WHERE localId = ? AND deletedAt IS NULL",
            (*changes.values(), now, local_id),
        )
        return cursor.rowcount == 1

    def archive_entity(self, table: str, local_id: str, now: str) -> bool:
        cursor = self.connection.execute(
            f"UPDATE {table} SET status = 'archived', deletedAt = ?, updatedAt = ?, version = version + 1, syncStatus = 'dirty' "
            "WHERE localId = ? AND deletedAt IS NULL",
            (now, now, local_id),
        )
        return cursor.rowcount == 1

    def delete_entity(self, table: str, local_id: str) -> bool:
        if table == "characters":
            self.connection.execute(
                "DELETE FROM character_relationships WHERE fromCharacterId = ? OR toCharacterId = ?",
                (local_id, local_id),
            )
            self.connection.execute("DELETE FROM character_states WHERE characterId = ?", (local_id,))
        cursor = self.connection.execute(f"DELETE FROM {table} WHERE localId = ?", (local_id,))
        return cursor.rowcount == 1

    def list_relationships(self, project_id: str) -> list[dict[str, object]]:
        rows = self.connection.execute(
            "SELECT * FROM character_relationships WHERE projectId = ? AND deletedAt IS NULL ORDER BY updatedAt DESC",
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def insert_relationship(self, project_id: str, payload: dict[str, object], local_id: str, now: str) -> None:
        self.connection.execute(
            """INSERT INTO character_relationships(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, fromCharacterId, toCharacterId, relationshipType, description, status, sourceType, sourceId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 'manual', NULL)""",
            (
                local_id,
                now,
                now,
                project_id,
                payload["fromCharacterId"],
                payload["toCharacterId"],
                payload["relationshipType"],
                payload["description"],
                payload["status"],
            ),
        )

    def list_threads(self, project_id: str) -> list[dict[str, object]]:
        rows = self.connection.execute(
            "SELECT * FROM story_threads WHERE projectId = ? AND deletedAt IS NULL ORDER BY importance DESC, updatedAt DESC",
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def insert_thread(self, project_id: str, payload: dict[str, object], local_id: str, now: str) -> None:
        self.connection.execute(
            """INSERT INTO story_threads(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, type, title, description, status, introducedChapterId, resolvedChapterId, importance
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, NULL, NULL, ?)""",
            (
                local_id,
                now,
                now,
                project_id,
                payload["type"],
                payload["title"],
                payload["description"],
                payload["status"],
                payload["importance"],
            ),
        )

    def save_snapshot(
        self,
        project_id: str,
        task_type: str,
        sections: list[dict[str, object]],
        refs: list[str],
        tokens: int,
        truncated: bool,
        local_id: str,
        now: str,
    ) -> None:
        self.connection.execute(
            """INSERT INTO context_snapshots(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, taskType, entityRefs, compiledSections, estimatedTokens, wasTruncated, compilerVersion
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 'v2')""",
            (
                local_id,
                now,
                now,
                project_id,
                task_type,
                json.dumps(refs, ensure_ascii=False),
                json.dumps(sections, ensure_ascii=False),
                tokens,
                int(truncated),
            ),
        )
