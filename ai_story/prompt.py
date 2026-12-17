"""產生交給 LLM 的 prompt：請它依作者決定與設定庫寫出或修正一卷結構檔。"""
from __future__ import annotations

import json
from pathlib import Path

from .lint import runLint
from .loader import DataError
from .report import LABELS, formatLine
from .findings import ERROR
from .schema import BASIS_KINDS, CHOICE_KINDS, EXTERNAL_CHANGES, STATE_CHANGES
from .workspace import Workspace, loadWorkspace, lockedNodes


def joined(values: tuple[str, ...]) -> str:
  return "、".join(values)


# 欄位說明和 schema 分開寫，由測試確認每個欄位都有說明；列舉值直接取自 schema，不另外抄一份
FIELD_DOCS = {
  "chapter": "章號，整數；全書連續、不重複，一章只有一個節點",
  "id": "節點代號，n- 加流水號（例如 n-5）；全書不重複，既有節點的代號不要改",
  "summary": "一句話寫這章發生的事，給人讀",
  "basis": f"這一章的來源，{{\"kind\": 來源, \"refs\": 代號陣列}}；kind 只能是：{joined(BASIS_KINDS)}（用法見下一節）",
  "approved": "作者是否同意；需要同意的節點一律填 false，其他填 true（見下一節）",
  "changes": f"這一章造成的外在改變，[{{\"kind\", \"entity\", \"detail\"}}]；kind 只能是：{joined(EXTERNAL_CHANGES)}；entity 填設定庫代號；不能是空陣列",
  "arc": "角色弧光，[{\"character\": 角色代號, \"from\": 原本, \"to\": 變成}]",
  "cast": "出場角色與所在地點，[{\"who\": 角色代號, \"where\": 地點代號或空字串}]",
  "introduces": "這一章讓讀者第一次看到的手段（能力、物品、人脈、知識）的設定庫代號",
  "abilities_used": "用到的能力，[{\"who\", \"ability\", \"witnesses\": 目擊者代號陣列}]",
  "learns": "誰在這章得知哪個秘密，[{\"who\": 角色代號, \"secret\": 秘密代號}]",
  "acts_on": "誰依據哪個秘密行動，[{\"who\", \"secret\"}]；行動前必須已經得知",
  "state_changes": f"[{{\"entity\", \"change\", \"detail\"}}]；change 只能是：{joined(STATE_CHANGES)}；entity 填設定庫代號",
  "setups": "這章埋下的伏筆，只能填設定庫 threads 的代號",
  "payoffs": "這章回收的伏筆，只能填設定庫 threads 的代號",
  "choices": f"角色轉向的選擇，[{{\"who\", \"kind\", \"choice\": 一句話, \"cause_ref\": 讓角色這樣選的那件事所在的前面節點代號, \"knows\": 這個選擇依據的秘密代號陣列}}]；kind 只能是：{joined(CHOICE_KINDS)}",
  "resolutions": "解決困境的手段，[{\"who\", \"obstacle\": 一句話, \"means\": 手段的設定庫代號, \"setup_ref\": 讀者第一次看到這個手段的前面節點代號}]",
  "time": "{\"after_days\": 距上一章幾天, \"lasts_days\": 這章持續幾天}；沒交代就填 -1",
  "deadline_refs": "[{\"deadline\", \"days_left\"}]；沒有就給空陣列",
  "is_flashback": "這一章是不是回憶",
}

RULE_DOCS = {
  "PLAN001": "格式不符：每個欄位都要有、不能多欄位、列舉值只能用上面列的",
  "PLAN002": "引用了不存在的代號（設定庫、節點、作者決定）",
  "PLAN003": "節點代號或章號重複（包括和前幾卷重複）",
  "PLAN004": "basis 不完整：作者、設定庫、推導的 refs 不能空；不需要同意的節點 approved 要是 true",
  "PLAN005": "需要作者同意的節點還沒同意（這是預期的，交給作者審，不用修）",
  "PLAN006": "changes 是空的：每一章都要讓外在世界改變一件事",
  "PLAN030": "角色依據秘密行動，但在這之前沒有得知",
  "PLAN031": "角色死亡之後還出場或行動（回憶除外）",
}

BASIS_GUIDE = """- 作者：作者決定裡明確說過的事；refs 填作者決定代號（d-…），至少一個。
- 設定庫：world.yaml 已經定案的設定直接推出；refs 填設定庫代號，至少一個。
- 推導：由前面節點必然推出的結果；refs 填前面的節點代號，至少一個。
- AI提案：作者沒說、你為了補足因果自己加的事；refs 可以空。

需要作者同意的節點（approved 一律填 false，交給作者審）：
1. kind 是 AI提案。
2. kind 是推導，但這一章有 choices 或 introduces（新的決定或新的手段不是必然結果）。
3. kind 是推導，而 refs 指到的節點還沒同意。

不要把自己編的事標成「作者」或「推導」來跳過同意；作者會逐條檢查。"""


def formatWorld(workspace: Workspace) -> str:
  data = workspace.worldData
  lines = ["角色、物品、地點等："]
  lines += [f"- {item['id']}（{item.get('type', '')}）{item.get('name', '')}" for item in data.get("entities") or []]
  lines.append("秘密（known_by＝一開始就知道的角色）：")
  lines += [
    f"- {item['id']}：{item.get('text', '')}；known_by：{joined(tuple(item.get('known_by') or [])) or '無'}"
    for item in data.get("secrets") or []
  ]
  lines.append("伏筆（payoff_chapter＝預定回收的章）：")
  lines += [f"- {item['id']}：{item.get('text', '')}；payoff_chapter：{item.get('payoff_chapter')}" for item in data.get("threads") or []]
  return "\n".join(lines)


def jsonBlock(data) -> str:
  return "```json\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n```"


def buildPrompt(planPath: Path, priorPaths: list[Path], chapterCount: int | None) -> str:
  workspace = loadWorkspace(planPath, priorPaths)
  if not workspace.decisions:
    raise DataError("還沒有任何作者決定：請先用 ai-story decide 記下想法，再產生 prompt")
  existing = workspace.existing
  errors = []
  if existing is not None:
    errors = runLint(workspace.project(existing["chapters"]), False).errors
  if existing is None:
    task = "請寫出這一卷結構檔的第一版。"
  elif errors:
    task = "目前版本有 lint 錯誤，請修正這些錯誤，其他地方盡量不要動。"
  else:
    task = "目前版本沒有錯誤，請依作者決定補完或修改。"

  first = workspace.firstChapter()
  scope = f"本卷從第 {first} 章開始" + (f"，共 {chapterCount} 章。" if chapterCount else "，章數由你決定。")
  sections = [
    "# 任務",
    "你要替一部小說寫「結構檔」：一章一個節點，用代號記錄每章發生什麼、誰知道什麼、伏筆與因果。"
    "結構檔會用固定規則自動檢查，所以格式與代號必須精確。",
    task,
    scope,
    "# 作者決定",
    "\n".join(f"- {item['id']}：{item['text']}" for item in workspace.decisions),
    "# 設定庫",
    "只能使用下面列出的代號；不要自己新增角色、物品、地點、秘密或伏筆的代號，"
    "需要新設定時，在 summary 裡說明，交給作者加進設定庫。",
    formatWorld(workspace),
  ]
  if workspace.priorPlans:
    sections += ["# 前面幾卷的節點（只當背景，不要修改）", jsonBlock(workspace.priorNodes)]
  if existing is not None:
    locked = lockedNodes(workspace)
    sections += [
      "# 目前版本",
      jsonBlock({"title": existing["title"], "chapters": existing["chapters"]}),
      "不能修改的節點（作者定案，必須原封不動保留，包括章號）：" + ("、".join(locked) or "無"),
    ]
    if errors:
      sections += ["# 目前的 lint 錯誤", "\n".join(formatLine(item, LABELS[ERROR]) for item in errors)]
  sections += [
    "# 節點欄位",
    "每個節點都要有下面全部欄位，不能多也不能少；沒有內容就給空陣列。",
    "\n".join(f"- {name}：{doc}" for name, doc in FIELD_DOCS.items()),
    "# 來源（basis）與作者同意",
    BASIS_GUIDE,
    "# 會被擋下的錯誤",
    "\n".join(f"- {code}：{doc}" for code, doc in RULE_DOCS.items()),
    "# 回覆格式",
    '只回覆一段 JSON，不要其他說明：{"title": 這一卷的標題, "chapters": [節點, ...]}',
  ]
  return "\n\n".join(sections) + "\n"
