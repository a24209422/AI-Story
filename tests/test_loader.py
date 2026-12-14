import json
from pathlib import Path

import pytest

from ai_story.loader import DataError, loadProject
from conftest import makeNode, makeProject

WORLD_YAML = """\
entities:
  - { id: c-shen, type: 角色, name: 沈青, main: true }
  - { id: i-watch, type: 物品, name: 舊懷錶 }
secrets:
  - { id: s-forged, text: 債主手上的帳本是偽造的, known_by: [] }
threads:
  - { id: t-watch, text: 懷錶在有人說謊時會停, status: 未回收, payoff_chapter: 4 }
rules: []
"""


def writePlan(folder: Path, name: str = "vol1.json", **overrides) -> Path:
  plan = {
    "schema": "plan/1",
    "title": "霧港帳本 第一卷",
    "world": "world.yaml",
    "decisions": "decisions.json",
    "chapters": [makeNode(1, "n-1", changes=[{"kind": "物品", "entity": "i-watch", "detail": ""}])],
  }
  plan.update(overrides)
  path = folder / name
  path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  return path


def writeWorld(folder: Path, text: str = WORLD_YAML) -> None:
  # 用 utf-8-sig 模擬 Windows 記事本存的檔案（開頭有 BOM）
  (folder / "world.yaml").write_text(text, encoding="utf-8-sig")


def writeDecisions(folder: Path) -> None:
  data = {"next_id": 2, "decisions": [{"id": "d-1", "text": "懷錶", "date": "2026-12-15", "accepts": []}]}
  (folder / "decisions.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_loadsSpecExampleShape(tmp_path):
  writeWorld(tmp_path)
  writeDecisions(tmp_path)
  planPath = writePlan(tmp_path)
  project, findings = loadProject(planPath, [])
  assert findings == []
  assert project.nodes[0]["id"] == "n-1"
  assert project.world.entities["c-shen"] == "角色"
  assert project.world.threads["t-watch"] == 4
  assert project.decisionIds == {"d-1"}


def test_inlineDecisionsIsPlan001(tmp_path):
  writeWorld(tmp_path)
  planPath = writePlan(tmp_path, decisions=[])
  project, findings = loadProject(planPath, [])
  assert project is None
  assert {f.code for f in findings} == {"PLAN001"}


def test_missingFieldIsPlan001(tmp_path):
  writeWorld(tmp_path)
  node = makeNode(1, "n-1")
  del node["basis"]
  planPath = writePlan(tmp_path, chapters=[node])
  project, findings = loadProject(planPath, [])
  assert project is None
  assert findings[0].code == "PLAN001"


def test_worldWithBaseRaises(tmp_path):
  writeWorld(tmp_path, "base: 某原作\n" + WORLD_YAML)
  planPath = writePlan(tmp_path)
  with pytest.raises(DataError, match="同人"):
    loadProject(planPath, [])


def test_missingDecisionsFileIsEmpty(tmp_path):
  writeWorld(tmp_path)
  planPath = writePlan(tmp_path)
  project, _ = loadProject(planPath, [])
  assert project.decisionIds == set()


def test_brokenJsonRaises(tmp_path):
  writeWorld(tmp_path)
  (tmp_path / "vol1.json").write_text('{"schema": ', encoding="utf-8")
  with pytest.raises(DataError, match="vol1.json"):
    loadProject(tmp_path / "vol1.json", [])


def test_priorSchemaErrorRaises(tmp_path):
  writeWorld(tmp_path)
  writePlan(tmp_path, name="vol0.json", chapters=[{"chapter": 1}])
  planPath = writePlan(tmp_path, chapters=[makeNode(2, "n-2")])
  with pytest.raises(DataError, match="vol0.json"):
    loadProject(planPath, [tmp_path / "vol0.json"])


def test_priorNodesLoaded(tmp_path):
  writeWorld(tmp_path)
  writePlan(tmp_path, name="vol0.json")
  planPath = writePlan(tmp_path, chapters=[makeNode(2, "n-2")])
  project, findings = loadProject(planPath, [tmp_path / "vol0.json"])
  assert findings == []
  assert [n["id"] for n in project.priorNodes] == ["n-1"]


def test_allNodesSortedAcrossPriors():
  project = makeProject([makeNode(3, "n-3")], priorNodes=[makeNode(2, "n-2"), makeNode(1, "n-1")])
  assert [n["chapter"] for n in project.allNodes] == [1, 2, 3]


def test_acceptedPairs():
  decisions = [{"id": "d-1", "text": "", "date": "", "accepts": [{"code": "PLAN010", "node": "n-4"}]}]
  project = makeProject([], decisions=decisions)
  assert project.acceptedPairs == {("PLAN010", "n-4")}


def test_nonUtf8FileRaises(tmp_path):
  writeWorld(tmp_path)
  planPath = writePlan(tmp_path)
  planPath.write_bytes(planPath.read_text(encoding="utf-8").encode("cp950"))
  with pytest.raises(DataError, match="UTF-8"):
    loadProject(planPath, [])


def test_brokenYamlMessageIsOneLine(tmp_path):
  writeWorld(tmp_path, "entities:\n  - id: c-shen\n   type: 角色\n")
  planPath = writePlan(tmp_path)
  with pytest.raises(DataError) as info:
    loadProject(planPath, [])
  message = str(info.value)
  assert "\n" not in message
  assert "world.yaml" in message and "第 3 行" in message
