"""作者決定紀錄的新增。只由指令寫入，LLM 不碰這個檔案。"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .findings import ACCEPTABLE_CODES
from .loader import DataError, loadJson, loadDecisions

ACCEPT_PATTERN = re.compile(r"^((?:PLAN|SEM)\d{3})@(\S+)$")


def parseAccept(spec: str) -> dict:
  match = ACCEPT_PATTERN.match(spec)
  if not match:
    raise ValueError(f"--accept 的格式是 代號@節點，例如 PLAN010@n-4，收到：{spec}")
  code, node = match.groups()
  return validateAccepts([{"code": code, "node": node}])[0]


def validateAccepts(items: list[dict]) -> list[dict]:
  result = []
  for item in items:
    code, node = item.get("code"), item.get("node")
    if code not in ACCEPTABLE_CODES:
      allowed = "、".join(sorted(ACCEPTABLE_CODES))
      raise ValueError(f"{code} 不能用 --accept 接受，只能接受：{allowed}")
    if not isinstance(node, str) or not node:
      raise ValueError(f"{code} 要指定節點代號")
    result.append({"code": code, "node": node})
  return result


def makeDecisionEntry(number: int, text: str, accepts: list[dict], today: date) -> dict:
  if not text.strip():
    raise ValueError("決定內容不能是空的")
  # 原話照存，不去頭尾空白，避免改動作者說的話
  return {"id": f"d-{number}", "text": text, "date": today.isoformat(), "accepts": accepts}


def addDecision(path: Path, text: str, accepts: list[dict], today: date) -> str:
  # 空白內容要在讀舊檔之前擋下，維持原本的錯誤順序
  if not text.strip():
    raise ValueError("決定內容不能是空的")
  if path.exists():
    loadDecisions(path)  # 先確認舊檔格式正確，避免覆寫掉壞掉但還救得回來的檔案
    data = loadJson(path)
  else:
    data = {"next_id": 1, "decisions": []}
  # 號碼另外記在 next_id：作者手動刪掉最後一條後，不能再發出同一個號碼
  entry = makeDecisionEntry(data["next_id"], text, accepts, today)
  newId = entry["id"]
  if newId in {decision["id"] for decision in data["decisions"]}:
    raise DataError(f"{path} 的 next_id 和現有的 {newId} 重複，請手動修正 next_id")
  data["decisions"].append(entry)
  data["next_id"] += 1
  path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
  return newId
