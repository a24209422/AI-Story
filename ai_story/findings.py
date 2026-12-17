"""lint 結果的資料形狀與各規則的嚴重程度。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
  code: str
  node: str  # 空字串＝整份檔案的問題
  chapter: int  # 0＝整份檔案的問題
  message: str


ERROR = "error"
WARNING = "warning"

DRAFT_SEVERITY = {
  "PLAN001": ERROR, "PLAN002": ERROR, "PLAN003": ERROR, "PLAN004": ERROR,
  "PLAN005": WARNING, "PLAN006": ERROR,
  "PLAN010": WARNING, "PLAN011": WARNING, "PLAN012": WARNING,
  "PLAN020": WARNING, "PLAN021": WARNING,
  "PLAN030": ERROR, "PLAN031": ERROR,
  "PLAN040": WARNING, "PLAN041": WARNING,
  "SEM000": WARNING, "SEM001": WARNING, "SEM002": WARNING,
}

# 閘門模式把「AI 提案未同意」與「語意檢查沒問過」升級成錯誤，其餘和草稿相同
GATE_SEVERITY = {**DRAFT_SEVERITY, "PLAN005": ERROR, "SEM000": ERROR}

ACCEPTABLE_CODES = frozenset(
  code for code in DRAFT_SEVERITY if DRAFT_SEVERITY[code] == WARNING and GATE_SEVERITY[code] == WARNING
)
