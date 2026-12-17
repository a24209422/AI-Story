"""語意檢查的答案檔讀寫，以及逐題核對 LLM 的答案。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .loader import DataError, loadJson, schemaErrors
from .review import Question

REVIEW_SCHEMA_ID = "review/1"
RESOLUTION_STATUSES = ("irrelevant", "blocked", "available", "unknown")
CHOICE_VERDICTS = ("supported", "not_supported", "unknown")

REVIEW_FILE_SCHEMA = {
  "type": "object",
  "properties": {
    "schema": {"const": REVIEW_SCHEMA_ID},
    "prior": {"type": "array", "items": {"type": "string"}},
    "asked": {"type": "object", "additionalProperties": {"type": "string"}},
    "answers": {
      "type": "object",
      "additionalProperties": {
        "type": "object",
        "properties": {"hash": {"type": "string"}, "answer": {"type": "object"}},
        "required": ["hash", "answer"],
        "additionalProperties": False,
      },
    },
  },
  "required": ["schema", "prior", "asked", "answers"],
  "additionalProperties": False,
}


@dataclass
class ReviewStore:
  path: Path
  exists: bool
  prior: list[str]
  asked: dict[str, str] = field(default_factory=dict)
  answers: dict[str, dict] = field(default_factory=dict)

  def validAnswer(self, question: Question) -> dict | None:
    entry = self.answers.get(question.key)
    if entry is None or entry["hash"] != question.hash:
      return None
    # 答案檔允許作者手改，改壞的答案當作沒問過，下次重問，不讓拼錯的值被當成通過
    if checkAnswer(question, entry["answer"]) is not None:
      return None
    return entry["answer"]


def reviewPath(planPath: Path) -> Path:
  return planPath.parent / f"{planPath.stem}.review.json"


def reviewBackupRoot(planPath: Path) -> Path:
  return planPath.parent / f"{planPath.stem}.review"


def priorNames(priorPaths: list[Path]) -> list[str]:
  return sorted(path.name for path in priorPaths)


def describePrior(names: list[str]) -> str:
  return " ".join(f"--prior {name}" for name in names) if names else "沒有 --prior"


def loadStore(planPath: Path, priorPaths: list[Path]) -> ReviewStore:
  path = reviewPath(planPath)
  current = priorNames(priorPaths)
  if not path.exists():
    return ReviewStore(path=path, exists=False, prior=current)
  data = loadJson(path)
  errors = schemaErrors(data, REVIEW_FILE_SCHEMA)
  if errors:
    raise DataError(f"{path} 的格式不對：" + "；".join(errors))
  recorded = sorted(data["prior"])
  # 候選清單會用到前幾卷，前幾卷不同時雜湊值全部對不上，作者沒改東西卻會被擋
  if recorded != current:
    raise DataError(
      f"{path} 是用 {describePrior(recorded)} 問的，這次也要給同樣的 --prior；要換前幾卷，請刪掉答案檔重新問"
    )
  return ReviewStore(path=path, exists=True, prior=recorded, asked=data["asked"], answers=data["answers"])


def saveStore(store: ReviewStore) -> None:
  data = {"schema": REVIEW_SCHEMA_ID, "prior": store.prior, "asked": store.asked, "answers": store.answers}
  store.path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
  store.exists = True


def textField(item: dict, name: str) -> str | None:
  # 省略的欄位當作空字串；型別不對時回傳 None 讓呼叫端作廢
  value = item.get(name, "")
  return value if isinstance(value, str) else None


def checkEvidence(question: Question, sourceId: str, quote: str, sourceField: str) -> str | None:
  if sourceId not in question.quotable:
    return f"{sourceField} {sourceId or '（空白）'} 不是這一題附上的節點或秘密"
  text = quote.strip()
  if not text:
    return "quote 是空的"
  if text not in question.quotable[sourceId]:
    return f"quote「{text}」不是 {sourceId} 的原文"
  return None


def checkResolution(question: Question, answer: dict) -> str | None:
  items = answer.get("candidates")
  if not isinstance(items, list):
    return "candidates 不是陣列"
  seen: set[str] = set()
  for item in items:
    if not isinstance(item, dict):
      return "candidates 的每一項都要是物件"
    candidateId = item.get("id")
    if candidateId not in question.candidateIds:
      return f"{candidateId} 不在候選清單"
    if candidateId in seen:
      return f"{candidateId} 答了不只一次"
    seen.add(candidateId)
    status = item.get("status")
    if status not in RESOLUTION_STATUSES:
      return f"{candidateId} 的 status 只能是 {'、'.join(RESOLUTION_STATUSES)}"
    fields = {name: textField(item, name) for name in ("blocked_by", "quote", "reason")}
    if None in fields.values():
      return f"{candidateId} 的 blocked_by、quote、reason 要是文字"
    if status == "blocked":
      problem = checkEvidence(question, fields["blocked_by"], fields["quote"], "blocked_by")
      if problem:
        return f"{candidateId}：{problem}"
    elif not fields["reason"].strip():
      return f"{candidateId} 是 {status}，reason 不能空白"
  missing = [candidateId for candidateId in question.candidateIds if candidateId not in seen]
  if missing:
    return "這些候選沒有作答：" + "、".join(missing)
  return None


def checkChoice(question: Question, answer: dict) -> str | None:
  verdict = answer.get("verdict")
  if verdict not in CHOICE_VERDICTS:
    return f"verdict 只能是 {'、'.join(CHOICE_VERDICTS)}"
  fields = {name: textField(answer, name) for name in ("source", "quote", "reason")}
  if None in fields.values():
    return "source、quote、reason 要是文字"
  if verdict == "supported":
    return checkEvidence(question, fields["source"], fields["quote"], "source")
  if not fields["reason"].strip():
    return f"verdict 是 {verdict}，reason 不能空白"
  return None


def checkAnswer(question: Question, answer: Any) -> str | None:
  if not isinstance(answer, dict):
    return "答案要是物件"
  if question.code == "SEM001":
    return checkResolution(question, answer)
  return checkChoice(question, answer)
