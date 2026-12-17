"""依答案檔產生語意檢查的結果（SEM000–002）與待核對清單。"""
from __future__ import annotations

from dataclasses import dataclass

from .findings import Finding
from .loader import Project
from .review import Question, buildQuestions, worldNames
from .review_answers import ReviewStore


@dataclass(frozen=True)
class PendingItem:
  chapter: int
  node: str
  key: str
  reason: str


def judgeResolution(question: Question, answer: dict, names: dict[str, str]) -> tuple[Finding | None, str | None]:
  items = answer["candidates"]
  available = [item for item in items if item["status"] == "available"]
  if available:
    means = question.payload["resolution"]["means"]
    parts = [f"{names.get(item['id']) or item['id']}（{item['id']}）當場可用：{item['reason']}" for item in available]
    message = f"{question.key}：用 {means} 解決困境，但 " + "；".join(parts)
    return Finding("SEM001", question.nodeId, question.chapter, message), None
  unknown = [item for item in items if item["status"] == "unknown"]
  if unknown:
    return None, f"{unknown[0]['id']}：{unknown[0]['reason']}"
  return None, None


def judgeChoice(question: Question, answer: dict) -> tuple[Finding | None, str | None]:
  if answer["verdict"] == "not_supported":
    return Finding("SEM002", question.nodeId, question.chapter, f"{question.key}：選擇撐不住：{answer['reason']}"), None
  if answer["verdict"] == "unknown":
    return None, answer["reason"]
  return None, None


def reviewFindings(project: Project, store: ReviewStore) -> tuple[list[Finding], list[PendingItem]]:
  names = worldNames(project.worldData)
  findings: list[Finding] = []
  pending: list[PendingItem] = []
  missing: dict[str, list[Question]] = {}
  for question in buildQuestions(project):
    answer = store.validAnswer(question)
    if answer is None:
      missing.setdefault(question.nodeId, []).append(question)
      continue
    if question.code == "SEM001":
      finding, reason = judgeResolution(question, answer, names)
    else:
      finding, reason = judgeChoice(question, answer)
    if finding is not None:
      findings.append(finding)
    if reason is not None:
      pending.append(PendingItem(question.chapter, question.nodeId, question.key, reason))
  for nodeId, questions in missing.items():
    keys = "、".join(question.key for question in questions)
    findings.append(Finding("SEM000", nodeId, questions[0].chapter, f"語意檢查還沒問過或答案已失效：{keys}"))
  return findings, pending
