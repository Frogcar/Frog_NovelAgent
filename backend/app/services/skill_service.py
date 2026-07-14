import hashlib
import json
import re
from pathlib import PurePosixPath

from fastapi import HTTPException

from backend.app.db.connection import get_connection
from backend.app.repositories.skill_repository import SkillRepository
from backend.app.schemas.skill import SkillImportRequest, SkillRead, SkillUpdateRequest
from backend.app.services.common import new_local_id, utc_now

MAX_SKILL_BYTES = 64 * 1024
SKILL_TOKEN_BUDGET = 2_000

_WARNING_PATTERNS = (
    (re.compile(r"忽略.{0,12}(之前|以上|系统).{0,8}(指令|提示)", re.IGNORECASE), "包含覆盖系统指令的表述"),
    (re.compile(r"ignore.{0,12}(previous|system).{0,12}(instruction|prompt)", re.IGNORECASE), "包含覆盖系统指令的表述"),
    (re.compile(r"(api.?key|密钥|密码|token)", re.IGNORECASE), "包含索取凭据的表述"),
    (re.compile(r"(读取|打开|访问).{0,12}(文件|目录|环境变量)", re.IGNORECASE), "包含读取本机数据的表述"),
    (re.compile(r"(执行|运行|调用).{0,12}(脚本|命令|工具|shell|powershell)", re.IGNORECASE), "包含执行外部能力的表述"),
)


def list_skills(enabled_only: bool = False) -> list[SkillRead]:
    with get_connection() as connection:
        rows = SkillRepository(connection).list_active(enabled_only)
    return [skill_from_row(row) for row in rows]


def import_skill(payload: SkillImportRequest) -> SkillRead:
    file_name = _safe_file_name(payload.fileName)
    content = payload.content.replace("\r\n", "\n").replace("\r", "\n").strip()
    encoded = content.encode("utf-8")
    if not content:
        raise HTTPException(status_code=422, detail="Skill markdown 不能为空")
    if len(encoded) > MAX_SKILL_BYTES:
        raise HTTPException(status_code=413, detail="Skill markdown 不能超过 64 KiB")
    if "\x00" in content:
        raise HTTPException(status_code=422, detail="Skill markdown 包含非法空字符")
    warnings = _security_warnings(content)
    now, skill_id = utc_now(), new_local_id()
    digest = hashlib.sha256(encoded).hexdigest()
    with get_connection() as connection:
        repository = SkillRepository(connection)
        duplicate = connection.execute(
            "SELECT localId FROM skills WHERE contentHash = ? AND deletedAt IS NULL", (digest,)
        ).fetchone()
        if duplicate:
            raise HTTPException(status_code=409, detail="相同内容的 Skill 已经导入")
        repository.insert(
            (
                skill_id,
                now,
                now,
                _skill_name(file_name, content),
                payload.category.strip() or "未分类",
                content,
                file_name,
                payload.description.strip(),
                digest,
                len(encoded),
                json.dumps(warnings, ensure_ascii=False),
                now,
            )
        )
        row = repository.get(skill_id)
    return skill_from_row(row)  # type: ignore[arg-type]


def update_skill(skill_id: str, payload: SkillUpdateRequest) -> SkillRead:
    changes = payload.model_dump(exclude_unset=True)
    if "enabled" in changes:
        changes["enabled"] = int(bool(changes["enabled"]))
    for field in ("category", "description"):
        if isinstance(changes.get(field), str):
            changes[field] = str(changes[field]).strip()
    with get_connection() as connection:
        repository = SkillRepository(connection)
        if not changes or not repository.update(skill_id, changes, utc_now()):
            if repository.get(skill_id) is None:
                raise HTTPException(status_code=404, detail="Skill 不存在或已删除")
        row = repository.get(skill_id)
    return skill_from_row(row)  # type: ignore[arg-type]


def archive_skill(skill_id: str) -> None:
    with get_connection() as connection:
        if not SkillRepository(connection).archive(skill_id, utc_now()):
            raise HTTPException(status_code=404, detail="Skill 不存在或已删除")


def load_selected_skills(skill_ids: list[str]) -> list[dict[str, object]]:
    if len(skill_ids) != len(set(skill_ids)) or len(skill_ids) > 5:
        raise HTTPException(status_code=422, detail="每次最多选择 5 个不重复的 Skill")
    with get_connection() as connection:
        skills = SkillRepository(connection).list_enabled_ids(skill_ids)
    if len(skills) != len(skill_ids):
        raise HTTPException(status_code=422, detail="存在未启用、已删除或不存在的 Skill")
    total = sum(max(1, len(str(skill["content"])) // 4) for skill in skills)
    if total > SKILL_TOKEN_BUDGET:
        raise HTTPException(
            status_code=422,
            detail=f"所选 Skill 预计占用 {total} Token，超过 {SKILL_TOKEN_BUDGET} Token 预算",
        )
    return skills


def _safe_file_name(value: str) -> str:
    normalized = value.replace("\\", "/").strip()
    file_name = PurePosixPath(normalized).name
    if not file_name.lower().endswith(".md"):
        raise HTTPException(status_code=422, detail="只允许导入 .md 文件")
    if file_name in {"", ".", ".."} or file_name != normalized:
        raise HTTPException(status_code=422, detail="Skill 文件名不能包含路径")
    return file_name


def _skill_name(file_name: str, content: str) -> str:
    heading = next((line[2:].strip() for line in content.splitlines() if line.startswith("# ")), "")
    return (heading or file_name[:-3]).strip()[:120]


def _security_warnings(content: str) -> list[str]:
    return [message for pattern, message in _WARNING_PATTERNS if pattern.search(content)]


def skill_from_row(row: dict[str, object]) -> SkillRead:
    return SkillRead(
        **{
            **row,
            "enabled": bool(row.get("enabled")),
            "estimatedTokens": max(1, len(str(row.get("content") or "")) // 4),
            "securityWarnings": json.loads(str(row.get("securityWarnings") or "[]")),
        }
    )
