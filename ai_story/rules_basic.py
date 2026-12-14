"""代號存在、重複、來源、同意、具體（PLAN002–006）。"""
from __future__ import annotations

from collections.abc import Iterator

from .findings import Finding
from .loader import Project


def nodeFinding(code: str, node: dict, message: str) -> Finding:
  return Finding(code, node["id"], node["chapter"], message)


def refFields(node: dict) -> Iterator[tuple[str, str, str]]:
  """逐一列出節點裡的參照：(欄位位置, 代號, 代號種類)。種類：world、secret、thread、node、any。"""
  for i, ref in enumerate(node["basis"]["refs"]):
    yield f"basis.refs[{i}]", ref, "any"
  for i, item in enumerate(node["changes"]):
    yield f"changes[{i}].entity", item["entity"], "world"
  for i, item in enumerate(node["arc"]):
    yield f"arc[{i}].character", item["character"], "world"
  for i, item in enumerate(node["cast"]):
    yield f"cast[{i}].who", item["who"], "world"
    yield f"cast[{i}].where", item["where"], "world"
  for i, ref in enumerate(node["introduces"]):
    yield f"introduces[{i}]", ref, "world"
  for i, item in enumerate(node["abilities_used"]):
    yield f"abilities_used[{i}].who", item["who"], "world"
    yield f"abilities_used[{i}].ability", item["ability"], "world"
    for j, witness in enumerate(item["witnesses"]):
      yield f"abilities_used[{i}].witnesses[{j}]", witness, "world"
  for key in ("learns", "acts_on"):
    for i, item in enumerate(node[key]):
      yield f"{key}[{i}].who", item["who"], "world"
      yield f"{key}[{i}].secret", item["secret"], "secret"
  for i, item in enumerate(node["state_changes"]):
    yield f"state_changes[{i}].entity", item["entity"], "world"
  for key in ("setups", "payoffs"):
    for i, ref in enumerate(node[key]):
      yield f"{key}[{i}]", ref, "thread"
  for i, item in enumerate(node["choices"]):
    yield f"choices[{i}].who", item["who"], "world"
    yield f"choices[{i}].cause_ref", item["cause_ref"], "node"
    for j, ref in enumerate(item["knows"]):
      yield f"choices[{i}].knows[{j}]", ref, "secret"
  for i, item in enumerate(node["resolutions"]):
    yield f"resolutions[{i}].who", item["who"], "world"
    yield f"resolutions[{i}].means", item["means"], "world"
    yield f"resolutions[{i}].setup_ref", item["setup_ref"], "node"


KIND_LABELS = {"world": "設定庫", "secret": "設定庫的秘密", "thread": "設定庫的伏筆", "node": "結構檔的節點", "any": "設定庫、節點或作者決定"}


def checkRefs(project: Project) -> list[Finding]:
  world = project.world
  nodeIds = set(project.nodesById)
  valid = {
    "world": world.allIds(),
    "secret": set(world.secrets),
    "thread": set(world.threads),
    "node": nodeIds,
    "any": world.allIds() | nodeIds | project.decisionIds,
  }
  findings = []
  for node in project.nodes:
    for where, ref, kind in refFields(node):
      # 空字串是規格允許的「不知道」或「第 1 章沒有鋪墊」
      if ref and ref not in valid[kind]:
        findings.append(nodeFinding("PLAN002", node, f"{where}：{KIND_LABELS[kind]}沒有 {ref}"))
  return findings


def checkDuplicates(project: Project) -> list[Finding]:
  seenIds = {node["id"] for node in project.priorNodes}
  seenChapters = {node["chapter"] for node in project.priorNodes}
  findings = []
  for node in project.nodes:
    if node["id"] in seenIds:
      findings.append(nodeFinding("PLAN003", node, f"節點代號 {node['id']} 重複"))
    if node["chapter"] in seenChapters:
      findings.append(nodeFinding("PLAN003", node, f"第 {node['chapter']} 章重複，一章只能有一個節點"))
    seenIds.add(node["id"])
    seenChapters.add(node["chapter"])
  return findings


def checkConcrete(project: Project) -> list[Finding]:
  return [
    nodeFinding("PLAN006", node, "抽象節點：changes 是空的，這一章沒有讓外在世界改變任何事")
    for node in project.nodes
    if not node["changes"]
  ]
