"""建立 FastAPI app。啟動：uvicorn ai_story.api.main:createApp --factory"""
from __future__ import annotations

import logging

from fastapi import FastAPI

from .db import createSessionFactory, defaultDatabaseUrl
from .errors import installErrorHandlers
from .middleware import installMiddleware
from .routers import decisions, volumes, works


def configureLogging() -> None:
  logger = logging.getLogger("ai_story.api")
  # Python 預設只印 WARNING 以上；請求日誌是 INFO，不設 handler 跑起來的伺服器會看不到
  if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
  logger.setLevel(logging.INFO)


def createApp(databaseUrl: str | None = None) -> FastAPI:
  # 用 factory 而不是模組層級的 app：import 時不建資料庫，測試才能各用各的暫存資料庫
  configureLogging()
  app = FastAPI(title="ai-story 結構檔檢查 API")
  app.state.sessionFactory = createSessionFactory(databaseUrl or defaultDatabaseUrl())
  installErrorHandlers(app)
  installMiddleware(app)
  app.include_router(works.router)
  app.include_router(decisions.router)
  app.include_router(volumes.router)
  return app
