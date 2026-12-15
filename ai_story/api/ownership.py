"""只取得「自己的」資料；別人的和不存在的回應完全相同。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .errors import ApiError
from .models import User, Work


def getOwnedWork(session: Session, workId: str, user: User) -> Work:
  # 用 id 與 owner 一起查，別人的作品和不存在的同樣是查無資料，不透露作品存在
  work = session.scalar(select(Work).where(Work.id == workId, Work.owner_id == user.id))
  if work is None:
    raise ApiError(404, "not_found", "找不到這部作品")
  return work
