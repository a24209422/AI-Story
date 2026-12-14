"""鋪墊與原因的位置（PLAN010–012、PLAN020–021）。"""
from __future__ import annotations

from .findings import Finding
from .loader import Project
from .rules_basic import nodeFinding


def showsMeans(node: dict, means: str) -> bool:
  if means in node["introduces"]:
    return True
  if any(item["ability"] == means for item in node["abilities_used"]):
    return True
  return any(item["change"] == "取得" and item["entity"] == means for item in node["state_changes"])


def checkSetups(project: Project) -> list[Finding]:
  nodesById = project.nodesById
  findings = []
  for node in project.nodes:
    for i, item in enumerate(node["resolutions"]):
      where = f"resolutions[{i}]"
      ref = item["setup_ref"]
      if not ref:
        if node["chapter"] != 1:
          findings.append(nodeFinding("PLAN012", node, f"{where}：用 {item['means']} 解決困境，卻沒有指出在哪一章鋪墊"))
        continue
      # 不存在的代號已由 PLAN002 報過，這裡不重複
      source = nodesById.get(ref)
      if source is None:
        continue
      if source["chapter"] >= node["chapter"]:
        findings.append(nodeFinding("PLAN010", node, f"{where}：鋪墊 {ref} 在第 {source['chapter']} 章，不在這一章之前"))
      elif not showsMeans(source, item["means"]):
        findings.append(nodeFinding("PLAN011", node, f"{where}：鋪墊 {ref} 沒有讓 {item['means']} 出場"))
  return findings


def checkCauses(project: Project) -> list[Finding]:
  nodesById = project.nodesById
  findings = []
  for node in project.nodes:
    for i, item in enumerate(node["choices"]):
      where = f"choices[{i}]"
      source = nodesById.get(item["cause_ref"])
      if source is None:
        continue
      if source["chapter"] >= node["chapter"]:
        findings.append(nodeFinding("PLAN020", node, f"{where}：原因 {source['id']} 在第 {source['chapter']} 章，不在這一章之前"))
      elif not source["changes"]:
        findings.append(nodeFinding("PLAN021", node, f"{where}：原因 {source['id']} 沒有外在改變，撐不起這個選擇"))
  return findings
