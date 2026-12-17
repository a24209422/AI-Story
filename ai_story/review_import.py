"""匯入 LLM 對語意檢查題目的回覆：逐題核對，合格的才寫進答案檔。"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .loader import DataError, Project, loadProject, readText
from .reply import extractJson, newBackupDir
from .review import buildQuestions
from .review_answers import ReviewStore, checkAnswer, loadStore, reviewBackupRoot, saveStore


@dataclass
class ReviewImportOutcome:
  backupDir: Path
  project: Project
  store: ReviewStore
  accepted: list[str] = field(default_factory=list)
  rejected: list[tuple[str, str]] = field(default_factory=list)


def importReview(replyPath: Path, planPath: Path, priorPaths: list[Path], now: datetime) -> ReviewImportOutcome:
  if not planPath.exists():
    raise DataError(f"找不到 {planPath}，請先寫好結構檔")
  project, _ = loadProject(planPath, priorPaths)
  if project is None:
    raise DataError(f"{planPath} 格式不對，請先用 ai-story lint 檢查並修好")
  store = loadStore(planPath, priorPaths)
  replyText = readText(replyPath)
  backupDir = newBackupDir(reviewBackupRoot(planPath), now)
  (backupDir / "reply.txt").write_text(replyText, encoding="utf-8")
  answers = extractJson(replyText).get("answers")
  if not isinstance(answers, list):
    raise DataError("LLM 的回覆裡沒有 answers 陣列，請確認回覆照 prompt 的格式作答")
  outcome = ReviewImportOutcome(backupDir=backupDir, project=project, store=store)
  questions = {question.key: question for question in buildQuestions(project)}
  keys = [answer.get("question") if isinstance(answer, dict) else None for answer in answers]
  keys = [key if isinstance(key, str) else None for key in keys]
  counts = Counter(keys)
  for key, answer in zip(keys, answers):
    label = key or "（沒有題目代號）"
    if key not in store.asked:
      outcome.rejected.append((label, "不是這一批的題目"))
      continue
    if counts[key] > 1:
      outcome.rejected.append((label, "同一題答了不只一次"))
      continue
    question = questions.get(key)
    if question is None or question.hash != store.asked[key]:
      outcome.rejected.append((label, "題目在問了之後改過"))
      continue
    problem = checkAnswer(question, answer)
    if problem:
      outcome.rejected.append((label, problem))
      continue
    store.answers[key] = {"hash": question.hash, "answer": answer}
    outcome.accepted.append(key)
  for key in outcome.accepted:
    store.asked.pop(key, None)
  # 結構檔已經沒有的題目，答案留著只會讓作者誤以為還有效
  store.answers = {key: entry for key, entry in store.answers.items() if key in questions}
  saveStore(store)
  return outcome
