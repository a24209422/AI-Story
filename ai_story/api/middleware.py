"""請求編號、請求日誌、上傳大小限制。"""
from __future__ import annotations

import json
import logging
import time
from uuid import uuid4

from fastapi import FastAPI
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("ai_story.api")

MAX_BODY_BYTES = 1_048_576


class RequestMiddleware:
  def __init__(self, app: ASGIApp) -> None:
    self.app = app

  async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
    if scope["type"] != "http":
      await self.app(scope, receive, send)
      return
    requestId = uuid4().hex
    state = scope.setdefault("state", {})
    state["requestId"] = requestId
    started = time.perf_counter()
    status = 500

    async def sendWithId(message: Message) -> None:
      nonlocal status
      if message["type"] == "http.response.start":
        status = message["status"]
        message.setdefault("headers", [])
        message["headers"] = list(message["headers"]) + [(b"x-request-id", requestId.encode())]
      await send(message)

    try:
      body = await self.readBody(scope, receive)
      if body is None:
        await self.sendTooLarge(sendWithId)
        return

      async def replay() -> Message:
        return {"type": "http.request", "body": body, "more_body": False}

      await self.app(scope, replay, sendWithId)
    finally:
      # 只記中繼資料：不記本文（稿件、作者原話）也不記 Authorization 標頭
      durationMs = round((time.perf_counter() - started) * 1000)
      userId = state.get("userId", "-")
      logger.info("%s %s %s %s %s %s", requestId, scope["method"], scope["path"], status, userId, durationMs)

  async def readBody(self, scope: Scope, receive: Receive) -> bytes | None:
    for name, value in scope.get("headers", []):
      if name == b"content-length" and value.isdigit() and int(value) > MAX_BODY_BYTES:
        return None
    # 沒有 Content-Length（分段傳送）時，邊讀邊數，超過上限就不再讀
    chunks = []
    size = 0
    while True:
      message = await receive()
      if message["type"] == "http.disconnect":
        break
      chunk = message.get("body", b"")
      size += len(chunk)
      if size > MAX_BODY_BYTES:
        return None
      chunks.append(chunk)
      if not message.get("more_body", False):
        break
    return b"".join(chunks)

  async def sendTooLarge(self, send: Send) -> None:
    content = json.dumps(
      {"error": {"code": "payload_too_large", "message": "請求超過 1 MB", "details": []}}, ensure_ascii=False,
    ).encode("utf-8")
    await send({"type": "http.response.start", "status": 413, "headers": [
      (b"content-type", b"application/json"), (b"content-length", str(len(content)).encode()),
    ]})
    await send({"type": "http.response.body", "body": content})


def installMiddleware(app: FastAPI) -> None:
  app.add_middleware(RequestMiddleware)
