import hashlib
import io
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException

from backend.app.core.config import get_settings
from backend.app.db.connection import get_connection, get_database_path
from backend.app.db.migrations import LATEST_SCHEMA_VERSION, migrate_database

BACKUP_FORMAT = "novel-agent-backup"
BACKUP_VERSION = 1
MAX_BACKUP_BYTES = 256 * 1024 * 1024
ACTIVE_JOB_STATUSES = (
    "queued",
    "preparing_context",
    "requesting_model",
    "streaming",
    "validating",
    "saving",
)
_maintenance_lock = threading.Lock()


@dataclass(frozen=True)
class ExportDocument:
    file_name: str
    content: bytes


@dataclass(frozen=True)
class RestoreResult:
    schema_version: int
    project_count: int
    chapter_count: int
    skill_count: int
    safety_backup_name: str


def export_markdown(
    project_id: str,
    *,
    chapter_id: str | None = None,
    include_drafts: bool = False,
) -> ExportDocument:
    with get_connection() as connection:
        project = connection.execute(
            "SELECT title FROM projects WHERE localId = ? AND deletedAt IS NULL", (project_id,)
        ).fetchone()
        if project is None:
            raise HTTPException(status_code=404, detail="项目不存在或已归档")
        rows = _export_chapters(connection, project_id, chapter_id, include_drafts)
    if chapter_id and not rows:
        raise HTTPException(status_code=404, detail="章节不存在，或没有符合导出条件的版本")
    if not rows:
        raise HTTPException(status_code=422, detail="没有已确认章节；可选择包含当前草稿后再导出")
    title = str(project["title"])
    lines = [f"# {title}", ""]
    for row in rows:
        lines.extend(
            (
                f"## 第 {row['chapterNumber']} 章 · {row['title']}",
                "",
                str(row["content"]).strip(),
                "",
            )
        )
    suffix = f"-第{rows[0]['chapterNumber']}章" if chapter_id else "-全书"
    return ExportDocument(
        file_name=f"{_safe_export_name(title)}{suffix}.md",
        content="\n".join(lines).rstrip().encode("utf-8") + b"\n",
    )


def create_backup() -> tuple[str, bytes]:
    if not _maintenance_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="另一个备份或恢复操作正在进行")
    try:
        _ensure_no_active_tasks()
        settings = get_settings()
        temp_root = settings.data_dir / "temp"
        temp_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="backup-", dir=temp_root) as directory:
            snapshot_path = Path(directory) / "database.sqlite3"
            _sqlite_backup(get_database_path(), snapshot_path)
            details = _inspect_database(snapshot_path)
            database_bytes = snapshot_path.read_bytes()
            manifest = {
                "format": BACKUP_FORMAT,
                "formatVersion": BACKUP_VERSION,
                "createdAt": datetime.now(UTC).isoformat(),
                "schemaVersion": details["schemaVersion"],
                "databaseSha256": hashlib.sha256(database_bytes).hexdigest(),
                "projectCount": details["projectCount"],
                "chapterCount": details["chapterCount"],
                "skillCount": details["skillCount"],
                "containsCredentials": False,
            }
            output = io.BytesIO()
            with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
                archive.writestr("database.sqlite3", database_bytes)
            timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            return f"novel-agent-backup-{timestamp}.novelbackup", output.getvalue()
    finally:
        _maintenance_lock.release()


def restore_backup(payload: bytes) -> RestoreResult:
    if not payload or len(payload) > MAX_BACKUP_BYTES:
        raise HTTPException(status_code=413, detail="备份文件为空或超过 256 MiB")
    if not _maintenance_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="另一个备份或恢复操作正在进行")
    try:
        _ensure_no_active_tasks()
        settings = get_settings()
        temp_root = settings.data_dir / "temp"
        temp_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="restore-", dir=temp_root) as directory:
            restored_path = Path(directory) / "restored.sqlite3"
            _extract_and_validate(payload, restored_path)
            migrate_database(restored_path)
            _inspect_database(restored_path)
            safety_backup = _create_restore_safety_backup()
            try:
                _replace_database(restored_path, get_database_path())
                final_details = _inspect_database(get_database_path())
            except Exception:
                _replace_database(safety_backup, get_database_path(), preserve_source=True)
                raise
        return RestoreResult(
            schema_version=int(final_details["schemaVersion"]),
            project_count=int(final_details["projectCount"]),
            chapter_count=int(final_details["chapterCount"]),
            skill_count=int(final_details["skillCount"]),
            safety_backup_name=safety_backup.name,
        )
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"备份恢复失败：{error}") from error
    finally:
        _maintenance_lock.release()


def _export_chapters(
    connection: sqlite3.Connection,
    project_id: str,
    chapter_id: str | None,
    include_drafts: bool,
) -> list[sqlite3.Row]:
    revision_expression = (
        "COALESCE(chapters.approvedRevisionId, chapters.currentRevisionId)"
        if include_drafts
        else "chapters.approvedRevisionId"
    )
    conditions = ["chapters.projectId = ?", "chapters.deletedAt IS NULL"]
    params: list[object] = [project_id]
    if chapter_id:
        conditions.append("chapters.localId = ?")
        params.append(chapter_id)
    return connection.execute(
        f"""SELECT chapters.localId, chapters.chapterNumber, chapters.title, revisions.content
        FROM chapters JOIN chapter_revisions AS revisions
          ON revisions.localId = {revision_expression}
        WHERE {" AND ".join(conditions)} AND revisions.deletedAt IS NULL
        ORDER BY chapters.chapterNumber, chapters.localId""",
        tuple(params),
    ).fetchall()


def _extract_and_validate(payload: bytes, destination: Path) -> dict[str, object]:
    try:
        with zipfile.ZipFile(io.BytesIO(payload), "r") as archive:
            names = set(archive.namelist())
            if names != {"manifest.json", "database.sqlite3"}:
                raise ValueError("备份包文件结构不受支持")
            manifest = json.loads(archive.read("manifest.json"))
            database_bytes = archive.read("database.sqlite3")
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, ValueError) as error:
        raise HTTPException(status_code=422, detail=f"备份包无效：{error}") from error
    if manifest.get("format") != BACKUP_FORMAT or manifest.get("formatVersion") != BACKUP_VERSION:
        raise HTTPException(status_code=422, detail="备份格式或版本不受支持")
    if manifest.get("containsCredentials") is not False:
        raise HTTPException(status_code=422, detail="拒绝恢复声明包含凭据的备份")
    actual_hash = hashlib.sha256(database_bytes).hexdigest()
    if actual_hash != manifest.get("databaseSha256"):
        raise HTTPException(status_code=422, detail="备份数据库校验和不匹配")
    destination.write_bytes(database_bytes)
    details = _inspect_database(destination)
    if int(details["schemaVersion"]) > LATEST_SCHEMA_VERSION:
        raise HTTPException(status_code=422, detail="备份来自更高版本应用，当前版本无法恢复")
    return manifest


def _inspect_database(database_path: Path) -> dict[str, int | str]:
    with closing(sqlite3.connect(database_path)) as connection:
        connection.row_factory = sqlite3.Row
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("数据库完整性检查失败")
        connection.execute("PRAGMA foreign_keys = ON")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("数据库存在外键异常")
        schema_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        required = {"projects", "chapters", "chapter_revisions", "skills", "model_configs"}
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not required.issubset(tables):
            raise ValueError("数据库缺少核心数据表")
        return {
            "schemaVersion": schema_version,
            "projectCount": int(connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0]),
            "chapterCount": int(connection.execute("SELECT COUNT(*) FROM chapters").fetchone()[0]),
            "skillCount": int(connection.execute("SELECT COUNT(*) FROM skills").fetchone()[0]),
        }


def _sqlite_backup(source: Path, destination: Path) -> None:
    with closing(sqlite3.connect(source, timeout=10)) as source_connection:
        with closing(sqlite3.connect(destination)) as destination_connection:
            source_connection.backup(destination_connection)


def _create_restore_safety_backup() -> Path:
    settings = get_settings()
    backup_dir = settings.data_dir / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = backup_dir / f"pre-restore-{timestamp}.sqlite3"
    _sqlite_backup(get_database_path(), path)
    return path


def _replace_database(source: Path, destination: Path, *, preserve_source: bool = False) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        with closing(sqlite3.connect(destination, timeout=10)) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{destination}{suffix}")
        if sidecar.exists():
            sidecar.unlink()
    if preserve_source:
        temporary = destination.with_suffix(".restore-copy.sqlite3")
        shutil.copy2(source, temporary)
        os.replace(temporary, destination)
    else:
        os.replace(source, destination)


def _ensure_no_active_tasks() -> None:
    with get_connection() as connection:
        placeholders = ", ".join("?" for _ in ACTIVE_JOB_STATUSES)
        active_generation = connection.execute(
            f"SELECT 1 FROM generation_jobs WHERE status IN ({placeholders}) AND deletedAt IS NULL LIMIT 1",
            ACTIVE_JOB_STATUSES,
        ).fetchone()
        active_batch = connection.execute(
            "SELECT 1 FROM chapter_batch_jobs WHERE status = 'running' AND deletedAt IS NULL LIMIT 1"
        ).fetchone()
    if active_generation or active_batch:
        raise HTTPException(status_code=409, detail="生成任务运行期间不能备份或恢复，请先等待或取消任务")


def _safe_export_name(value: str) -> str:
    invalid = '<>:"/\\|?*＜＞：＂／＼｜？＊'
    cleaned = "".join("_" if character in invalid or ord(character) < 32 else character for character in value)
    return cleaned.strip(" .")[:100] or "未命名项目"
