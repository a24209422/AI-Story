"""API 測試共用：暫存資料庫、測試帳號、建立作品。"""
from __future__ import annotations

import secrets
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from ai_story.api.auth import hashToken  # noqa: E402
from ai_story.api.main import createApp  # noqa: E402
from ai_story.api.models import User  # noqa: E402

FOG_HARBOR = Path(__file__).resolve().parents[2] / "examples" / "fog-harbor"


@pytest.fixture
def app(tmp_path):
  return createApp(f"sqlite:///{tmp_path / 'test.db'}")


@pytest.fixture
def client(app):
  # 讓 500 回到回應裡，才測得到錯誤格式與不洩漏內部訊息
  with TestClient(app, raise_server_exceptions=False) as testClient:
    yield testClient


def makeUser(app, name: str) -> str:
  # 標頭只能是 ASCII，token 不能用中文名稱組
  token = secrets.token_urlsafe(16)
  with app.state.sessionFactory() as session:
    session.add(User(name=name, token_hash=hashToken(token)))
    session.commit()
  return token


@pytest.fixture
def alice(app):
  return {"Authorization": f"Bearer {makeUser(app, '作者甲')}"}


@pytest.fixture
def bob(app):
  return {"Authorization": f"Bearer {makeUser(app, '作者乙')}"}


def createWork(client, headers, title="霧港帳本", world=None) -> str:
  response = client.post("/works", json={"title": title, "world": world or {}}, headers=headers)
  assert response.status_code == 201, response.text
  return response.json()["id"]
