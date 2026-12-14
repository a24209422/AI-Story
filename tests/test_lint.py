import json

from ai_story.findings import Finding
from ai_story.lint import runLint, schemaResult
from ai_story.report import formatJson, formatText
from conftest import makeNode, makeProject


def unapprovedProposal():
  return makeProject([makeNode(1, "n-1", basis={"kind": "AI提案", "refs": []}, approved=False)])


def test_plan005WarningInDraft():
  result = runLint(unapprovedProposal(), gate=False)
  assert [f.code for f in result.warnings] == ["PLAN005"]
  assert result.errors == []


def test_plan005ErrorInGate():
  result = runLint(unapprovedProposal(), gate=True)
  assert [f.code for f in result.errors] == ["PLAN005"]
  assert result.warnings == []


def test_acceptedWarningMoves():
  decisions = [{"id": "d-1", "text": "", "date": "2026-12-15", "accepts": [{"code": "PLAN012", "node": "n-2"}]}]
  node = makeNode(2, "n-2", resolutions=[{"who": "c-a", "obstacle": "", "means": "i-x", "setup_ref": ""}])
  result = runLint(makeProject([node], decisions=decisions), gate=False)
  assert result.warnings == []
  assert [f.code for f in result.accepted] == ["PLAN012"]


def test_acceptOnOtherNodeDoesNotApply():
  decisions = [{"id": "d-1", "text": "", "date": "2026-12-15", "accepts": [{"code": "PLAN012", "node": "n-9"}]}]
  node = makeNode(2, "n-2", resolutions=[{"who": "c-a", "obstacle": "", "means": "i-x", "setup_ref": ""}])
  result = runLint(makeProject([node], decisions=decisions), gate=False)
  assert [f.code for f in result.warnings] == ["PLAN012"]


def test_priorProblemsNotReported():
  project = makeProject([makeNode(2, "n-2")], priorNodes=[makeNode(1, "n-1", changes=[])])
  result = runLint(project, gate=False)
  assert result.errors == [] and result.warnings == []


def test_sortedByChapterThenCode():
  n1 = makeNode(1, "n-1", changes=[], cast=[{"who": "c-zzz", "where": ""}])
  n2 = makeNode(2, "n-2", changes=[])
  result = runLint(makeProject([n2, n1]), gate=False)
  assert [(f.chapter, f.code) for f in result.errors] == [(1, "PLAN002"), (1, "PLAN006"), (2, "PLAN006")]


def test_schemaResultAllErrors():
  result = schemaResult([Finding("PLAN001", "", 0, "chapters: 格式不對")])
  assert [f.code for f in result.errors] == ["PLAN001"]


def test_jsonFormat():
  data = json.loads(formatJson(runLint(unapprovedProposal(), gate=True)))
  assert data["errors"] == 1 and data["warnings"] == 0 and data["accepted"] == 0
  finding = data["findings"][0]
  assert {k: finding[k] for k in ("code", "node", "chapter", "severity")} == {
    "code": "PLAN005", "node": "n-1", "chapter": 1, "severity": "error",
  }
  assert "AI提案" in finding["message"]


def test_textFormat():
  lines = formatText(runLint(unapprovedProposal(), gate=False)).splitlines()
  assert lines[0].startswith("第1章 n-1 PLAN005 警告：")
  assert lines[-1] == "錯誤 0、警告 1、已接受 0"


def test_textFormatFileLevel():
  text = formatText(schemaResult([Finding("PLAN001", "", 0, "vol1.json：格式不對")]))
  assert text.splitlines()[0] == "PLAN001 錯誤：vol1.json：格式不對"
