"""請求與回應格式。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class WorkCreate(BaseModel):
  title: str = Field(min_length=1, max_length=100)
  world: dict[str, Any] = Field(default_factory=dict)

  @field_validator("title")
  @classmethod
  def titleNotBlank(cls, value: str) -> str:
    if not value.strip():
      raise ValueError("標題不能是空白")
    return value


class WorldUpdate(BaseModel):
  world: dict[str, Any]


class LastLint(BaseModel):
  id: str
  gate: bool
  errors: int
  warnings: int
  created_at: datetime
  stale: bool


class VolumeSummary(BaseModel):
  number: int
  version: int
  last_lint: LastLint | None


class WorkOut(BaseModel):
  id: str
  title: str
  world: dict[str, Any]
  created_at: datetime
  updated_at: datetime
  volumes: list[VolumeSummary]


class AcceptItem(BaseModel):
  code: str
  node: str


class DecisionCreate(BaseModel):
  text: str
  accepts: list[AcceptItem] = Field(default_factory=list)


class DecisionOut(BaseModel):
  id: str
  text: str
  date: str
  accepts: list[AcceptItem]


class VolumeOut(BaseModel):
  number: int
  version: int
  plan: dict[str, Any]
  updated_at: datetime


class LintRequest(BaseModel):
  gate: bool = False


class LintRunOut(BaseModel):
  id: str
  gate: bool
  volume_version: int
  created_at: datetime
  result: dict[str, Any]


class ApproveRequest(BaseModel):
  text: str


class CascadedNode(BaseModel):
  volume: int
  node: str


class ApproveOut(BaseModel):
  decision: DecisionOut
  node: dict[str, Any]
  cascaded: list[CascadedNode]
