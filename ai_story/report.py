"""lint 結果的輸出：給人讀的文字，或給退回重寫循環讀的 JSON。"""
from __future__ import annotations

import json

from .findings import ERROR, WARNING, Finding
from .lint import LintResult

LABELS = {ERROR: "錯誤", WARNING: "警告", "accepted": "已接受"}


def formatLine(finding: Finding, label: str) -> str:
  prefix = f"第{finding.chapter}章 {finding.node} " if finding.node else ""
  return f"{prefix}{finding.code} {label}：{finding.message}"


def formatText(result: LintResult) -> str:
  lines = [formatLine(f, LABELS[ERROR]) for f in result.errors]
  lines += [formatLine(f, LABELS[WARNING]) for f in result.warnings]
  lines += [formatLine(f, LABELS["accepted"]) for f in result.accepted]
  summary = f"錯誤 {len(result.errors)}、警告 {len(result.warnings)}、已接受 {len(result.accepted)}"
  review = result.review
  if review is not None:
    if review.skipped:
      lines.append("語意檢查略過：先修錯誤")
    if review.pending:
      lines.append("待核對：")
      lines += [f"第{item.chapter}章 {item.node} {item.key}：{item.reason}" for item in review.pending]
    summary += f"、待核對 {len(review.pending)}"
  lines.append(summary)
  return "\n".join(lines)


def toDict(finding: Finding, severity: str) -> dict:
  return {"code": finding.code, "node": finding.node, "chapter": finding.chapter, "severity": severity, "message": finding.message}


def resultToDict(result: LintResult) -> dict:
  data = {
    "errors": len(result.errors),
    "warnings": len(result.warnings),
    "accepted": len(result.accepted),
    "findings": [toDict(f, ERROR) for f in result.errors] + [toDict(f, WARNING) for f in result.warnings],
    "accepted_findings": [toDict(f, WARNING) for f in result.accepted],
  }
  # 沒做語意檢查時不加欄位，API 的回應才會和原本一模一樣
  if result.review is not None:
    data["pending"] = [
      {"chapter": item.chapter, "node": item.node, "question": item.key, "reason": item.reason}
      for item in result.review.pending
    ]
    data["review_skipped"] = result.review.skipped
  return data


def formatJson(result: LintResult) -> str:
  return json.dumps(resultToDict(result), ensure_ascii=False, indent=2)
