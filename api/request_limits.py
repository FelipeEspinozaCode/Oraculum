"""Límites de tamaño para cuerpos HTTP aplicados antes del parseo."""

from __future__ import annotations

import json

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

_DETAIL = "Cuerpo de la solicitud demasiado grande."


class RequestBodyLimitMiddleware:
    """Rechaza cuerpos mayores que ``max_bytes`` antes de que los parsee FastAPI."""

    def __init__(self, app: ASGIApp, max_bytes: int):
        self.app = app
        self.max_bytes = max(0, int(max_bytes))

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        declared_length = headers.get("content-length")
        if declared_length is not None:
            try:
                declared = int(declared_length)
            except ValueError:
                await self._reject(send)
                return
            if declared < 0 or declared > self.max_bytes:
                await self._reject(send)
                return

        received = 0
        exceeded = False
        response_started = False
        rejection_started = False

        async def limited_receive() -> dict:
            nonlocal received, exceeded
            if exceeded:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"") or b""
                received += len(chunk)
                if received > self.max_bytes:
                    exceeded = True
                    return {
                        "type": "http.request",
                        "body": b"",
                        "more_body": False,
                    }
            return message

        async def limited_send(message: dict) -> None:
            nonlocal response_started, rejection_started
            if exceeded:
                if (
                    message["type"] == "http.response.start"
                    and not response_started
                    and not rejection_started
                ):
                    rejection_started = True
                    await self._reject(send)
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, limited_send)
        except Exception:
            if exceeded and not rejection_started and not response_started:
                await self._reject(send)
                return
            raise

        if exceeded and not rejection_started and not response_started:
            await self._reject(send)

    async def _reject(self, send: Send) -> None:
        body = json.dumps({"detail": _DETAIL}, ensure_ascii=False).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("latin-1")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
