"""ai-story 指令：lint 檢查結構檔、decide 記錄作者決定、prompt／import 半自動請 LLM 填結構檔、review-prompt／review-import 半自動請 LLM 回答劇情語意檢查。"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from .decisions import addDecision, parseAccept
from .findings import ERROR
from .lint import runLint, schemaResult
from .loader import DataError, loadProject
from .prompt import buildPrompt
from .reply import importReply
from .report import LABELS, formatJson, formatLine, formatText
from .review_answers import loadStore
from .review_import import importReview
from .review_prompt import buildReviewPrompt

EXIT_OK = 0
EXIT_ERRORS = 1
EXIT_DATA = 2


def buildParser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(prog="ai-story", description="先寫 JSON 的故事結構檔檢查工具")
  sub = parser.add_subparsers(dest="command", required=True)

  lint = sub.add_parser("lint", help="檢查一卷結構檔")
  lint.add_argument("plan", type=Path, help="本卷結構檔，例如 vol2.json")
  lint.add_argument("--prior", type=Path, action="append", default=[], help="前面幾卷的結構檔，可以給多個")
  lint.add_argument("--gate", action="store_true", help="生成大綱前的閘門：AI 提案未同意也算錯誤")
  lint.add_argument("--format", choices=("text", "json"), default="text", help="輸出格式")

  decide = sub.add_parser("decide", help="記一條作者決定")
  decide.add_argument("text", help="作者原話")
  decide.add_argument("--accept", action="append", default=[], metavar="CODE@NODE", help="接受某條警告，例如 PLAN010@n-4")
  decide.add_argument("--file", type=Path, default=Path("decisions.json"), help="決定紀錄檔，預設目前資料夾的 decisions.json")

  prompt = sub.add_parser("prompt", help="產生交給 LLM 寫或修正結構檔的 prompt")
  prompt.add_argument("plan", type=Path, help="要寫的結構檔，例如 vol1.json；可以還不存在")
  prompt.add_argument("--prior", type=Path, action="append", default=[], help="前面幾卷的結構檔，可以給多個")
  prompt.add_argument("--chapters", type=int, help="本卷章數，不給就由 LLM 決定")
  prompt.add_argument("-o", "--output", type=Path, help="把 prompt 存成檔案，不給就印在終端機")

  importer = sub.add_parser("import", help="匯入 LLM 回覆的結構檔，並跑 lint")
  importer.add_argument("reply", type=Path, help="存著 LLM 回覆的文字檔")
  importer.add_argument("plan", type=Path, help="要寫入的結構檔，例如 vol1.json")
  importer.add_argument("--prior", type=Path, action="append", default=[], help="前面幾卷的結構檔，可以給多個")

  reviewPrompt = sub.add_parser("review-prompt", help="產生交給 LLM 回答劇情語意檢查題目的 prompt")
  reviewPrompt.add_argument("plan", type=Path, help="要檢查的結構檔，例如 vol1.json")
  reviewPrompt.add_argument("--prior", type=Path, action="append", default=[], help="前面幾卷的結構檔，可以給多個")
  reviewPrompt.add_argument("-o", "--output", type=Path, help="把 prompt 存成檔案，不給就印在終端機")

  reviewImport = sub.add_parser("review-import", help="匯入 LLM 對語意檢查題目的回覆，並跑 lint")
  reviewImport.add_argument("reply", type=Path, help="存著 LLM 回覆的文字檔")
  reviewImport.add_argument("plan", type=Path, help="要檢查的結構檔，例如 vol1.json")
  reviewImport.add_argument("--prior", type=Path, action="append", default=[], help="前面幾卷的結構檔，可以給多個")
  return parser


def runLintCommand(args: argparse.Namespace) -> int:
  try:
    project, schemaFindings = loadProject(args.plan, args.prior)
    store = None if project is None else loadStore(args.plan, args.prior)
  except DataError as exc:
    print(str(exc), file=sys.stderr)
    return EXIT_DATA
  result = schemaResult(schemaFindings) if project is None else runLint(project, args.gate, store)
  print(formatJson(result) if args.format == "json" else formatText(result))
  return EXIT_ERRORS if result.errors else EXIT_OK


def runDecideCommand(args: argparse.Namespace) -> int:
  try:
    accepts = [parseAccept(spec) for spec in args.accept]
    newId = addDecision(args.file, args.text, accepts, date.today())
  except (ValueError, DataError) as exc:
    print(str(exc), file=sys.stderr)
    return EXIT_DATA
  print(newId)
  return EXIT_OK


def runPromptCommand(args: argparse.Namespace) -> int:
  try:
    text = buildPrompt(args.plan, args.prior, args.chapters)
  except DataError as exc:
    print(str(exc), file=sys.stderr)
    return EXIT_DATA
  if args.output is None:
    print(text, end="")
  else:
    args.output.write_text(text, encoding="utf-8")
    print(f"prompt 已存到 {args.output}")
  return EXIT_OK


def runImportCommand(args: argparse.Namespace) -> int:
  try:
    outcome = importReply(args.reply, args.plan, args.prior, datetime.now())
  except DataError as exc:
    print(str(exc), file=sys.stderr)
    return EXIT_DATA
  print(f"LLM 的原始回覆已備份到 {outcome.backupDir}")
  if outcome.schemaErrors:
    print("回覆的結構檔格式不對，沒有寫檔：")
    print("\n".join(f"  {line}" for line in outcome.schemaErrors))
    return EXIT_ERRORS
  if outcome.violations:
    print("回覆改到或刪掉了作者定案的節點，沒有寫檔：" + "、".join(outcome.violations))
    return EXIT_ERRORS
  if outcome.revoked:
    print("這些節點需要作者同意，approved 已改回 false：" + "、".join(outcome.revoked))
  print(f"已寫入 {args.plan}")
  result = runLint(outcome.project, False)
  print(formatText(result))
  return EXIT_ERRORS if result.errors else EXIT_OK


def runReviewPromptCommand(args: argparse.Namespace) -> int:
  try:
    outcome = buildReviewPrompt(args.plan, args.prior)
  except DataError as exc:
    print(str(exc), file=sys.stderr)
    return EXIT_DATA
  if outcome.lintErrors:
    print("\n".join(formatLine(item, LABELS[ERROR]) for item in outcome.lintErrors))
    print("結構檔還有錯誤，先修錯誤再做語意檢查")
    return EXIT_ERRORS
  if outcome.text is None:
    print("語意檢查都問過了")
    return EXIT_OK
  if args.output is None:
    print(outcome.text, end="")
  else:
    args.output.write_text(outcome.text, encoding="utf-8")
    print(f"prompt 已存到 {args.output}（{len(outcome.asked)} 題）")
  if outcome.remaining:
    print(f"還有 {outcome.remaining} 題，匯入後再跑一次")
  return EXIT_OK


def runReviewImportCommand(args: argparse.Namespace) -> int:
  try:
    outcome = importReview(args.reply, args.plan, args.prior, datetime.now())
  except DataError as exc:
    print(str(exc), file=sys.stderr)
    return EXIT_DATA
  print(f"LLM 的原始回覆已備份到 {outcome.backupDir}")
  print(f"收下 {len(outcome.accepted)} 題、作廢 {len(outcome.rejected)} 題")
  for key, reason in outcome.rejected:
    print(f"  {key}：{reason}")
  result = runLint(outcome.project, False, outcome.store)
  print(formatText(result))
  return EXIT_ERRORS if result.errors else EXIT_OK


def main(argv: list[str]) -> int:
  args = buildParser().parse_args(argv)
  if args.command == "lint":
    return runLintCommand(args)
  if args.command == "import":
    return runImportCommand(args)
  if args.command == "prompt":
    return runPromptCommand(args)
  if args.command == "review-prompt":
    return runReviewPromptCommand(args)
  if args.command == "review-import":
    return runReviewImportCommand(args)
  return runDecideCommand(args)


def entry() -> None:
  # Windows 主控台預設不是 UTF-8，中文訊息會變成亂碼或直接丟例外
  for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
      stream.reconfigure(encoding="utf-8")
  sys.exit(main(sys.argv[1:]))
