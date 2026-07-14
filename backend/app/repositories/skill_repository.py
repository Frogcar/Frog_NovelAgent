import sqlite3


class SkillRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def list_active(self, enabled_only: bool = False) -> list[dict[str, object]]:
        condition = "AND enabled = 1" if enabled_only else ""
        rows = self.connection.execute(
            f"SELECT * FROM skills WHERE deletedAt IS NULL {condition} ORDER BY category, name, localId"
        ).fetchall()
        return [dict(row) for row in rows]

    def list_enabled_ids(self, skill_ids: list[str]) -> list[dict[str, object]]:
        if not skill_ids:
            return []
        placeholders = ", ".join("?" for _ in skill_ids)
        rows = self.connection.execute(
            f"SELECT * FROM skills WHERE localId IN ({placeholders}) AND enabled = 1 AND deletedAt IS NULL",
            tuple(skill_ids),
        ).fetchall()
        by_id = {str(row["localId"]): dict(row) for row in rows}
        return [by_id[skill_id] for skill_id in skill_ids if skill_id in by_id]

    def list_for_project(self, project_id: str) -> list[dict[str, object]]:
        rows = self.connection.execute(
            """SELECT skills.* FROM project_skill_links AS links
            JOIN skills ON skills.localId = links.skillId
            WHERE links.projectId = ? AND skills.enabled = 1 AND skills.deletedAt IS NULL
            ORDER BY skills.category, skills.name, skills.localId""",
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def replace_project_links(self, project_id: str, skill_ids: list[str], now: str) -> None:
        self.connection.execute("DELETE FROM project_skill_links WHERE projectId = ?", (project_id,))
        self.connection.executemany(
            "INSERT INTO project_skill_links(projectId, skillId, createdAt) VALUES (?, ?, ?)",
            [(project_id, skill_id, now) for skill_id in skill_ids],
        )

    def insert(self, values: tuple[object, ...]) -> None:
        self.connection.execute(
            """INSERT INTO skills(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              name, category, content, enabled, fileName, description, contentHash, sizeBytes,
              sourceType, securityWarnings, importedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, 1, ?, ?, ?, ?,
              'markdown_import', ?, ?)""",
            values,
        )

    def get(self, skill_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM skills WHERE localId = ? AND deletedAt IS NULL", (skill_id,)
        ).fetchone()
        return dict(row) if row else None

    def update(self, skill_id: str, changes: dict[str, object], now: str) -> bool:
        assignments = ", ".join(f"{name} = ?" for name in changes)
        cursor = self.connection.execute(
            f"UPDATE skills SET {assignments}, updatedAt = ?, version = version + 1, "
            "syncStatus = 'dirty' WHERE localId = ? AND deletedAt IS NULL",
            (*changes.values(), now, skill_id),
        )
        return cursor.rowcount == 1

    def archive(self, skill_id: str, now: str) -> bool:
        cursor = self.connection.execute(
            "UPDATE skills SET deletedAt = ?, enabled = 0, updatedAt = ?, version = version + 1 "
            "WHERE localId = ? AND deletedAt IS NULL",
            (now, now, skill_id),
        )
        return cursor.rowcount == 1

    def link_run(self, run_id: str, skills: list[dict[str, object]], now: str) -> None:
        self.connection.executemany(
            "INSERT INTO generation_run_skill_links(runId, skillId, contentHash, estimatedTokens, createdAt) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (
                    run_id,
                    skill["localId"],
                    skill["contentHash"],
                    _estimated_tokens(str(skill["content"])),
                    now,
                )
                for skill in skills
            ],
        )

    def link_run_snapshots(self, run_id: str, skills: list[dict[str, object]], now: str) -> None:
        self.connection.executemany(
            "INSERT INTO generation_run_skill_links(runId, skillId, contentHash, estimatedTokens, createdAt) "
            "VALUES (?, ?, ?, ?, ?)",
            [(run_id, skill["localId"], skill["contentHash"], skill["estimatedTokens"], now) for skill in skills],
        )

    def list_for_run(self, run_id: str | None) -> list[dict[str, object]]:
        if not run_id:
            return []
        rows = self.connection.execute(
            """SELECT skills.localId, skills.name, skills.category, links.contentHash,
              links.estimatedTokens FROM generation_run_skill_links AS links
              JOIN skills ON skills.localId = links.skillId WHERE links.runId = ?
              ORDER BY skills.name""",
            (run_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def _estimated_tokens(content: str) -> int:
    return max(1, len(content) // 4)
