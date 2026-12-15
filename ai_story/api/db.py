"""資料庫連線與 session。"""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .models import Base


def defaultDatabaseUrl() -> str:
  path = os.environ.get("AI_STORY_DB", "ai_story.db")
  return f"sqlite:///{Path(path).as_posix()}"


def createSessionFactory(databaseUrl: str) -> sessionmaker[Session]:
  # FastAPI 會在不同執行緒處理同一個連線池的連線，SQLite 預設不允許
  connectArgs = {"check_same_thread": False} if databaseUrl.startswith("sqlite") else {}
  # 資料庫例外會寫進日誌，hide_parameters 讓 SQL 參數（作者原話、稿件）不跟著印出來
  engine = create_engine(databaseUrl, connect_args=connectArgs, hide_parameters=True)
  Base.metadata.create_all(engine)
  return sessionmaker(engine, expire_on_commit=False)


def getSession(request: Request) -> Iterator[Session]:
  with request.app.state.sessionFactory() as session:
    yield session
