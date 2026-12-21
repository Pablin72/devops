"""FastAPI application factory exposing exclusively POST /DevOps."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import ValidationError

from devops_service.config import Settings
from devops_service.logging_config import configure_logging
from devops_service.schemas import DevOpsRequest, DevOpsResponse
from devops_service.security import (
    API_KEY_HEADER,
    JWT_HEADER,
    AuthenticationError,
    create_jwt,
    verify_api_key,
    verify_jwt,
    verify_origin_header,
)
from devops_service.token_store import TokenReplayStore, build_token_store

DEVOPS_PATH = "/DevOps"
ERROR_BODY = "ERROR"

logger = logging.getLogger("devops_service")


def _error_response(status_code: int) -> PlainTextResponse:
    return PlainTextResponse(content=ERROR_BODY, status_code=status_code)


def create_app(
    settings: Settings | None = None,
    token_store: TokenReplayStore | None = None,
) -> FastAPI:
    """Create the configured FastAPI app with /DevOps as the sole HTTP endpoint."""
    runtime_settings = settings if settings is not None else Settings()
    configure_logging(runtime_settings.log_level)
    replay_store = token_store if token_store is not None else build_token_store(runtime_settings)

    app = FastAPI(
        title="DevOps Service",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )

    @app.middleware("http")
    async def enforce_single_endpoint_and_log(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        started = time.perf_counter()

        if request.url.path != DEVOPS_PATH:
            response: Response = _error_response(404)
        elif request.method != "POST":
            response = _error_response(405)
        else:
            response = await call_next(request)

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "http_request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    @app.post(DEVOPS_PATH, response_model=DevOpsResponse)
    async def devops_endpoint(request: Request) -> Response:
        origin_header = runtime_settings.origin_verify_header.strip()
        if origin_header:
            try:
                verify_origin_header(request.headers.get(origin_header), runtime_settings)
            except AuthenticationError:
                return _error_response(403)

        try:
            verify_api_key(request.headers.get(API_KEY_HEADER), runtime_settings)
            verified_jwt = verify_jwt(request.headers.get(JWT_HEADER), runtime_settings)
        except AuthenticationError:
            return _error_response(401)

        try:
            raw_body = await request.json()
            payload = DevOpsRequest.model_validate(raw_body)
        except (ValueError, ValidationError):
            return _error_response(400)

        claimed = await replay_store.claim_jti(verified_jwt.jti, verified_jwt.expires_at)
        if not claimed:
            return _error_response(409)

        result = DevOpsResponse(message=f"Hello {payload.to} your message will be sent")
        headers: dict[str, str] = {}
        if runtime_settings.rotate_jwt_header:
            headers[JWT_HEADER] = create_jwt(runtime_settings)

        return JSONResponse(content=result.model_dump(), status_code=200, headers=headers)

    return app
