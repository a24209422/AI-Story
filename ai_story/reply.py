"""匯入 LLM 的回覆：抽出結構檔、擋下改到作者定案的內容、不讓 LLM 自己同意。"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .approval import approvalReason
from .loader import DataError, Project, readText, schemaErrors
from .schema import PLAN_SCHEMA
from .workspace import Workspace, fillRoot, loadWorkspace, lockedNodes

FENCE = re.compile(r"```[a-zA-Z]*\s*\n(.*?)```", re.DOTALL)


@dataclass
class ImportOutcome:
  backupDir: Path
  written: bool = False
  schemaErrors: list[str] = field(default_factory=list)
  violations: list[str] = field(default_factory=list)
  revoked: list[str] = field(default_factory=list)
  project: Project | None = None


def extractJson(text: str) -> dict:
  # LLM 常在 JSON 前後加說明文字，依序試程式碼區塊、整段、第一個 { 到最後一個 }
  candidates = [match.group(1) for match in FENCE.finditer(text)] + [text]
  start, end = text.find("{"), text.rfind("}")
  if start != -1 and end > start:
    candidates.append(text[start:end + 1])
  for candidate in candidates:
    try:
      data = json.loads(candidate)
    except json.JSONDecodeError:
      continue
    if isinstance(data, dict):
      return data
  raise DataError("LLM 的回覆裡找不到完整的 JSON 物件，請確認回覆有整份結構檔")


def newBackupDir(root: Path, now: datetime) -> Path:
  stamp = now.strftime("%Y%m%d-%H%M%S")
  backupDir = root / stamp
  counter = 2
  # 同一秒內匯入兩次也不能蓋掉前一次的備份
  while backupDir.exists():
    backupDir = root / f"{stamp}-{counter}"
    counter += 1
  backupDir.mkdir(parents=True)
  return backupDir


def makeBackup(planPath: Path, replyText: str, now: datetime) -> Path:
  backupDir = newBackupDir(fillRoot(planPath), now)
  (backupDir / "reply.txt").write_text(replyText, encoding="utf-8")
  if planPath.exists():
    shutil.copyfile(planPath, backupDir / "original.json")
  return backupDir


def buildPlan(workspace: Workspace, data: dict) -> dict:
  existingTitle = workspace.existing["title"] if workspace.existing else workspace.planPath.stem
  # 路徑欄位一律由程式填，LLM 動不到要讀哪個設定庫、哪份決定紀錄
  return {
    "schema": "plan/1",
    "title": data.get("title", existingTitle),
    "world": workspace.worldName,
    "decisions": workspace.decisionsName,
    "chapters": data.get("chapters"),
  }


def revokeApprovals(project: Project, lockedIds: set[str]) -> list[str]:
  memo: dict[str, Any] = {}
  revoked = []
  # 依章號由前往後改：前面的節點改成未同意後，由它推導的節點算出來的理由才會跟著變
  for node in sorted(project.nodes, key=lambda item: item["chapter"]):
    if node["id"] in lockedIds or not node["approved"]:
      continue
    if approvalReason(node, project, memo) is not None:
      node["approved"] = False
      revoked.append(node["id"])
  return revoked


def importReply(replyPath: Path, planPath: Path, priorPaths: list[Path], now: datetime) -> ImportOutcome:
  workspace = loadWorkspace(planPath, priorPaths)
  replyText = readText(replyPath)
  outcome = ImportOutcome(backupDir=makeBackup(planPath, replyText, now))
  plan = buildPlan(workspace, extractJson(replyText))
  outcome.schemaErrors = schemaErrors(plan, PLAN_SCHEMA)
  if outcome.schemaErrors:
    return outcome
  locked = lockedNodes(workspace)
  newById: dict[str, dict] = {}
  for node in plan["chapters"]:
    newById.setdefault(node["id"], node)
  outcome.violations = [nodeId for nodeId, node in locked.items() if newById.get(nodeId) != node]
  if outcome.violations:
    return outcome
  project = workspace.project(plan["chapters"])
  outcome.revoked = revokeApprovals(project, set(locked))
  text = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
  planPath.write_text(text, encoding="utf-8")
  # 下一輪靠這份判斷哪些節點作者還沒動過
  (outcome.backupDir / "imported.json").write_text(text, encoding="utf-8")
  outcome.written = True
  outcome.project = project
  return outcome
