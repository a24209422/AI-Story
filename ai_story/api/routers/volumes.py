"""卷：上傳、讀取。"""
from __future__ import annotations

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
from ..models import User, Volume, utcNow
from ..ownership import getOwnedWork, getVolume
from ..payloads import VolumeOut

router = APIRouter(tags=["卷"])

VolumeNumber = Path(ge=1, description="卷號，1 以上的整數")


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
