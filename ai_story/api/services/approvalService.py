"""同意節點（結構檔規格第 4 節）與連帶更新（API 規格第 4.4 節）。"""
from __future__ import annotations

import copy
from collections import Counter
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...approval import approvalReason
from ...loader import Project, parseWorld
from ..errors import ApiError
from ..models import Volume, Work, utcNow
from .decisionService import decisionToDict, recordDecision
from .lintService import workDecisions


@dataclass
class ApprovalOutcome:
  decisionId: str
  node: dict
  cascaded: list[dict]


def cascadeApprovals(project: Project) -> list[str]:
  # 只動推導節點：它們原本只因「源頭還沒同意」而等待，源頭同意後就是已同意節點的必然結果
  # 被改的節點本身原因是 None，改了也不影響其他節點的原因，依章號跑一遍共用 memo 即可
  memo: dict = {}
  changed = []
  for node in sorted(project.nodes, key=lambda item: item["chapter"]):
    if node["basis"]["kind"] != "推導" or node["approved"]:
      continue
    if approvalReason(node, project, memo) is None:
      node["approved"] = True
      changed.append(node["id"])
  return changed


def approveNode(session: Session, work: Work, volumeNumber: int, nodeId: str, text: str, today: date) -> ApprovalOutcome:
  volumes = list(session.scalars(select(Volume).where(Volume.work_id == work.id).order_by(Volume.number)))
  # 在複本上改，全部成功才賦值回去：JSON 欄位不追蹤就地修改，中途失敗也不會留下半套
  plans = {volume.number: copy.deepcopy(volume.plan) for volume in volumes}
  if volumeNumber not in plans:
    raise ApiError(404, "not_found", "找不到這一卷")
  volumeOfNode = {}
  priorNodes, nodes = [], []
  for number, plan in plans.items():
    for node in plan["chapters"]:
      volumeOfNode[id(node)] = number
      (priorNodes if number < volumeNumber else nodes).append(node)
  project = Project(nodes=nodes, priorNodes=priorNodes, world=parseWorld(work.world, "world"), decisions=workDecisions(session, work))

  # 同意的判斷以節點代號為鍵；代號重複時會把不同節點的狀態混在一起，可能連帶改掉需要同意的節點
  counts = Counter(node["id"] for node in project.allNodes)
  duplicates = sorted(nodeId for nodeId, count in counts.items() if count > 1)
  if duplicates:
    raise ApiError(409, "conflict", f"節點代號重複（{'、'.join(duplicates)}），請先修正再同意")

  target = next((node for node in plans[volumeNumber]["chapters"] if node["id"] == nodeId), None)
  if target is None:
    raise ApiError(404, "not_found", "找不到這個節點")
  # 先判斷需不需要同意：作者自己寫的節點本來就是 approved: true，該回「不需要同意」而不是「已經同意過」
  if approvalReason(target, project) is None:
    raise ApiError(409, "conflict", "這個節點不需要同意")
  if target["approved"]:
    raise ApiError(409, "conflict", "這個節點已經同意過")

  decision = recordDecision(session, work, text, [], today)
  target["approved"] = True
  target["basis"]["refs"] = target["basis"]["refs"] + [decision.code]
  waiting = [node for node in project.nodes if not node["approved"]]
  cascadeApprovals(project)
  # 用前後狀態比對找出被連帶改的節點，不靠節點代號：不同卷可能用了相同代號
  cascaded = [
    {"volume": volumeOfNode[id(node)], "node": node["id"]}
    for node in sorted(waiting, key=lambda item: item["chapter"]) if node["approved"]
  ]

  touched = {volumeNumber} | {item["volume"] for item in cascaded}
  for volume in volumes:
    if volume.number in touched:
      volume.plan = plans[volume.number]
      volume.version += 1
      volume.updated_at = utcNow()
  return ApprovalOutcome(decisionId=decision.code, node=target, cascaded=cascaded)
