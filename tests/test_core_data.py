"""不碰檔案的資料函式：API 用它們，指令讀檔後也改用它們。"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
import yaml

from ai_story.decisions import makeDecisionEntry, validateAccepts
from ai_story.lint import runLint
from ai_story.loader import DataError, buildProject, loadProject, parseWorld
from ai_story.report import formatJson, resultToDict
from conftest import codes

FOG_HARBOR = Path(__file__).resolve().parent.parent / "examples" / "fog-harbor"


def readFogHarbor():
  plan = json.loads((FOG_HARBOR / "vol1.json").read_text(encoding="utf-8"))
  world = yaml.safe_load((FOG_HARBOR / "world.yaml").read_text(encoding="utf-8"))
  decisions = json.loads((FOG_HARBOR / "decisions.json").read_text(encoding="utf-8"))["decisions"]
  return plan, world, decisions


def test_buildProjectMatchesLoadProject():
  plan, world, decisions = readFogHarbor()
  built, findings = buildProject(plan, [], world, decisions, source="vol1.json")
  loaded, _ = loadProject(FOG_HARBOR / "vol1.json", [])
  assert findings == []
  assert built.nodes == loaded.nodes
  assert built.world == loaded.world
  assert built.decisions == loaded.decisions


def test_buildProjectSchemaError():
  plan, world, decisions = readFogHarbor()
  del plan["chapters"]
  project, findings = buildProject(plan, [], world, decisions, source="vol1.json")
  assert project is None
  assert codes(findings) == ["PLAN001"]
  assert findings[0].message.startswith("vol1.json：")


def test_parseWorldRejectsBase():
  with pytest.raises(DataError):
    parseWorld({"base": "x"}, "world")


def test_parseWorldRequiresId():
  with pytest.raises(DataError):
    parseWorld({"entities": [{"name": "甲"}]}, "world")


def test_validateAcceptsRejectsGateCode():
  with pytest.raises(ValueError):
    validateAccepts([{"code": "PLAN005", "node": "n-3"}])
  assert validateAccepts([{"code": "PLAN010", "node": "n-4", "extra": 1}]) == [{"code": "PLAN010", "node": "n-4"}]


def test_makeDecisionEntry():
  entry = makeDecisionEntry(4, " 原話 ", [], date(2026, 12, 15))
  assert entry == {"id": "d-4", "text": " 原話 ", "date": "2026-12-15", "accepts": []}
  with pytest.raises(ValueError):
    makeDecisionEntry(5, "  ", [], date(2026, 12, 15))


def test_resultToDictMatchesFormatJson():
  project, _ = loadProject(FOG_HARBOR / "vol1.json", [])
  result = runLint(project, gate=False)
  assert json.loads(formatJson(result)) == resultToDict(result)
