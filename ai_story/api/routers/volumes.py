"""卷：上傳、讀取、lint 與查詢結果、同意節點。"""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Body, Depends, Path
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...loader import schemaErrors
from ...schema import PLAN_SCHEMA
from ..auth import currentUser
from ..db import getSession
from ..errors import ApiError
from ..models import Decision, LintRun, User, Volume, utcNow
from ..ownership import getOwnedWork, getVolume
from ..payloads import ApproveOut, ApproveRequest, LintRequest, LintRunOut, VolumeOut
from ..services import approvalService
from ..services.decisionService import decisionToDict
from ..services.lintService import lintRunToDict, runVolumeLint

router = APIRouter(tags=["卷"])

# 上限擋掉超過 SQLite 整數範圍的卷號，否則查詢時會變成 500
VolumeNumber = Path(ge=1, le=10_000, description="卷號，1～10000 的整數")


def volumeToDict(volume: Volume) -> dict:
  return {"number": volume.number, "version": volume.version, "plan": volume.plan, "updated_at": volume.updated_at}


@router.put("/works/{workId}/volumes/{number}", response_model=VolumeOut, status_code=200)
def putVolume(
  workId: str,
  number: int = VolumeNumber,
  plan: Any = Body(..., description="結構檔本身，和指令用的 vol1.json 相同"),
  user: User = Depends(currentUser),
  session: Session = Depends(getSession),
):
  work = getOwnedWork(session, workId, user)
  if not isinstance(plan, dict):
    raise ApiError(422, "validation_failed", "結構檔格式不對", ["（最外層）: 要是 JSON 物件"])
  errors = schemaErrors(plan, PLAN_SCHEMA)
  if errors:
    raise ApiError(422, "validation_failed", "結構檔格式不對", errors)
  volume = session.scalar(select(Volume).where(Volume.work_id == work.id, Volume.number == number))
  created = volume is None
  if created:
    volume = Volume(work_id=work.id, number=number, plan=plan, version=1)
    session.add(volume)
  else:
    volume.plan = plan
    volume.version += 1
    volume.updated_at = utcNow()
  session.commit()
  if created:
    return JSONResponse(status_code=201, content=VolumeOut(**volumeToDict(volume)).model_dump(mode="json"))
  return volumeToDict(volume)


@router.get("/works/{workId}/volumes/{number}", response_model=VolumeOut)
def getVolumeRoute(
  workId: str, number: int = VolumeNumber,
  user: User = Depends(currentUser), session: Session = Depends(getSession),
):
  work = getOwnedWork(session, workId, user)
  return volumeToDict(getVolume(session, work, number))


@router.post("/works/{workId}/volumes/{number}/lint", status_code=201, response_model=LintRunOut)
def lintVolume(
  workId: str, number: int = VolumeNumber, payload: LintRequest = Body(default_factory=LintRequest),
  user: User = Depends(currentUser), session: Session = Depends(getSession),
):
  work = getOwnedWork(session, workId, user)
  volume = getVolume(session, work, number)
  # lint 找到錯誤仍是 201：檢查本身成功了，錯誤是檢查結果，不是 API 錯誤
  run = runVolumeLint(session, work, volume, payload.gate)
  session.commit()
  return lintRunToDict(run)


@router.get("/works/{workId}/volumes/{number}/lint-runs", response_model=list[LintRunOut])
def listLintRuns(
  workId: str, number: int = VolumeNumber,
  user: User = Depends(currentUser), session: Session = Depends(getSession),
):
  volume = getVolume(session, getOwnedWork(session, workId, user), number)
  runs = session.scalars(select(LintRun).where(LintRun.volume_id == volume.id).order_by(LintRun.created_at.desc()))
  return [lintRunToDict(run) for run in runs]


@router.get("/works/{workId}/volumes/{number}/lint-runs/{runId}", response_model=LintRunOut)
def getLintRun(
  workId: str, runId: str, number: int = VolumeNumber,
  user: User = Depends(currentUser), session: Session = Depends(getSession),
):
  volume = getVolume(session, getOwnedWork(session, workId, user), number)
  # 用 volume_id 一起查：別卷或別人的執行紀錄都當成不存在
  run = session.scalar(select(LintRun).where(LintRun.id == runId, LintRun.volume_id == volume.id))
  if run is None:
    raise ApiError(404, "not_found", "找不到這次檢查")
  return lintRunToDict(run)


@router.post("/works/{workId}/volumes/{number}/nodes/{nodeId}/approve", response_model=ApproveOut)
def approveNodeRoute(
  workId: str, nodeId: str, payload: ApproveRequest, number: int = VolumeNumber,
  user: User = Depends(currentUser), session: Session = Depends(getSession),
):
  work = getOwnedWork(session, workId, user)
  if not payload.text.strip():
    raise ApiError(422, "validation_failed", "同意的原話不能是空的", ["text: 同意的原話不能是空的"])
  # 決定、節點、連帶更新同一個交易：只有全部成功才 commit，例外時 session 關閉即放棄
  outcome = approvalService.approveNode(session, work, number, nodeId, payload.text, date.today())
  session.commit()
  decision = session.scalar(select(Decision).where(Decision.work_id == work.id, Decision.code == outcome.decisionId))
  return {"decision": decisionToDict(decision), "node": outcome.node, "cascaded": outcome.cascaded}
