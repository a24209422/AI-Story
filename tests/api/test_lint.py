"""lint：執行、查詢、前幾卷、過時判斷。"""
from __future__ import annotations

import json

from conftest import makeNode

from .conftest import FOG_HARBOR, makePlan, setupFogHarbor, setupWorkWithDecision

DEATH = [{"entity": "c-a", "change": "死亡", "detail": ""}]


def lint(client, workId, headers, number=1, gate=False):
  return client.post(f"/works/{workId}/volumes/{number}/lint", json={"gate": gate}, headers=headers)


def test_draftLint(client, alice):
  workId = setupFogHarbor(client, alice)
  response = lint(client, workId, alice)
  assert response.status_code == 201
  result = response.json()["result"]
  assert result["errors"] == 0
  assert result["warnings"] == 1
  assert result["findings"][0]["code"] == "PLAN005"
  assert result["findings"][0]["node"] == "n-3"


def test_gateLint(client, alice):
  workId = setupFogHarbor(client, alice)
  body = lint(client, workId, alice, gate=True).json()
  assert body["result"]["errors"] == 1
  assert body["gate"] is True
  assert body["volume_version"] == 1


def test_getRunAndList(client, alice):
  workId = setupFogHarbor(client, alice)
  first = lint(client, workId, alice).json()
  second = lint(client, workId, alice, gate=True).json()
  runs = client.get(f"/works/{workId}/volumes/1/lint-runs", headers=alice).json()
  assert [run["id"] for run in runs] == [second["id"], first["id"]]
  single = client.get(f"/works/{workId}/volumes/1/lint-runs/{first['id']}", headers=alice)
  assert single.status_code == 200
  assert single.json() == first


def test_runOfOtherVolumeIs404(client, alice):
  workId = setupFogHarbor(client, alice)
  run = lint(client, workId, alice).json()
  plan = json.loads((FOG_HARBOR / "vol1.json").read_text(encoding="utf-8"))
  client.put(f"/works/{workId}/volumes/2", json=plan, headers=alice)
  response = client.get(f"/works/{workId}/volumes/2/lint-runs/{run['id']}", headers=alice)
  assert response.status_code == 404
  assert response.json()["error"]["message"] == "找不到這次檢查"


def test_priorVolumesIncluded(client, alice):
  workId = setupWorkWithDecision(client, alice)
  # 第 1 卷自己有問題（n-2 cast 用了沒登記的代號），不能出現在第 2 卷的結果
  vol1 = makePlan([makeNode(1, "n-1", state_changes=DEATH), makeNode(2, "n-2", cast=[{"who": "c-zz", "where": ""}])])
  vol2 = makePlan([makeNode(3, "n-3", cast=[{"who": "c-a", "where": ""}])])
  client.put(f"/works/{workId}/volumes/1", json=vol1, headers=alice)
  client.put(f"/works/{workId}/volumes/2", json=vol2, headers=alice)
  ownResult = lint(client, workId, alice, number=1).json()["result"]
  assert ownResult["errors"] >= 1
  result = lint(client, workId, alice, number=2).json()["result"]
  assert [finding["code"] for finding in result["findings"]] == ["PLAN031"]


def test_lintWithGapInVolumes(client, alice):
  workId = setupWorkWithDecision(client, alice)
  client.put(f"/works/{workId}/volumes/1", json=makePlan([makeNode(1, "n-1")]), headers=alice)
  client.put(f"/works/{workId}/volumes/3", json=makePlan([makeNode(5, "n-5")]), headers=alice)
  response = lint(client, workId, alice, number=3)
  assert response.status_code == 201
  assert response.json()["result"]["errors"] == 0


def test_pathFieldsIgnored(client, alice):
  workId = setupFogHarbor(client, alice)
  original = lint(client, workId, alice).json()["result"]
  plan = json.loads((FOG_HARBOR / "vol1.json").read_text(encoding="utf-8"))
  plan["world"] = "../../secret.yaml"
  plan["decisions"] = "x.json"
  client.put(f"/works/{workId}/volumes/1", json=plan, headers=alice)
  assert lint(client, workId, alice).json()["result"] == original


def lastLint(client, workId, headers):
  return client.get(f"/works/{workId}", headers=headers).json()["volumes"][0]["last_lint"]


def test_staleFlag(client, alice):
  workId = setupFogHarbor(client, alice)
  lint(client, workId, alice)
  assert lastLint(client, workId, alice)["stale"] is False
  client.post(f"/works/{workId}/decisions", json={"text": "新決定"}, headers=alice)
  assert lastLint(client, workId, alice)["stale"] is True
  lint(client, workId, alice)
  assert lastLint(client, workId, alice)["stale"] is False
  plan = json.loads((FOG_HARBOR / "vol1.json").read_text(encoding="utf-8"))
  client.put(f"/works/{workId}/volumes/1", json=plan, headers=alice)
  assert lastLint(client, workId, alice)["stale"] is True
  lint(client, workId, alice)
  world = client.get(f"/works/{workId}", headers=alice).json()["world"]
  client.put(f"/works/{workId}/world", json={"world": world}, headers=alice)
  assert lastLint(client, workId, alice)["stale"] is True


def test_lintMissingVolumeIs404(client, alice):
  workId = setupFogHarbor(client, alice)
  response = lint(client, workId, alice, number=9)
  assert response.status_code == 404
  assert response.json()["error"]["message"] == "找不到這一卷"
