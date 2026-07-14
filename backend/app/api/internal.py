from fastapi import APIRouter, BackgroundTasks

from backend.app.core.runtime import request_shutdown

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post("/shutdown", status_code=202)
def shutdown_sidecar(background_tasks: BackgroundTasks) -> dict[str, str]:
    background_tasks.add_task(request_shutdown)
    return {"status": "shutting_down"}
