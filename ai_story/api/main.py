"""建立 FastAPI app。啟動：uvicorn ai_story.api.main:createApp --factory"""
from __future__ import annotations

from fastapi import FastAPI

from .db import createSessionFactory, defaultDatabaseUrl
from .errors import installErrorHandlers
from .middleware import installMiddleware
from .routers import decisions, volumes, works


def createApp(databaseUrl: str | None = None) -> FastAPI:
  # 用 factory 而不是模組層級的 app：import 時不建資料庫，測試才能各用各的暫存資料庫
  app = FastAPI(title="ai-story 結構檔檢查 API")
  app.state.sessionFactory = createSessionFactory(databaseUrl or defaultDatabaseUrl())
  installErrorHandlers(app)
  installMiddleware(app)
  app.include_router(works.router)
  app.include_router(decisions.router)
  app.include_router(volumes.router)
  return app
