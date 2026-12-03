from time import perf_counter
from uuid import uuid4

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from structlog.contextvars import bind_contextvars, clear_contextvars

from app.logging_config import is_safe_identifier

logger = structlog.get_logger("netpulse.http")


class RequestTracingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        clear_contextvars()
        supplied_id = Headers(scope=scope).get("x-request-id", "")
        request_id = supplied_id if is_safe_identifier(supplied_id) else uuid4().hex
        bind_contextvars(request_id=request_id)
        started_at = perf_counter()
        status_code = 500

        async def send_traced(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_traced)
        except Exception:
            logger.exception("request_failed")
            raise
        finally:
            try:
                route = scope.get("route")
                logger.info(
                    "request_completed",
                    method=scope["method"],
                    path=getattr(route, "path", None) or scope["path"],
                    status_code=status_code,
                    duration_ms=round((perf_counter() - started_at) * 1000, 3),
                )
            finally:
                clear_contextvars()
