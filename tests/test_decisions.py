import json
from datetime import date

import pytest

from ai_story.decisions import addDecision, parseAccept
from ai_story.loader import loadDecisions

TODAY = date(2026, 12, 15)


def test_firstDecisionCreatesFile(tmp_path):
  path = tmp_path / "decisions.json"
  assert addDecision(path, "懷錶要從當鋪贖回來", [], TODAY) == "d-1"
  data = json.loads(path.read_text(encoding="utf-8"))
  assert data["next_id"] == 2
  assert data["decisions"][0] == {"id": "d-1", "text": "懷錶要從當鋪贖回來", "date": "2026-12-15", "accepts": []}
  assert "懷錶" in path.read_text(encoding="utf-8")


def test_deletedNumberNotReused(tmp_path):
  path = tmp_path / "decisions.json"
  addDecision(path, "一", [], TODAY)
  addDecision(path, "二", [], TODAY)
  data = json.loads(path.read_text(encoding="utf-8"))
  data["decisions"].pop()
  path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
  assert addDecision(path, "下一條", [], TODAY) == "d-3"


def test_acceptStored(tmp_path):
  path = tmp_path / "decisions.json"
  addDecision(path, "故意的", [parseAccept("PLAN010@n-4")], TODAY)
  assert loadDecisions(path)[0]["accepts"] == [{"code": "PLAN010", "node": "n-4"}]


def test_textKeptVerbatim(tmp_path):
  path = tmp_path / "decisions.json"
  addDecision(path, "  前後有空白  ", [], TODAY)
  assert loadDecisions(path)[0]["text"] == "  前後有空白  "


@pytest.mark.parametrize("spec", ["PLAN005@n-3", "PLAN001@n-1", "PLAN010", "PLAN010@", "@n-4"])
def test_parseAcceptRejects(spec):
  with pytest.raises(ValueError):
    parseAccept(spec)


def test_emptyTextRejected(tmp_path):
  with pytest.raises(ValueError):
    addDecision(tmp_path / "decisions.json", "   ", [], TODAY)
  assert not (tmp_path / "decisions.json").exists()
