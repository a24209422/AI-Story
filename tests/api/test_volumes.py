"""卷：上傳、取代、讀取、格式錯誤。"""
from __future__ import annotations

import json

from .conftest import FOG_HARBOR, createWork


def fogPlan() -> dict:
  return json.loads((FOG_HARBOR / "vol1.json").read_text(encoding="utf-8"))


def test_uploadFogHarbor(client, alice):
  workId = createWork(client, alice)
  response = client.put(f"/works/{workId}/volumes/1", json=fogPlan(), headers=alice)
  assert response.status_code == 201
  assert response.json()["version"] == 1
  assert response.json()["plan"] == fogPlan()


def test_replaceBumpsVersion(client, alice):
  workId = createWork(client, alice)
  client.put(f"/works/{workId}/volumes/1", json=fogPlan(), headers=alice)
  response = client.put(f"/works/{workId}/volumes/1", json=fogPlan(), headers=alice)
  assert response.status_code == 200
  assert response.json()["version"] == 2
  assert client.get(f"/works/{workId}/volumes/1", headers=alice).json()["version"] == 2


def test_schemaErrorIs422(client, alice):
  workId = createWork(client, alice)
  plan = fogPlan()
  del plan["chapters"][0]["basis"]
  response = client.put(f"/works/{workId}/volumes/1", json=plan, headers=alice)
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"
  assert any("chapters/0" in line for line in response.json()["error"]["details"])
  assert client.get(f"/works/{workId}/volumes/1", headers=alice).status_code == 404


def test_nonObjectBodyIs422(client, alice):
  workId = createWork(client, alice)
  for body in ([], "x"):
    response = client.put(f"/works/{workId}/volumes/1", json=body, headers=alice)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_brokenJsonIs422(client, alice):
  workId = createWork(client, alice)
  headers = {**alice, "Content-Type": "application/json"}
  response = client.put(f"/works/{workId}/volumes/1", content=b"{", headers=headers)
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"


def test_badVolumeNumberIs422(client, alice):
  workId = createWork(client, alice)
  for number in ("0", "abc"):
    response = client.put(f"/works/{workId}/volumes/{number}", json=fogPlan(), headers=alice)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_missingVolumeIs404(client, alice):
  workId = createWork(client, alice)
  response = client.get(f"/works/{workId}/volumes/1", headers=alice)
  assert response.status_code == 404
  assert response.json()["error"]["message"] == "找不到這一卷"


def test_workShowsVolumes(client, alice):
  workId = createWork(client, alice)
  client.put(f"/works/{workId}/volumes/1", json=fogPlan(), headers=alice)
  volumes = client.get(f"/works/{workId}", headers=alice).json()["volumes"]
  assert volumes == [{"number": 1, "version": 1, "last_lint": None}]


def test_hugeVolumeNumberIs422(client, alice):
  workId = createWork(client, alice)
  for number in ("10001", "100000000000000000000"):
    response = client.get(f"/works/{workId}/volumes/{number}", headers=alice)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"
