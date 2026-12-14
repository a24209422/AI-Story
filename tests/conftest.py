"""測試共用的節點、專案建構工具。"""
from __future__ import annotations

from ai_story.loader import Project, World


def makeNode(chapter: int, nodeId: str, **overrides) -> dict:
  node = {
    "chapter": chapter,
    "id": nodeId,
    "summary": "",
    "basis": {"kind": "作者", "refs": ["d-1"]},
    "approved": True,
    "changes": [{"kind": "位置", "entity": "c-a", "detail": ""}],
    "arc": [],
    "cast": [],
    "introduces": [],
    "abilities_used": [],
    "learns": [],
    "acts_on": [],
    "state_changes": [],
    "setups": [],
    "payoffs": [],
    "choices": [],
    "resolutions": [],
    "time": {"after_days": -1, "lasts_days": -1},
    "deadline_refs": [],
    "is_flashback": False,
  }
  node.update(overrides)
  return node


def makeProject(nodes, priorNodes=(), entities=None, secrets=None, threads=None, decisions=None) -> Project:
  if entities is None:
    entities = {"c-a": "角色", "c-b": "角色", "i-x": "物品", "l-a": "地點"}
  if decisions is None:
    decisions = [{"id": "d-1", "text": "", "date": "2026-12-15", "accepts": []}]
  world = World(entities=entities, secrets=secrets or {}, threads=threads or {})
  return Project(nodes=list(nodes), priorNodes=list(priorNodes), world=world, decisions=decisions)


def codes(findings) -> list[str]:
  return [f.code for f in findings]
