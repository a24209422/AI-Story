"""產生語意檢查的 prompt：把還沒有有效答案的題目打包成一份，交給 LLM 作答。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .findings import Finding
from .lint import runLint
from .loader import DataError, loadProject
from .review import Question, buildQuestions
from .review_answers import loadStore, priorNames, saveStore

# 題目太多時 LLM 容易前面仔細、後面敷衍，一份只放這麼多題
MAX_QUESTIONS = 10

ROLE = "你是小說劇情的審稿員。只回答下面的題目，不改結構檔，不補造結構檔裡沒有的手段或事件。"

RESOLUTION_RULES = """## SEM001 解法太方便：怎麼答

題目附上解決困境的節點、鋪墊節點，以及程式整理的候選手段清單（這一章之前出現過、角色可能用得上的物品、能力、秘密與同場的人）。對候選清單的每一項，回答一種 status：

- `irrelevant`：對這個阻礙根本沒用。填 `reason`。
- `blocked`：原本可能有用，但當場有具體情況讓它失效。`blocked_by` 填寫明這個情況的節點代號，`quote` 從該節點的 summary 逐字複製那句話。
- `available`：當場可用，而且能比題目裡的解法更直接解決問題。填 `reason`。
- `unknown`：資料不足以判斷。`reason` 寫缺哪一環。

角色沒想到、沒用、沒等，或作者交代「不能用」，本身都不能當作失效的依據。"""

CHOICE_RULES = """## SEM002 選擇撐不住：怎麼答

題目附上做選擇的節點、原因節點（cause），以及角色當時知道的秘密與得知的地方。判斷這個原因加上他當時知道的事，足不足以讓他做這個選擇，回答一種 verdict：

- `supported`：撐得起來。`source` 填撐起選擇的那段文字所在的節點代號或秘密代號，`quote` 從那裡逐字複製。
- `not_supported`：撐不起來。`reason` 寫缺了什麼。
- `unknown`：資料不足以判斷。`reason` 寫缺哪一環。"""

OUTPUT_FORMAT = """## 回覆格式

只回一段 JSON，依題目代號作答，每題一筆，不要漏題、不要多答。`quote` 必須從題目附上的文字逐字複製。

```json
{"answers": [
  {"question": "（SEM001 題目代號）", "candidates": [
    {"id": "（候選代號）", "status": "blocked", "blocked_by": "（節點代號）", "quote": "（從該節點 summary 逐字複製）", "reason": ""},
    {"id": "（另一個候選代號）", "status": "irrelevant", "blocked_by": "", "quote": "", "reason": "（為什麼沒用）"}
  ]},
  {"question": "（SEM002 題目代號）", "verdict": "supported", "source": "（節點或秘密代號）", "quote": "（逐字複製）", "reason": ""}
]}
```"""


@dataclass
class ReviewPromptOutcome:
  text: str | None
  asked: list[str] = field(default_factory=list)
  remaining: int = 0
  lintErrors: list[Finding] = field(default_factory=list)


def formatQuestion(question: Question) -> str:
  block = json.dumps(question.payload, ensure_ascii=False, indent=2)
  return f"### {question.key}\n\n{question.payload['question']}\n\n```json\n{block}\n```"


def buildReviewPrompt(planPath: Path, priorPaths: list[Path]) -> ReviewPromptOutcome:
  if not planPath.exists():
    raise DataError(f"找不到 {planPath}，請先寫好結構檔")
  project, schemaFindings = loadProject(planPath, priorPaths)
  if project is None:
    return ReviewPromptOutcome(text=None, lintErrors=schemaFindings)
  lintResult = runLint(project, False)
  if lintResult.errors:
    return ReviewPromptOutcome(text=None, lintErrors=lintResult.errors)
  store = loadStore(planPath, priorPaths)
  unanswered = [question for question in buildQuestions(project) if store.validAnswer(question) is None]
  if not unanswered:
    return ReviewPromptOutcome(text=None)
  batch = unanswered[:MAX_QUESTIONS]
  for question in batch:
    store.asked[question.key] = question.hash
  store.prior = priorNames(priorPaths)
  saveStore(store)
  sections = [ROLE]
  codes = {question.code for question in batch}
  if "SEM001" in codes:
    sections.append(RESOLUTION_RULES)
  if "SEM002" in codes:
    sections.append(CHOICE_RULES)
  sections.append("## 題目\n\n" + "\n\n".join(formatQuestion(question) for question in batch))
  sections.append(OUTPUT_FORMAT)
  return ReviewPromptOutcome(
    text="\n\n".join(sections) + "\n", asked=[question.key for question in batch], remaining=len(unanswered) - len(batch),
  )
