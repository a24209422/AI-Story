"""作者決定紀錄的新增。只由指令寫入，LLM 不碰這個檔案。"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .findings import ACCEPTABLE_CODES
from .loader import DataError, loadJson, loadDecisions

ACCEPT_PATTERN = re.compile(r"^(PLAN\d{3})@(\S+)$")


def parseAccept(spec: str) -> dict:
  match = ACCEPT_PATTERN.match(spec)
  if not match:
    raise ValueError(f"--accept 的格式是 代號@節點，例如 PLAN010@n-4，收到：{spec}")
  code, node = match.groups()
  if code not in ACCEPTABLE_CODES:
    allowed = "、".join(sorted(ACCEPTABLE_CODES))
    raise ValueError(f"{code} 不能用 --accept 接受，只能接受：{allowed}")
  return {"code": code, "node": node}


def addDecision(path: Path, text: str, accepts: list[dict], today: date) -> str:
  if not text.strip():
    raise ValueError("決定內容不能是空的")
  if path.exists():
    loadDecisions(path)  # 先確認舊檔格式正確，避免覆寫掉壞掉但還救得回來的檔案
    data = loadJson(path)
  else:
    data = {"next_id": 1, "decisions": []}
  # 號碼另外記在 next_id：作者手動刪掉最後一條後，不能再發出同一個號碼
  newId = f"d-{data['next_id']}"
  if newId in {decision["id"] for decision in data["decisions"]}:
    raise DataError(f"{path} 的 next_id 和現有的 {newId} 重複，請手動修正 next_id")
  # 原話照存，不去頭尾空白，避免改動作者說的話
  data["decisions"].append({"id": newId, "text": text, "date": today.isoformat(), "accepts": accepts})
  data["next_id"] += 1
  path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
  return newId
