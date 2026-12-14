"""結構檔與作者決定紀錄的 schema。列舉值沿用 AI_Novel_Writing 的 novel/schemas.py。"""
from __future__ import annotations

from typing import Any

EXTERNAL_CHANGES = ("關係", "物品", "位置", "身體", "地位", "知識")
STATE_CHANGES = ("死亡", "受傷", "復原", "取得", "失去", "其他")
CHOICE_KINDS = ("幫助對立的一方", "背叛", "倒戈", "放手", "違約", "替人說謊", "救敵人")
BASIS_KINDS = ("作者", "設定庫", "推導", "AI提案")

Schema = dict[str, Any]


def obj(props: dict[str, Schema]) -> Schema:
  # 所有欄位必填、不准多欄位：LLM 多塞或少填的欄位都要被擋下
  return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def string(enum: tuple[str, ...] | None = None) -> Schema:
  schema: Schema = {"type": "string"}
  if enum:
    schema["enum"] = list(enum)
  return schema


def array(items: Schema) -> Schema:
  return {"type": "array", "items": items}


STRINGS = array(string())

NODE_SCHEMA = obj({
  "chapter": {"type": "integer", "minimum": 1},
  "id": string(),
  "summary": string(),
  "basis": obj({"kind": string(BASIS_KINDS), "refs": STRINGS}),
  "approved": {"type": "boolean"},
  "changes": array(obj({"kind": string(EXTERNAL_CHANGES), "entity": string(), "detail": string()})),
  "arc": array(obj({"character": string(), "from": string(), "to": string()})),
  "cast": array(obj({"who": string(), "where": string()})),
  "introduces": STRINGS,
  "abilities_used": array(obj({"who": string(), "ability": string(), "witnesses": STRINGS})),
  "learns": array(obj({"who": string(), "secret": string()})),
  "acts_on": array(obj({"who": string(), "secret": string()})),
  "state_changes": array(obj({"entity": string(), "change": string(STATE_CHANGES), "detail": string()})),
  "setups": STRINGS,
  "payoffs": STRINGS,
  "choices": array(obj({
    "who": string(),
    "kind": string(CHOICE_KINDS),
    "choice": string(),
    "cause_ref": string(),
    "knows": STRINGS,
  })),
  "resolutions": array(obj({"who": string(), "obstacle": string(), "means": string(), "setup_ref": string()})),
  "time": obj({"after_days": {"type": "integer"}, "lasts_days": {"type": "integer"}}),
  "deadline_refs": array(obj({"deadline": string(), "days_left": {"type": "integer"}})),
  "is_flashback": {"type": "boolean"},
})

PLAN_SCHEMA = obj({
  "schema": {"const": "plan/1"},
  "title": string(),
  "world": string(),
  "decisions": string(),
  "chapters": array(NODE_SCHEMA),
})

DECISIONS_SCHEMA = obj({
  "next_id": {"type": "integer", "minimum": 1},
  "decisions": array(obj({
    "id": string(),
    "text": string(),
    "date": string(),
    "accepts": array(obj({"code": string(), "node": string()})),
  })),
})
