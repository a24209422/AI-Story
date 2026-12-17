"""劇情語意檢查的出題：從結構檔產生 SEM001／SEM002 題目，並算出題目雜湊值。"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .loader import Project

SECRET_TYPE = "秘密"
# 同意節點只改這兩個欄位，劇情沒變，不能讓語意答案因此失效
NON_PLOT_FIELDS = ("basis", "approved")


@dataclass(frozen=True)
class Question:
  key: str
  code: str
  nodeId: str
  chapter: int
  payload: dict
  candidateIds: tuple[str, ...]
  quotable: dict[str, str]

  @property
  def hash(self) -> str:
    text = json.dumps(self.payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plotNode(node: dict) -> dict:
  return {key: value for key, value in node.items() if key not in NON_PLOT_FIELDS}


def brief(node: dict) -> dict:
  return {"chapter": node["chapter"], "id": node["id"], "summary": node["summary"]}


def worldNames(worldData: dict) -> dict[str, str]:
  names: dict[str, str] = {}
  for item in worldData.get("entities") or []:
    names[str(item.get("id"))] = str(item.get("name", ""))
  for item in worldData.get("secrets") or []:
    names[str(item.get("id"))] = str(item.get("text", ""))
  return names


def unavailable(earlier: list[dict]) -> set[str]:
  dead: set[str] = set()
  held: dict[str, bool] = {}
  for node in earlier:
    for item in node["state_changes"]:
      if item["change"] == "死亡":
        dead.add(item["entity"])
      elif item["change"] in ("取得", "失去"):
        held[item["entity"]] = item["change"] == "取得"
  return dead | {entity for entity, isHeld in held.items() if not isHeld}


def collectCandidates(project: Project, node: dict, item: dict) -> dict[str, list[dict]]:
  earlier = [other for other in project.allNodes if other["chapter"] < node["chapter"]]
  who = item["who"]
  castIds = {member["who"] for member in node["cast"]}
  found: dict[str, list[dict]] = {}

  def add(entityId: str, source: dict) -> None:
    sources = found.setdefault(entityId, [])
    if all(existing["id"] != source["id"] for existing in sources):
      sources.append(source)

  for other in earlier:
    for entityId in other["introduces"]:
      add(entityId, other)
    for change in other["state_changes"]:
      if change["change"] == "取得":
        add(change["entity"], other)
    for used in other["abilities_used"]:
      if used["who"] == who or used["who"] in castIds:
        add(used["ability"], other)
    for learned in other["learns"]:
      if learned["who"] == who:
        add(learned["secret"], other)
  for member in castIds - {who}:
    add(member, node)
  for excluded in unavailable(earlier) | {item["means"]}:
    found.pop(excluded, None)
  return found


def resolutionQuestion(project: Project, node: dict, index: int, item: dict) -> Question | None:
  found = collectCandidates(project, node, item)
  # 沒有別的手段可比，就不存在「更直接的辦法」
  if not found:
    return None
  names = worldNames(project.worldData)
  candidates = []
  sourceNodes: dict[str, dict] = {}
  for entityId in sorted(found):
    sources = sorted(found[entityId], key=lambda other: other["chapter"])
    kind = SECRET_TYPE if entityId in project.world.secrets else project.world.entities.get(entityId, "")
    candidates.append({
      "id": entityId, "name": names.get(entityId, ""), "type": kind, "sources": [other["id"] for other in sources],
    })
    for other in sources:
      sourceNodes[other["id"]] = other
  setup = project.nodesById.get(item["setup_ref"]) if item["setup_ref"] else None
  orderedSources = sorted(sourceNodes.values(), key=lambda other: other["chapter"])
  payload = {
    "code": "SEM001",
    "question": f"{item['who']} 用 {item['means']} 解決「{item['obstacle']}」的當下，手上是否有更直接、卻沒有被阻斷的辦法？",
    "node": plotNode(node),
    "resolution": item,
    "setup": plotNode(setup) if setup else None,
    "candidates": candidates,
    "source_nodes": [brief(other) for other in orderedSources],
  }
  quotable = {node["id"]: node["summary"]}
  for other in ([setup] if setup else []) + orderedSources:
    quotable[other["id"]] = other["summary"]
  return Question(
    key=f"{node['id']}.resolutions[{index}]", code="SEM001", nodeId=node["id"], chapter=node["chapter"],
    payload=payload, candidateIds=tuple(c["id"] for c in candidates), quotable=quotable,
  )


def learnedAt(project: Project, node: dict, who: str, secret: str) -> dict | None:
  for other in project.allNodes:
    if other["chapter"] >= node["chapter"]:
      break
    if any(item["who"] == who and item["secret"] == secret for item in other["learns"]):
      return brief(other)
  return None


def choiceQuestion(project: Project, node: dict, index: int, item: dict) -> Question:
  cause = project.nodesById.get(item["cause_ref"])
  names = worldNames(project.worldData)
  secrets = [
    {"id": secret, "text": names.get(secret, ""), "learned_at": learnedAt(project, node, item["who"], secret)}
    for secret in item["knows"]
  ]
  payload = {
    "code": "SEM002",
    "question": f"{item['who']} 的選擇「{item['choice']}」，憑這個原因加上他當時知道的事，撐得起來嗎？",
    "node": plotNode(node),
    "choice": item,
    "cause": plotNode(cause) if cause else None,
    "secrets": secrets,
  }
  # 選擇的原文寫在 choices 裡，不一定出現在 summary，兩者都要能引用
  quotable = {node["id"]: "\n".join([node["summary"]] + [entry["choice"] for entry in node["choices"]])}
  if cause:
    quotable[cause["id"]] = cause["summary"]
  for secret in secrets:
    quotable[secret["id"]] = secret["text"]
  return Question(
    key=f"{node['id']}.choices[{index}]", code="SEM002", nodeId=node["id"], chapter=node["chapter"],
    payload=payload, candidateIds=(), quotable=quotable,
  )


def buildQuestions(project: Project) -> list[Question]:
  ordered: list[tuple[tuple[int, int, int], Question]] = []
  for node in project.nodes:
    for index, item in enumerate(node["resolutions"]):
      question = resolutionQuestion(project, node, index, item)
      if question is not None:
        ordered.append(((node["chapter"], 0, index), question))
    for index, item in enumerate(node["choices"]):
      ordered.append(((node["chapter"], 1, index), choiceQuestion(project, node, index, item)))
  return [question for _, question in sorted(ordered, key=lambda pair: pair[0])]
