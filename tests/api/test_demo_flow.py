"""規格第 9 節的正常流程（也是 README 的 demo 腳本），以及 API 與指令結果一致。"""
from __future__ import annotations

import json

import yaml

from ai_story.lint import runLint
from ai_story.loader import loadProject
from ai_story.report import formatJson

from .conftest import FOG_HARBOR, createWork, setupFogHarbor


def test_worldJsonMatchesYaml():
  fromJson = json.loads((FOG_HARBOR / "world.json").read_text(encoding="utf-8"))
  fromYaml = yaml.safe_load((FOG_HARBOR / "world.yaml").read_text(encoding="utf-8"))
  assert fromJson == fromYaml


def test_demoFlow(client, alice):
  world = json.loads((FOG_HARBOR / "world.json").read_text(encoding="utf-8"))
  workId = createWork(client, alice, world=world)
  decisions = json.loads((FOG_HARBOR / "decisions.json").read_text(encoding="utf-8"))["decisions"]
  codes = [client.post(f"/works/{workId}/decisions", json={"text": d["text"]}, headers=alice).json()["id"] for d in decisions]
  assert codes == ["d-1", "d-2", "d-3"]
  plan = json.loads((FOG_HARBOR / "vol1.json").read_text(encoding="utf-8"))
  assert client.put(f"/works/{workId}/volumes/1", json=plan, headers=alice).status_code == 201
  first = client.post(f"/works/{workId}/volumes/1/lint", json={"gate": True}, headers=alice)
  assert first.status_code == 201
  assert first.json()["result"]["errors"] == 1
  approved = client.post(f"/works/{workId}/volumes/1/nodes/n-3/approve", json={"text": "第三章我同意"}, headers=alice)
  assert approved.status_code == 200
  assert approved.json()["decision"]["id"] == "d-4"
  second = client.post(f"/works/{workId}/volumes/1/lint", json={"gate": True}, headers=alice)
  assert second.json()["result"]["errors"] == 0
  runs = client.get(f"/works/{workId}/volumes/1/lint-runs", headers=alice).json()
  assert len(runs) == 2


def test_apiMatchesCli(client, alice):
  workId = setupFogHarbor(client, alice)
  apiResult = client.post(f"/works/{workId}/volumes/1/lint", json={"gate": False}, headers=alice).json()["result"]
  project, _ = loadProject(FOG_HARBOR / "vol1.json", [])
  assert apiResult == json.loads(formatJson(runLint(project, gate=False)))
