from __future__ import annotations

import time
from collections.abc import Callable

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = structlog.get_logger()


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)
        logger.info(
            "http.request",
            method=request.method,
            path=str(request.url.path),
            status_code=response.status_code,
            elapsed_ms=elapsed_ms,
        )
        return response
