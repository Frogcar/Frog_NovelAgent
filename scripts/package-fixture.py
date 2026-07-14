import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from backend.app.db.schema import initialize_database
from backend.app.schemas.project import ProjectCreate
from backend.app.services import project_service


def seed(data_dir: Path) -> None:
    os.environ["NOVEL_AGENT_DATA_DIR"] = str(data_dir)
    get_settings.cache_clear()
    initialize_database()
    if not project_service.list_projects():
        project_service.create_project(ProjectCreate(title="安装包升级保留测试"))
    database_path = data_dir / "noval_agent.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA user_version = 8")
        connection.commit()


def inspect(data_dir: Path) -> None:
    database_path = data_dir / "noval_agent.sqlite3"
    with sqlite3.connect(database_path) as connection:
        version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        projects = int(connection.execute("SELECT COUNT(*) FROM projects WHERE deletedAt IS NULL").fetchone()[0])
        foreign_keys = len(connection.execute("PRAGMA foreign_key_check").fetchall())
    print(f"version={version} integrity={integrity} projects={projects} foreignKeys={foreign_keys}")
    if version != 9 or integrity != "ok" or projects != 1 or foreign_keys != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"seed", "inspect"}:
        raise SystemExit("Usage: package-fixture.py <seed|inspect> <data-dir>")
    action, directory = sys.argv[1], Path(sys.argv[2]).resolve()
    seed(directory) if action == "seed" else inspect(directory)
