"""Enforce an HTTP request body limit before routing."""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

MAX_REQUEST_BYTES = 256 * 1024


class RequestSizeLimitMiddleware:
    """Pure ASGI middleware that buffers only permitted request bodies."""

    def __init__(self, app, max_bytes: int = MAX_REQUEST_BYTES):
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")

        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        declared_length = headers.get("content-length")

        if declared_length is not None:
            try:
                length = int(declared_length)
                if length < 0:
                    raise ValueError
            except ValueError:
                await self._reject(
                    scope,
                    receive,
                    send,
                    400,
                    "Invalid Content-Length",
                )
                return

            if length > self.max_bytes:
                await self._reject(
                    scope,
                    receive,
                    send,
                    413,
                    "Request body too large",
                )
                return

        # Read the body before invoking the downstream application.
        # This prevents an oversized body from triggering a late 413
        # after a response has already started.
        body = bytearray()

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                return

            if message["type"] != "http.request":
                continue

            chunk = message.get("body", b"")

            if len(body) + len(chunk) > self.max_bytes:
                await self._reject(
                    scope,
                    receive,
                    send,
                    413,
                    "Request body too large",
                )
                return

            body.extend(chunk)

            if not message.get("more_body", False):
                break

        buffered_body = bytes(body)
        replayed = False

        async def replay_receive():
            nonlocal replayed

            if not replayed:
                replayed = True
                return {
                    "type": "http.request",
                    "body": buffered_body,
                    "more_body": False,
                }

            # Preserve downstream disconnect monitoring.
            return await receive()

        await self.app(scope, replay_receive, send)

    @staticmethod
    async def _reject(scope, receive, send, status, detail):
        response = JSONResponse(
            {"detail": detail},
            status_code=status,
        )
        await response(scope, receive, send)
