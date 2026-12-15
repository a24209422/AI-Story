"""作者決定：發號、冪等雜湊。"""
from __future__ import annotations

import hashlib
import json
from datetime import date

from sqlalchemy.orm import Session

from ...decisions import makeDecisionEntry
from ..models import Decision, Work, utcNow


def requestHashOf(text: str, accepts: list[dict]) -> str:
  # accepts 先排序：同樣的接受項目換個順序送，仍算同一個請求
  ordered = sorted(accepts, key=lambda item: (item["code"], item["node"]))
  content = json.dumps({"text": text, "accepts": ordered}, ensure_ascii=False, sort_keys=True)
  return hashlib.sha256(content.encode("utf-8")).hexdigest()


def recordDecision(
  session: Session, work: Work, text: str, accepts: list[dict], today: date,
  idempotencyKey: str | None = None, requestHash: str | None = None,
) -> Decision:
  number = work.next_decision_id
  entry = makeDecisionEntry(number, text, accepts, today)
  decision = Decision(
    work_id=work.id, number=number, code=entry["id"], text=entry["text"], date=entry["date"],
    accepts=entry["accepts"], idempotency_key=idempotencyKey, request_hash=requestHash,
  )
  session.add(decision)
  # 號碼只增不減，和指令的 next_id 同一個規則
  work.next_decision_id = number + 1
  work.updated_at = utcNow()
  return decision


def decisionToDict(decision: Decision) -> dict:
  return {"id": decision.code, "text": decision.text, "date": decision.date, "accepts": decision.accepts}
