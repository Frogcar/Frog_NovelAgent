import json
import sqlite3


class PlanningRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def get_stage_plan(self, stage_plan_id: str, project_id: str | None = None) -> dict[str, object] | None:
        query = "SELECT * FROM stage_plans WHERE localId = ? AND deletedAt IS NULL"
        params: tuple[object, ...] = (stage_plan_id,)
        if project_id:
            query += " AND projectId = ?"
            params += (project_id,)
        row = self.connection.execute(query, params).fetchone()
        return dict(row) if row else None

    def get_workspace_plan(self, stage_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM stage_plans WHERE stageId = ? AND deletedAt IS NULL",
            (stage_id,),
        ).fetchone()
        return dict(row) if row else None

    def upsert_workspace_plan(
        self,
        stage: dict[str, object],
        payload: dict[str, object],
        local_id: str,
        now: str,
        *,
        source_type: str = "manual",
        source_id: str | None = None,
        snapshot_id: str | None = None,
        run_id: str | None = None,
    ) -> str:
        existing = self.get_workspace_plan(str(stage["localId"]))
        values = {
            **payload,
            "projectId": stage["projectId"],
            "stageId": stage["localId"],
            "stageNumber": stage["stageNumber"],
            "name": stage["name"],
            "startChapterNumber": 1,
            "endChapterNumber": max(1, int(payload["chapterCount"] or 1)),
            "sourceType": source_type,
            "sourceId": source_id,
            "contextSnapshotId": snapshot_id,
            "generationRunId": run_id,
        }
        if existing is not None:
            changes = {
                key: values[key]
                for key in (
                    "name",
                    "chapterCount",
                    "mainLine",
                    "stageGoal",
                    "mainCharacters",
                    "keyEvents",
                    "worldProgression",
                    "emotionCurve",
                    "endingHook",
                    "status",
                    "stageNumber",
                    "startChapterNumber",
                    "endChapterNumber",
                    "sourceType",
                    "sourceId",
                    "contextSnapshotId",
                    "generationRunId",
                    "stageId",
                    "startState",
                    "endState",
                    "coreConflict",
                    "foreshadowingPlan",
                    "styleGuide",
                    "notes",
                    "userInstruction",
                )
            }
            self._update("stage_plans", str(existing["localId"]), changes, now)
            return str(existing["localId"])
        self.connection.execute(
            """INSERT INTO stage_plans(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, stageId, name, chapterCount, mainLine, stageGoal, mainCharacters, keyEvents,
              worldProgression, emotionCurve, endingHook, status, stageNumber, startChapterNumber,
              endChapterNumber, sourceType, sourceId, contextSnapshotId, generationRunId, startState,
              endState, coreConflict, foreshadowingPlan, styleGuide, notes, userInstruction
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
              ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                local_id,
                now,
                now,
                values["projectId"],
                values["stageId"],
                values["name"],
                values["chapterCount"],
                values["mainLine"],
                values["stageGoal"],
                values["mainCharacters"],
                values["keyEvents"],
                values["worldProgression"],
                values["emotionCurve"],
                values["endingHook"],
                values["status"],
                values["stageNumber"],
                values["startChapterNumber"],
                values["endChapterNumber"],
                values["sourceType"],
                values["sourceId"],
                values["contextSnapshotId"],
                values["generationRunId"],
                values["startState"],
                values["endState"],
                values["coreConflict"],
                values["foreshadowingPlan"],
                values["styleGuide"],
                values["notes"],
                values["userInstruction"],
            ),
        )
        return local_id

    def list_chapters(self, project_id: str, stage_id: str | None = None) -> list[dict[str, object]]:
        conditions = ["projectId = ?", "deletedAt IS NULL"]
        params: list[object] = [project_id]
        if stage_id:
            conditions.append("stagePlanId = ?")
            params.append(stage_id)
        rows = self.connection.execute(
            f"SELECT * FROM chapter_plans WHERE {' AND '.join(conditions)} ORDER BY chapterNumber, localId",
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_chapter(self, chapter_id: str) -> dict[str, object] | None:
        row = self.connection.execute(
            "SELECT * FROM chapter_plans WHERE localId = ? AND deletedAt IS NULL", (chapter_id,)
        ).fetchone()
        return dict(row) if row else None

    def insert_chapter(
        self,
        project_id: str,
        payload: dict[str, object],
        local_id: str,
        now: str,
        *,
        source_type: str = "manual",
        source_id: str | None = None,
        snapshot_id: str | None = None,
        run_id: str | None = None,
    ) -> None:
        self.connection.execute(
            """INSERT INTO chapter_plans(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, stagePlanId, chapterNumber, title, chapterGoal, conflict, characters,
              keyEvents, revealedInfo, foreshadowing, endingHook, notes, status, foreshadowingPlan,
              sourceType, sourceId, contextSnapshotId, generationRunId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
              ?, ?, ?, ?, ?, ?)""",
            (
                local_id,
                now,
                now,
                project_id,
                payload.get("stagePlanId"),
                payload["chapterNumber"],
                payload["title"],
                payload["chapterGoal"],
                payload["conflict"],
                payload["characters"],
                payload["keyEvents"],
                payload["revealedInfo"],
                payload["foreshadowingPlan"],
                payload["endingHook"],
                payload["notes"],
                payload["status"],
                payload["foreshadowingPlan"],
                source_type,
                source_id,
                snapshot_id,
                run_id,
            ),
        )

    def update_chapter(self, chapter_id: str, changes: dict[str, object], now: str) -> bool:
        changes["foreshadowing"] = changes["foreshadowingPlan"]
        return self._update("chapter_plans", chapter_id, changes, now)

    def reorder_chapters(
        self,
        project_id: str,
        ordered_ids: list[str],
        start_number: int,
        now: str,
    ) -> None:
        target_numbers = list(range(start_number, start_number + len(ordered_ids)))
        placeholders = ", ".join("?" for _ in ordered_ids)
        rows = self.connection.execute(
            f"SELECT localId FROM chapter_plans WHERE projectId = ? AND localId IN ({placeholders}) "
            "AND deletedAt IS NULL",
            (project_id, *ordered_ids),
        ).fetchall()
        if {row[0] for row in rows} != set(ordered_ids):
            raise ValueError("存在不属于当前项目的章节规划")
        conflicts = self.connection.execute(
            f"SELECT chapterNumber FROM chapter_plans WHERE projectId = ? AND deletedAt IS NULL "
            f"AND localId NOT IN ({placeholders}) AND chapterNumber IN ({', '.join('?' for _ in target_numbers)})",
            (project_id, *ordered_ids, *target_numbers),
        ).fetchall()
        if conflicts:
            raise sqlite3.IntegrityError("target chapter numbers occupied")
        for offset, chapter_id in enumerate(ordered_ids):
            self.connection.execute(
                "UPDATE chapter_plans SET chapterNumber = ?, updatedAt = ? WHERE localId = ?",
                (-(offset + 1), now, chapter_id),
            )
        for chapter_number, chapter_id in zip(target_numbers, ordered_ids, strict=True):
            self.connection.execute(
                "UPDATE chapter_plans SET chapterNumber = ?, updatedAt = ?, version = version + 1, "
                "syncStatus = 'dirty' WHERE localId = ?",
                (chapter_number, now, chapter_id),
            )

    def create_generation_trace(
        self,
        project_id: str,
        task_type: str,
        snapshot_id: str,
        provider_type: str,
        model: str,
        prompt_id: str,
        prompt_version: str,
        now: str,
        job_id: str,
        run_id: str,
        input_summary: dict[str, object],
        stage_id: str | None = None,
    ) -> None:
        self.connection.execute(
            """INSERT INTO generation_jobs(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              projectId, chapterId, taskType, status, inputSummary, idempotencyKey, cancelRequested,
              conversationId, sourceMessageId, stageId
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, NULL, ?, 'completed', ?, NULL, 0,
              NULL, NULL, ?)""",
            (job_id, now, now, project_id, task_type, json.dumps(input_summary, ensure_ascii=False), stage_id),
        )
        self.connection.execute(
            """INSERT INTO generation_runs(
              localId, cloudId, userId, syncStatus, version, createdAt, updatedAt, deletedAt,
              jobId, projectId, contextSnapshotId, providerType, model, promptId, promptVersion,
              status, inputTokens, outputTokens, errorCode, errorSummary, startedAt, finishedAt
            ) VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, 'completed',
              NULL, NULL, NULL, NULL, ?, ?)""",
            (
                run_id,
                now,
                now,
                job_id,
                project_id,
                snapshot_id,
                provider_type,
                model,
                prompt_id,
                prompt_version,
                now,
                now,
            ),
        )

    def append_snapshot_section(
        self,
        snapshot_id: str,
        section: dict[str, object],
        entity_id: str,
        estimated_tokens: int,
        now: str,
    ) -> None:
        row = self.connection.execute(
            "SELECT compiledSections, entityRefs FROM context_snapshots WHERE localId = ?",
            (snapshot_id,),
        ).fetchone()
        if row is None:
            raise ValueError("context snapshot not found")
        sections = json.loads(str(row["compiledSections"] or "[]"))
        refs = json.loads(str(row["entityRefs"] or "[]"))
        sections.append(section)
        if entity_id not in refs:
            refs.append(entity_id)
        self.connection.execute(
            "UPDATE context_snapshots SET compiledSections = ?, entityRefs = ?, "
            "estimatedTokens = estimatedTokens + ?, updatedAt = ?, version = version + 1 WHERE localId = ?",
            (
                json.dumps(sections, ensure_ascii=False),
                json.dumps(refs, ensure_ascii=False),
                estimated_tokens,
                now,
                snapshot_id,
            ),
        )

    def _update(self, table: str, local_id: str, changes: dict[str, object], now: str) -> bool:
        assignments = [f"{field} = ?" for field in changes]
        cursor = self.connection.execute(
            f"UPDATE {table} SET {', '.join(assignments)}, updatedAt = ?, version = version + 1, "
            "syncStatus = 'dirty' WHERE localId = ? AND deletedAt IS NULL",
            (*changes.values(), now, local_id),
        )
        return cursor.rowcount == 1
