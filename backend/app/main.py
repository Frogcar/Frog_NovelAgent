from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.chapter_batches import router as chapter_batches_router
from backend.app.api.conversations import router as conversations_router
from backend.app.api.extractions import router as extractions_router
from backend.app.api.internal import router as internal_router
from backend.app.api.memory import router as memory_router
from backend.app.api.model_configs import router as model_configs_router
from backend.app.api.planning import router as planning_router
from backend.app.api.portability import router as portability_router
from backend.app.api.project_skills import router as project_skills_router
from backend.app.api.projects import router as projects_router
from backend.app.api.skills import router as skills_router
from backend.app.api.stage_backgrounds import router as stage_backgrounds_router
from backend.app.api.stage_planning import router as stage_planning_router
from backend.app.api.stages import router as stages_router
from backend.app.api.writing import router as writing_router
from backend.app.core.config import Settings, get_settings
from backend.app.db.schema import initialize_database
from backend.app.security.local_auth import LocalApiSecurityMiddleware
from backend.app.services.chapter_batch_service import recover_interrupted_batches
from backend.app.services.generation_service import recover_interrupted_jobs


def create_app(settings: Settings | None = None) -> FastAPI:
    runtime_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        initialize_database()
        recover_interrupted_jobs()
        recover_interrupted_batches()
        yield

    application = FastAPI(
        title=runtime_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    application.add_middleware(LocalApiSecurityMiddleware, settings=runtime_settings)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[runtime_settings.renderer_origin],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["Content-Disposition", "X-Export-Filename"],
    )
    application.include_router(projects_router)
    application.include_router(project_skills_router)
    application.include_router(stages_router)
    application.include_router(stage_backgrounds_router)
    application.include_router(stage_planning_router)
    application.include_router(model_configs_router)
    application.include_router(conversations_router)
    application.include_router(chapter_batches_router)
    application.include_router(extractions_router)
    application.include_router(memory_router)
    application.include_router(planning_router)
    application.include_router(portability_router)
    application.include_router(writing_router)
    application.include_router(skills_router)
    application.include_router(internal_router)

    @application.get("/health")
    def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "service": runtime_settings.service_name,
            "apiVersion": runtime_settings.api_version,
            "instanceId": runtime_settings.instance_id,
            "time": datetime.now(UTC).isoformat(),
        }

    return application


app = create_app()
