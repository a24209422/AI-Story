"""作者決定：新增（可帶 Idempotency-Key）與列出。"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...decisions import validateAccepts
from ..auth import currentUser
from ..db import getSession
from ..errors import ApiError
from ..models import Decision, User
from ..ownership import getOwnedWork
from ..payloads import DecisionCreate, DecisionOut
from ..services.decisionService import decisionToDict, recordDecision, requestHashOf

router = APIRouter(tags=["作者決定"])


def replayOrConflict(existing: Decision, requestHash: str) -> JSONResponse:
  if existing.request_hash != requestHash:
    raise ApiError(409, "conflict", "這個 Idempotency-Key 已經用在內容不同的請求")
  return JSONResponse(status_code=200, content=decisionToDict(existing))


def findByKey(session: Session, workId: str, key: str) -> Decision | None:
  return session.scalar(select(Decision).where(Decision.work_id == workId, Decision.idempotency_key == key))


@router.post("/works/{workId}/decisions", status_code=201, response_model=DecisionOut)
def createDecision(
  workId: str,
  payload: DecisionCreate,
  idempotencyKey: str | None = Header(None, alias="Idempotency-Key", min_length=1, max_length=100),
  user: User = Depends(currentUser),
  session: Session = Depends(getSession),
):
  work = getOwnedWork(session, workId, user)
  try:
    accepts = validateAccepts([item.model_dump() for item in payload.accepts])
  except ValueError as exc:
    raise ApiError(422, "validation_failed", "accepts 不對", [str(exc)]) from exc
  if not payload.text.strip():
    raise ApiError(422, "validation_failed", "決定內容不能是空的", ["text: 決定內容不能是空的"])
  requestHash = requestHashOf(payload.text, accepts)
  if idempotencyKey is not None:
    existing = findByKey(session, work.id, idempotencyKey)
    if existing is not None:
      return replayOrConflict(existing, requestHash)
  decision = recordDecision(session, work, payload.text, accepts, date.today(), idempotencyKey, requestHash)
  try:
    session.commit()
  except IntegrityError:
    # 同一個 key 的兩個請求同時送達：資料庫唯一限制擋下後一個，改照已存在的那一筆回應
    session.rollback()
    existing = findByKey(session, work.id, idempotencyKey) if idempotencyKey else None
    if existing is None:
      raise
    return replayOrConflict(existing, requestHash)
  return decisionToDict(decision)


@router.get("/works/{workId}/decisions", response_model=list[DecisionOut])
def listDecisions(workId: str, user: User = Depends(currentUser), session: Session = Depends(getSession)):
  work = getOwnedWork(session, workId, user)
  decisions = session.scalars(select(Decision).where(Decision.work_id == work.id).order_by(Decision.number))
  return [decisionToDict(decision) for decision in decisions]
