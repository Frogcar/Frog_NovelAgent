import io
import json
import platform
import shutil
import sqlite3
import sys
import zipfile
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime

from backend.app.core.config import get_settings
from backend.app.db.connection import get_database_path

MAX_LOG_SCAN_BYTES = 256 * 1024
COUNT_TABLES = (
    "projects",
    "chapters",
    "conversations",
    "messages",
    "skills",
    "generation_jobs",
    "chapter_batch_jobs",
)


def create_diagnostic_bundle() -> tuple[str, bytes]:
    generated_at = datetime.now(UTC)
    report = {
        "format": "novel-agent-diagnostic",
        "formatVersion": 1,
        "generatedAt": generated_at.isoformat(),
        "containsCredentials": False,
        "containsProjectContent": False,
        "runtime": _runtime_report(),
        "storage": _storage_report(),
        "database": _database_report(),
        "logSummary": _log_summary(),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("report.json", json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))
        archive.writestr(
            "README.txt",
            "此诊断包不包含小说正文、项目标题、对话、Prompt、Skill 内容、API Key、认证令牌或本机绝对路径。\n"
            "它只包含运行环境、数据库完整性、记录数量和日志级别统计。\n",
        )
    file_name = f"novel-agent-diagnostic-{generated_at.strftime('%Y%m%dT%H%M%SZ')}.noveldiagnostic"
    return file_name, buffer.getvalue()


def _runtime_report() -> dict[str, object]:
    return {
        "appVersion": "0.1.0",
        "platform": platform.system(),
        "platformRelease": platform.release(),
        "architecture": platform.machine(),
        "pythonVersion": platform.python_version(),
        "packagedSidecar": bool(getattr(sys, "frozen", False)),
    }


def _storage_report() -> dict[str, object]:
    settings = get_settings()
    database_path = get_database_path()
    disk = shutil.disk_usage(settings.data_dir)
    return {
        "databaseExists": database_path.is_file(),
        "databaseSizeBytes": database_path.stat().st_size if database_path.is_file() else 0,
        "freeDiskBytes": disk.free,
        "backupCount": len(list((settings.data_dir / "backups").glob("*.sqlite3"))),
        "pathsIncluded": False,
    }


def _database_report() -> dict[str, object]:
    database_path = get_database_path()
    with closing(sqlite3.connect(database_path, timeout=5)) as connection:
        connection.execute("PRAGMA busy_timeout = 5000")
        schema_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        foreign_key_violations = len(connection.execute("PRAGMA foreign_key_check").fetchall())
        counts = {table: _count_rows(connection, table) for table in COUNT_TABLES}
        generation_statuses = _status_counts(connection, "generation_jobs")
        batch_statuses = _status_counts(connection, "chapter_batch_jobs")
    return {
        "schemaVersion": schema_version,
        "integrity": integrity,
        "foreignKeyViolationCount": foreign_key_violations,
        "recordCounts": counts,
        "generationJobStatuses": generation_statuses,
        "chapterBatchStatuses": batch_statuses,
    }


def _count_rows(connection: sqlite3.Connection, table: str) -> int:
    return int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])


def _status_counts(connection: sqlite3.Connection, table: str) -> dict[str, int]:
    return {
        str(status): int(count)
        for status, count in connection.execute(f'SELECT status, COUNT(*) FROM "{table}" GROUP BY status')
    }


def _log_summary() -> dict[str, object]:
    log_path = get_settings().log_dir / "sidecar.log"
    if not log_path.is_file():
        return {"available": False, "scannedBytes": 0, "lineCount": 0, "levels": {}}
    size = log_path.stat().st_size
    with log_path.open("rb") as handle:
        if size > MAX_LOG_SCAN_BYTES:
            handle.seek(size - MAX_LOG_SCAN_BYTES)
        text = handle.read(MAX_LOG_SCAN_BYTES).decode("utf-8", errors="replace")
    levels: Counter[str] = Counter()
    for line in text.splitlines():
        upper = line.upper()
        for level in ("ERROR", "WARNING", "INFO"):
            if level in upper:
                levels[level.lower()] += 1
                break
    return {
        "available": True,
        "scannedBytes": min(size, MAX_LOG_SCAN_BYTES),
        "lineCount": len(text.splitlines()),
        "levels": dict(levels),
        "rawLogIncluded": False,
    }
