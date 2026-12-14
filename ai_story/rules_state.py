"""秘密知情、死亡、伏筆（PLAN030、031、040、041）。前面幾卷的事件也算進狀態，但只對本卷報。"""
from __future__ import annotations

from collections import defaultdict

from .findings import Finding
from .loader import Project
from .rules_basic import nodeFinding

ACTOR_FIELDS = ("cast", "abilities_used", "learns", "acts_on", "choices", "resolutions")


def checkSecrets(project: Project) -> list[Finding]:
  secrets = project.world.secrets
  learnedAt: dict[tuple[str, str], int] = {}
  for node in project.allNodes:
    for item in node["learns"]:
      key = (item["who"], item["secret"])
      learnedAt[key] = min(learnedAt.get(key, node["chapter"]), node["chapter"])
  findings = []
  for node in project.nodes:
    uses = [(f"acts_on[{i}]", item["who"], item["secret"]) for i, item in enumerate(node["acts_on"])]
    for i, item in enumerate(node["choices"]):
      uses.extend((f"choices[{i}].knows", item["who"], secret) for secret in item["knows"])
    for where, who, secret in uses:
      # 不存在的秘密由 PLAN002 報
      if secret not in secrets or who in secrets[secret]:
        continue
      # 一章只有一個節點，同一章得知又行動分不出先後，算已得知
      if learnedAt.get((who, secret), node["chapter"] + 1) <= node["chapter"]:
        continue
      findings.append(nodeFinding("PLAN030", node, f"{where}：{who} 依據 {secret} 行動，但在這之前沒有得知"))
  return findings


def checkDeaths(project: Project) -> list[Finding]:
  diedAt: dict[str, int] = {}
  for node in project.allNodes:
    for item in node["state_changes"]:
      if item["change"] == "死亡":
        diedAt.setdefault(item["entity"], node["chapter"])
  findings = []
  for node in project.nodes:
    if node["is_flashback"]:
      continue
    actors = {item["who"] for key in ACTOR_FIELDS for item in node[key]}
    for who in sorted(actors):
      if who in diedAt and diedAt[who] < node["chapter"]:
        findings.append(nodeFinding("PLAN031", node, f"{who} 在第 {diedAt[who]} 章已經死亡，這一章還出場或行動"))
  return findings


def checkThreads(project: Project) -> list[Finding]:
  setupChapters: dict[str, list[int]] = defaultdict(list)
  payoffChapters: dict[str, list[int]] = defaultdict(list)
  for node in project.allNodes:
    for thread in node["setups"]:
      setupChapters[thread].append(node["chapter"])
    for thread in node["payoffs"]:
      payoffChapters[thread].append(node["chapter"])
  findings = []
  for node in project.nodes:
    for thread in node["payoffs"]:
      # 同一章埋下又回收不算錯
      if not any(chapter <= node["chapter"] for chapter in setupChapters[thread]):
        findings.append(nodeFinding("PLAN040", node, f"回收伏筆 {thread}，但在這之前沒有埋下"))
  chapters = sorted(node["chapter"] for node in project.nodes)
  for thread, due in project.world.threads.items():
    # 回收章落在前面幾卷，是那一卷的問題，不在這裡報
    if not isinstance(due, int) or not chapters or not chapters[0] <= due <= chapters[-1]:
      continue
    if any(chapter <= due for chapter in payoffChapters[thread]):
      continue
    target = min((node for node in project.nodes if node["chapter"] >= due), key=lambda node: node["chapter"])
    findings.append(nodeFinding("PLAN041", target, f"伏筆 {thread} 設定在第 {due} 章回收，到這裡還沒回收"))
  return findings
