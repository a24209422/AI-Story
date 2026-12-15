"""測試帳號：token 只存雜湊，重跑會換新。"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select

from ai_story.api.auth import hashToken
from ai_story.api.models import User
from ai_story.api.seed import seedUsers


def runSeed(app):
  with app.state.sessionFactory() as session:
    return seedUsers(session)


def test_seedPrintsWorkingTokens(app, client):
  pairs = runSeed(app)
  assert [name for name, _ in pairs] == ["作者甲", "作者乙"]
  response = client.post("/works", json={"title": "x"}, headers={"Authorization": f"Bearer {pairs[0][1]}"})
  assert response.status_code == 201


def test_seedStoresOnlyHashes(app, tmp_path):
  pairs = runSeed(app)
  with app.state.sessionFactory() as session:
    hashes = {user.name: user.token_hash for user in session.scalars(select(User))}
  raw = Path(tmp_path / "test.db").read_bytes()
  for name, token in pairs:
    assert hashes[name] == hashToken(token)
    assert token.encode() not in raw


def test_seedRerunRotatesTokens(app, client):
  oldToken = runSeed(app)[0][1]
  newToken = runSeed(app)[0][1]
  assert client.post("/works", json={"title": "x"}, headers={"Authorization": f"Bearer {oldToken}"}).status_code == 401
  assert client.post("/works", json={"title": "x"}, headers={"Authorization": f"Bearer {newToken}"}).status_code == 201
  with app.state.sessionFactory() as session:
    assert session.scalar(select(func.count()).select_from(User)) == 2
