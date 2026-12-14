"""判斷節點需不需要作者同意（規格第 4 節）。"""
from __future__ import annotations

from .loader import Project

PROPOSAL = "AI提案"
DERIVED_WITH_NEW = "推導帶新選擇或新手段"
DERIVED_FROM_UNAPPROVED = "由未同意的節點推導"


def approvalReason(node: dict, project: Project, memo: dict[str, str | None] | None = None) -> str | None:
  if memo is None:
    memo = {}
  if node["id"] not in memo:
    nodesById = project.nodesById
    # 依章號由前往後先算好前面各章，計算時只查表不遞迴；長篇的推導鏈一路串幾百章也不會超過遞迴上限
    for other in project.allNodes:
      if other["chapter"] >= node["chapter"]:
        break
      if other["id"] not in memo:
        memo[other["id"]] = computeReason(other, nodesById, memo)
    memo[node["id"]] = computeReason(node, nodesById, memo)
  return memo[node["id"]]


def computeReason(node: dict, nodesById: dict[str, dict], memo: dict[str, str | None]) -> str | None:
  basis = node["basis"]
  if basis["kind"] == "AI提案":
    return PROPOSAL
  if basis["kind"] != "推導":
    return None
  # 新的選擇或新手段不是「必然結果」，不讓 AI 標成推導來跳過同意
  if node["choices"] or node["introduces"]:
    return DERIVED_WITH_NEW
  for ref in basis["refs"]:
    source = nodesById.get(ref)
    # 只看章號在前面的節點：章號嚴格遞減，循環參照也一定會停
    if source is None or source["chapter"] >= node["chapter"]:
      continue
    if memo.get(source["id"]) is not None and not source["approved"]:
      return DERIVED_FROM_UNAPPROVED
  return None
