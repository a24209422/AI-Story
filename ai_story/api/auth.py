"""token → 使用者。"""
from __future__ import annotations

import hashlib

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import getSession
from .errors import ApiError
from .models import User

# auto_error=False：沒帶 token 時由我們丟統一格式的 401，而不是 FastAPI 預設的 403
bearer = HTTPBearer(auto_error=False)


def hashToken(token: str) -> str:
  # token 是高熵亂數，SHA-256 查表即可，不需要密碼雜湊那種刻意變慢的演算法
  return hashlib.sha256(token.encode("utf-8")).hexdigest()


def currentUser(
  request: Request,
  credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
  session: Session = Depends(getSession),
) -> User:
  if credentials is None:
    raise ApiError(401, "unauthorized", "需要有效的 token")
  user = session.scalar(select(User).where(User.token_hash == hashToken(credentials.credentials)))
  if user is None:
    raise ApiError(401, "unauthorized", "需要有效的 token")
  request.state.userId = user.id
  return user
