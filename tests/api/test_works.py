"""作品：建立、讀取、換設定庫，以及身分驗證與越權。"""
from __future__ import annotations

import uuid

from .conftest import createWork


def test_createWork(client, alice):
  response = client.post("/works", json={"title": "霧港帳本", "world": {"entities": [{"id": "c-a"}]}}, headers=alice)
  assert response.status_code == 201
  body = response.json()
  uuid.UUID(body["id"])
  assert body["title"] == "霧港帳本"
  assert body["world"] == {"entities": [{"id": "c-a"}]}
  assert body["volumes"] == []


def test_getOwnWork(client, alice):
  workId = createWork(client, alice)
  response = client.get(f"/works/{workId}", headers=alice)
  assert response.status_code == 200
  assert response.json()["id"] == workId


def test_otherUsersWorkIs404(client, alice, bob):
  workId = createWork(client, alice)
  other = client.get(f"/works/{workId}", headers=bob)
  missing = client.get(f"/works/{uuid.uuid4()}", headers=bob)
  expected = {"error": {"code": "not_found", "message": "找不到這部作品", "details": []}}
  assert other.status_code == 404
  assert other.json() == expected
  assert missing.status_code == 404
  assert missing.json() == expected


def test_missingTokenIs401(client):
  response = client.post("/works", json={"title": "x"})
  assert response.status_code == 401
  assert response.json()["error"]["code"] == "unauthorized"


def test_wrongTokenIs401(client, alice):
  response = client.post("/works", json={"title": "x"}, headers={"Authorization": "Bearer nope"})
  assert response.status_code == 401
  assert response.json()["error"]["code"] == "unauthorized"


def test_blankTitleIs422(client, alice):
  response = client.post("/works", json={"title": "   "}, headers=alice)
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"
  assert response.json()["error"]["details"]


def test_worldWithBaseIs422(client, alice):
  response = client.post("/works", json={"title": "x", "world": {"base": "y"}}, headers=alice)
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"


def test_worldItemWithoutIdIs422(client, alice):
  response = client.post("/works", json={"title": "x", "world": {"entities": [{"name": "甲"}]}}, headers=alice)
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"


def test_putWorldReplaces(client, alice):
  workId = createWork(client, alice)
  before = client.get(f"/works/{workId}", headers=alice).json()
  newWorld = {"entities": [{"id": "c-b", "type": "角色"}]}
  response = client.put(f"/works/{workId}/world", json={"world": newWorld}, headers=alice)
  assert response.status_code == 200
  after = client.get(f"/works/{workId}", headers=alice).json()
  assert after["world"] == newWorld
  assert after["updated_at"] > before["updated_at"]


def test_requestIdHeader(client, alice):
  assert client.get("/works/x", headers=alice).headers.get("X-Request-ID")
  assert client.post("/works", json={"title": "x"}).headers.get("X-Request-ID")
