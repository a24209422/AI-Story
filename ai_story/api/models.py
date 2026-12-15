"""資料表（規格第 2 節）。"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def newId() -> str:
  # 對外 id 用 UUID，不用流水號，避免被逐號猜到別人的作品
  return str(uuid4())


def utcNow() -> datetime:
  # SQLite 不存時區，統一存不帶時區的 UTC，比較時才不會混到帶時區的值
  return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
  pass


class User(Base):
  __tablename__ = "users"
  id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
  name: Mapped[str] = mapped_column(String(100))
  token_hash: Mapped[str] = mapped_column(String(64), unique=True)
  created_at: Mapped[datetime] = mapped_column(DateTime, default=utcNow)


class Work(Base):
  __tablename__ = "works"
  id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
  owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
  title: Mapped[str] = mapped_column(String(100))
  world: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
  next_decision_id: Mapped[int] = mapped_column(Integer, default=1)
  created_at: Mapped[datetime] = mapped_column(DateTime, default=utcNow)
  updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcNow)


class Decision(Base):
  __tablename__ = "decisions"
  __table_args__ = (
    UniqueConstraint("work_id", "code"),
    UniqueConstraint("work_id", "idempotency_key"),
  )
  id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
  work_id: Mapped[str] = mapped_column(ForeignKey("works.id"), index=True)
  number: Mapped[int] = mapped_column(Integer)
  code: Mapped[str] = mapped_column(String(20))
  text: Mapped[str] = mapped_column(Text)
  date: Mapped[str] = mapped_column(String(10))
  accepts: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
  idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
  request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
  created_at: Mapped[datetime] = mapped_column(DateTime, default=utcNow)


class Volume(Base):
  __tablename__ = "volumes"
  __table_args__ = (UniqueConstraint("work_id", "number"),)
  id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
  work_id: Mapped[str] = mapped_column(ForeignKey("works.id"), index=True)
  number: Mapped[int] = mapped_column(Integer)
  plan: Mapped[dict[str, Any]] = mapped_column(JSON)
  version: Mapped[int] = mapped_column(Integer, default=1)
  created_at: Mapped[datetime] = mapped_column(DateTime, default=utcNow)
  updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcNow)


class LintRun(Base):
  __tablename__ = "lint_runs"
  id: Mapped[str] = mapped_column(String(36), primary_key=True, default=newId)
  volume_id: Mapped[str] = mapped_column(ForeignKey("volumes.id"), index=True)
  volume_version: Mapped[int] = mapped_column(Integer)
  gate: Mapped[bool] = mapped_column(Boolean)
  errors: Mapped[int] = mapped_column(Integer)
  warnings: Mapped[int] = mapped_column(Integer)
  accepted: Mapped[int] = mapped_column(Integer)
  result: Mapped[dict[str, Any]] = mapped_column(JSON)
  created_at: Mapped[datetime] = mapped_column(DateTime, default=utcNow)
