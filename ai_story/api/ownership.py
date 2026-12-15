"""只取得「自己的」資料；別人的和不存在的回應完全相同。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .errors import ApiError
from .models import User, Volume, Work


def getOwnedWork(session: Session, workId: str, user: User) -> Work:
  # 用 id 與 owner 一起查，別人的作品和不存在的同樣是查無資料，不透露作品存在
  work = session.scalar(select(Work).where(Work.id == workId, Work.owner_id == user.id))
  if work is None:
    raise ApiError(404, "not_found", "找不到這部作品")
  return work


def getVolume(session: Session, work: Work, number: int) -> Volume:
  # 只接受已經用 getOwnedWork 確認過擁有者的 work，越權檢查不在這裡重做
  volume = session.scalar(select(Volume).where(Volume.work_id == work.id, Volume.number == number))
  if volume is None:
    raise ApiError(404, "not_found", "找不到這一卷")
  return volume
