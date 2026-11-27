"""Response hardening: security headers and safe errors (pure ASGI)."""

import json
import logging
import uuid

from starlette.datastructures import MutableHeaders

logger = logging.getLogger("tokenwise.errors")

BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
HSTS = "max-age=31536000; includeSubDomains"
# Personal data must never be stored by browsers or shared caches.
NO_STORE_PREFIXES = ("/api/v1/me",)


class SecurityHeadersMiddleware:
    def __init__(self, app, hsts: bool = False):
        self.app = app
        self.hsts = hsts

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        no_store = scope["path"].startswith(NO_STORE_PREFIXES)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in BASE_HEADERS.items():
                    headers.setdefault(name, value)
                if self.hsts:
                    headers.setdefault("Strict-Transport-Security", HSTS)
                if no_store:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_with_headers)


class ErrorShieldMiddleware:
    """Turn unexpected exceptions into a generic JSON 500 with a reference id.

    Details go to the server log only. Placed inside the CORS middleware so the
    browser can read the error (the framework's own 500 bypasses CORS).
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def tracking_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception:
            reference = uuid.uuid4().hex[:12]
            logger.exception(
                "Unhandled error %s on %s %s", reference, scope["method"], scope["path"]
            )
            if started:
                raise  # too late to send a clean response
            body = json.dumps(
                {
                    "detail": {
                        "code": "INTERNAL_ERROR",
                        "message": f"Something went wrong on our side (ref {reference}). "
                        "Please try again.",
                    }
                }
            ).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
