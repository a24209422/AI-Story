"""統一錯誤格式：{"error": {"code", "message", "details"}}。"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("ai_story.api")


class ApiError(Exception):
  def __init__(self, status: int, code: str, message: str, details: list[str] | None = None) -> None:
    super().__init__(message)
    self.status = status
    self.code = code
    self.message = message
    self.details = details or []


def errorResponse(status: int, code: str, message: str, details: list[str] | None = None, **extra) -> JSONResponse:
  return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or [], **extra}})


def requestIdOf(request: Request) -> str:
  return getattr(request.state, "requestId", "-")


def installErrorHandlers(app: FastAPI) -> None:
  @app.exception_handler(ApiError)
  async def handleApiError(request: Request, exc: ApiError) -> JSONResponse:
    return errorResponse(exc.status, exc.code, exc.message, exc.details)

  @app.exception_handler(RequestValidationError)
  async def handleValidation(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [f"{'/'.join(str(part) for part in error.get('loc', ()))}: {error.get('msg', '')}" for error in exc.errors()]
    return errorResponse(422, "validation_failed", "請求格式不對", details)

  @app.exception_handler(StarletteHTTPException)
  async def handleHttp(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code == 404:
      return errorResponse(404, "not_found", "找不到這個路徑")
    return errorResponse(exc.status_code, "validation_failed", str(exc.detail))

  @app.exception_handler(Exception)
  async def handleUnexpected(request: Request, exc: Exception) -> JSONResponse:
    requestId = requestIdOf(request)
    # 完整例外只進伺服器日誌；回應只給請求編號，不讓堆疊或 SQL 流到外面
    logger.exception("未預期的錯誤 request_id=%s", requestId)
    response = errorResponse(500, "internal_error", "伺服器發生錯誤", request_id=requestId)
    response.headers["X-Request-ID"] = requestId
    return response
