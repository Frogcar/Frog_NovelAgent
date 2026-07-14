from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response

from backend.app.services import diagnostic_service, portability_service

router = APIRouter(prefix="/api/v1", tags=["portability"])


@router.get("/projects/{project_id}/export/markdown")
def export_markdown(
    project_id: str,
    chapterId: str | None = None,
    includeDrafts: bool = Query(default=False),
) -> Response:
    document = portability_service.export_markdown(
        project_id,
        chapter_id=chapterId,
        include_drafts=includeDrafts,
    )
    return Response(
        content=document.content,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(document.file_name)}",
            "X-Export-Filename": quote(document.file_name),
        },
    )


@router.get("/maintenance/backup")
def create_backup() -> Response:
    file_name, content = portability_service.create_backup()
    return Response(
        content=content,
        media_type="application/vnd.novel-agent.backup",
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"',
            "X-Export-Filename": file_name,
        },
    )


@router.get("/maintenance/diagnostics")
def create_diagnostics() -> Response:
    file_name, content = diagnostic_service.create_diagnostic_bundle()
    return Response(
        content=content,
        media_type="application/vnd.novel-agent.diagnostic",
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"',
            "X-Export-Filename": file_name,
        },
    )


@router.post("/maintenance/restore")
async def restore_backup(request: Request) -> dict[str, object]:
    content_length = int(request.headers.get("content-length") or 0)
    if content_length > portability_service.MAX_BACKUP_BYTES:
        raise HTTPException(status_code=413, detail="备份文件超过 256 MiB")
    result = portability_service.restore_backup(await request.body())
    return {
        "schemaVersion": result.schema_version,
        "projectCount": result.project_count,
        "chapterCount": result.chapter_count,
        "skillCount": result.skill_count,
        "safetyBackupName": result.safety_backup_name,
        "restartRequired": True,
    }
