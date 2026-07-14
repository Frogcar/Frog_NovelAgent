from fastapi import APIRouter, HTTPException, Query

from backend.app.services.context_compiler import compile_project_context

router = APIRouter(prefix="/api/v1", tags=["context"])


@router.post("/projects/{project_id}/context-preview")
def preview_context(project_id: str, token_budget: int = Query(default=2_000, ge=100, le=20_000)) -> dict[str, object]:
    try:
        compiled = compile_project_context(project_id, token_budget)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="项目不存在或已归档") from error
    return {
        "text": compiled.text,
        "included": compiled.included,
        "omitted": compiled.omitted,
        "estimatedTokens": compiled.estimated_tokens,
        "wasTruncated": compiled.was_truncated,
    }
