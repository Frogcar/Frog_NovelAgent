import hmac
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from backend.app.core.config import Settings


class LocalApiSecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, settings: Settings) -> None:
        super().__init__(app)
        self._auth_token = settings.auth_token

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id

        if _is_protected_path(request.url.path):
            error_response = self._authorize(request, request_id)
            if error_response is not None:
                return error_response

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    def _authorize(self, request: Request, request_id: str) -> JSONResponse | None:
        if not self._auth_token:
            return _error_response(
                status_code=503,
                code="backend_not_configured",
                message="本地后端缺少启动令牌，业务接口已停止服务。",
                request_id=request_id,
            )

        authorization = request.headers.get("Authorization", "")
        scheme, _, provided_token = authorization.partition(" ")
        token_matches = scheme.lower() == "bearer" and hmac.compare_digest(provided_token, self._auth_token)
        if token_matches:
            return None

        return _error_response(
            status_code=401,
            code="unauthorized",
            message="本地 API 启动令牌无效。",
            request_id=request_id,
        )


def _is_protected_path(path: str) -> bool:
    return path.startswith("/api/") or path.startswith("/internal/")


def _error_response(status_code: int, code: str, message: str, request_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "code": code,
            "message": message,
            "details": None,
            "requestId": request_id,
        },
        headers={"X-Request-ID": request_id},
    )
