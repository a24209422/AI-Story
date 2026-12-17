"""prompt 與 import 共用：讀進一卷結構檔周圍的資料，並算出作者定案的節點。"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .approval import approvalReason
from .loader import DataError, Project, World, loadDecisions, loadJson, parseWorld, readWorldData, schemaErrors
from .schema import PLAN_SCHEMA

DEFAULT_WORLD = "world.yaml"
DEFAULT_DECISIONS = "decisions.json"


@dataclass
class Workspace:
  planPath: Path
  existing: dict | None  # 結構檔還不存在時是 None
  worldName: str
  decisionsName: str
  worldData: dict
  world: World
  decisions: list[dict]
  priorPlans: list[dict]

  @property
  def priorNodes(self) -> list[dict]:
    return [node for prior in self.priorPlans for node in prior["chapters"]]

  def project(self, chapters: list[dict]) -> Project:
    return Project(
      nodes=chapters, priorNodes=self.priorNodes, world=self.world, decisions=self.decisions, worldData=self.worldData,
    )

  def firstChapter(self) -> int:
    return max((node["chapter"] for node in self.priorNodes), default=0) + 1


def loadWorkspace(planPath: Path, priorPaths: list[Path]) -> Workspace:
  existing = None
  if planPath.exists():
    existing = loadJson(planPath)
    errors = schemaErrors(existing, PLAN_SCHEMA)
    # 格式壞掉的檔案判斷不了哪些節點是作者定案的，不交給 LLM 猜作者的意思
    if errors:
      raise DataError(f"{planPath} 格式不對，請先用 ai-story lint 檢查並修好：" + "；".join(errors))
  folder = planPath.parent
  worldName = existing["world"] if existing else DEFAULT_WORLD
  decisionsName = existing["decisions"] if existing else DEFAULT_DECISIONS
  worldData = readWorldData(folder / worldName)
  world = parseWorld(worldData, str(folder / worldName))
  priorPlans = []
  for priorPath in priorPaths:
    prior = loadJson(priorPath)
    priorErrors = schemaErrors(prior, PLAN_SCHEMA)
    if priorErrors:
      raise DataError(f"前面的卷 {priorPath} 格式不對，請先單獨檢查它：" + "；".join(priorErrors))
    priorPlans.append(prior)
  return Workspace(
    planPath=planPath, existing=existing, worldName=worldName, decisionsName=decisionsName,
    worldData=worldData, world=world, decisions=loadDecisions(folder / decisionsName), priorPlans=priorPlans,
  )


def fillRoot(planPath: Path) -> Path:
  return planPath.parent / f"{planPath.stem}.fill"


def backupOrder(name: str) -> tuple[str, int]:
  # 同一秒的第二次備份叫「時間-2」；直接比字串會排在「時間」前面，要拆開比
  parts = name.split("-")
  counter = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 1
  return ("-".join(parts[:2]), counter)


def lastImported(planPath: Path) -> dict[str, dict]:
  root = fillRoot(planPath)
  if not root.exists():
    return {}
  # 被拒絕的匯入沒有寫檔、也沒有 imported.json，只看真的寫進去的最後一次
  records = sorted(root.glob("*/imported.json"), key=lambda path: backupOrder(path.parent.name))
  if not records:
    return {}
  nodes: dict[str, dict] = {}
  for node in loadJson(records[-1]).get("chapters", []):
    nodes.setdefault(node["id"], node)
  return nodes


def lockedNodes(workspace: Workspace) -> dict[str, dict]:
  if workspace.existing is None:
    return {}
  chapters = workspace.existing["chapters"]
  project = workspace.project(chapters)
  unreviewed = lastImported(workspace.planPath)
  memo: dict[str, Any] = {}
  locked = {}
  for node in chapters:
    # 和上一次匯入時一字不差，代表作者還沒動過，是 LLM 寫的內容，要留給 LLM 修正
    if unreviewed.get(node["id"]) == node:
      continue
    authorGiven = node["basis"]["kind"] == "作者"
    approvedByAuthor = node["approved"] and approvalReason(node, project, memo) is not None
    if authorGiven or approvedByAuthor:
      locked.setdefault(node["id"], node)
  return locked
