"""作品：建立、讀取、換設定庫。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...loader import DataError, parseWorld
from ..auth import currentUser
from ..db import getSession
from ..errors import ApiError
from ..models import User, Work, utcNow
from ..ownership import getOwnedWork
from ..payloads import WorkCreate, WorkOut, WorldUpdate

router = APIRouter(tags=["作品"])


def checkWorld(world: dict[str, Any]) -> None:
  try:
    parseWorld(world, "world")
  except DataError as exc:
    raise ApiError(422, "validation_failed", "設定庫格式不對", [str(exc)]) from exc


def workToDict(session: Session, work: Work) -> dict:
  return {
    "id": work.id, "title": work.title, "world": work.world,
    "created_at": work.created_at, "updated_at": work.updated_at, "volumes": [],
  }


@router.post("/works", status_code=201, response_model=WorkOut)
def createWork(payload: WorkCreate, user: User = Depends(currentUser), session: Session = Depends(getSession)):
  checkWorld(payload.world)
  work = Work(owner_id=user.id, title=payload.title, world=payload.world)
  session.add(work)
  session.commit()
  return workToDict(session, work)


@router.get("/works/{workId}", response_model=WorkOut)
def getWork(workId: str, user: User = Depends(currentUser), session: Session = Depends(getSession)):
  return workToDict(session, getOwnedWork(session, workId, user))


@router.put("/works/{workId}/world", response_model=WorkOut)
def putWorld(workId: str, payload: WorldUpdate, user: User = Depends(currentUser), session: Session = Depends(getSession)):
  work = getOwnedWork(session, workId, user)
  checkWorld(payload.world)
  work.world = payload.world
  # 設定庫變了，之前的 lint 結果就過時；摘要靠 updated_at 判斷
  work.updated_at = utcNow()
  session.commit()
  return workToDict(session, work)
