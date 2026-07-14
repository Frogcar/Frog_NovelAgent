import json
import re
import sqlite3

from backend.app.repositories.writing_repository import WritingRepository
from backend.app.services.common import new_local_id


def create_memory_candidates(
    connection: sqlite3.Connection,
    repository: WritingRepository,
    chapter: dict[str, object],
    revision: dict[str, object],
    now: str,
) -> None:
    content = str(revision["content"])
    summary = str(revision.get("summary") or content[:240]).strip()
    base = (chapter["projectId"], chapter["localId"], revision["localId"])
    repository.insert_candidate((new_local_id(), now, now, *base, "chapter_summary", "章节摘要", summary, "{}"))
    repository.insert_candidate(
        (
            new_local_id(),
            now,
            now,
            *base,
            "timeline_event",
            str(chapter["title"]),
            summary,
            json.dumps({"sequence": chapter["chapterNumber"]}),
        )
    )
    plan = repository.get_plan(chapter.get("chapterPlanId"))
    names = re.split(r"[,，、\s]+", str(plan.get("characters") or "")) if plan else []
    for name in filter(None, names):
        character = connection.execute(
            "SELECT localId, name FROM characters WHERE projectId = ? AND name = ? AND deletedAt IS NULL",
            (chapter["projectId"], name),
        ).fetchone()
        if character:
            payload = json.dumps(
                {"characterId": character["localId"], "characterName": character["name"]}, ensure_ascii=False
            )
            repository.insert_candidate(
                (new_local_id(), now, now, *base, "character_state", f"{name} · 章节后状态", summary, payload)
            )


def accept_candidate(
    connection: sqlite3.Connection,
    candidate: dict[str, object],
    now: str,
) -> str | None:
    payload = json.loads(str(candidate["structuredPayload"] or "{}"))
    target_id = new_local_id()
    if candidate["kind"] == "chapter_summary":
        connection.execute(
            "UPDATE chapter_revisions SET summary = ?, updatedAt = ?, version = version + 1 WHERE localId = ?",
            (candidate["content"], now, candidate["sourceRevisionId"]),
        )
        return str(candidate["sourceRevisionId"])
    if candidate["kind"] == "timeline_event":
        connection.execute(
            """INSERT INTO timeline_events(localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
              deletedAt, projectId, chapterId, sequence, storyTime, title, summary, status, sourceRevisionId)
              VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, '', ?, ?, 'confirmed', ?)""",
            (
                target_id,
                now,
                now,
                candidate["projectId"],
                candidate["chapterId"],
                int(payload.get("sequence", 0)),
                candidate["title"],
                candidate["content"],
                candidate["sourceRevisionId"],
            ),
        )
        return target_id
    character_id = payload.get("characterId")
    if character_id:
        connection.execute(
            """INSERT INTO character_states(localId, cloudId, userId, syncStatus, version, createdAt, updatedAt,
              deletedAt, projectId, characterId, chapterId, location, physicalState, emotionalState,
              knowledgeState, inventoryState, relationshipNotes, sourceRevisionId)
              VALUES (?, NULL, NULL, 'local_only', 1, ?, ?, NULL, ?, ?, ?, '', '', '', ?, '', '', ?)""",
            (
                target_id,
                now,
                now,
                candidate["projectId"],
                character_id,
                candidate["chapterId"],
                candidate["content"],
                candidate["sourceRevisionId"],
            ),
        )
        return target_id
    return None
