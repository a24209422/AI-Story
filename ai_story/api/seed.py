"""建立展示用的測試帳號。token 只印在終端機一次，資料庫只存雜湊。"""
from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hashToken
from .db import createSessionFactory, defaultDatabaseUrl
from .models import User

DEMO_USERS = ("作者甲", "作者乙")


def seedUsers(session: Session) -> list[tuple[str, str]]:
  pairs = []
  for name in DEMO_USERS:
    token = secrets.token_urlsafe(32)
    user = session.scalar(select(User).where(User.name == name))
    # 重跑就換新 token：資料庫沒有原文，舊 token 忘了也只能重發
    if user is None:
      session.add(User(name=name, token_hash=hashToken(token)))
    else:
      user.token_hash = hashToken(token)
    pairs.append((name, token))
  session.commit()
  return pairs


def main() -> None:
  with createSessionFactory(defaultDatabaseUrl())() as session:
    for name, token in seedUsers(session):
      print(f"{name}\t{token}")


if __name__ == "__main__":
  main()
