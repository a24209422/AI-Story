"""ai-story 指令：lint 檢查結構檔、decide 記錄作者決定。"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .decisions import addDecision, parseAccept
from .lint import runLint, schemaResult
from .loader import DataError, loadProject
from .report import formatJson, formatText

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
  return parser


def runLintCommand(args: argparse.Namespace) -> int:
  try:
    project, schemaFindings = loadProject(args.plan, args.prior)
  except DataError as exc:
    print(str(exc), file=sys.stderr)
    return EXIT_DATA
  result = schemaResult(schemaFindings) if project is None else runLint(project, args.gate)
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


def main(argv: list[str]) -> int:
  args = buildParser().parse_args(argv)
  if args.command == "lint":
    return runLintCommand(args)
  return runDecideCommand(args)


def entry() -> None:
  # Windows 主控台預設不是 UTF-8，中文訊息會變成亂碼或直接丟例外
  for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
      stream.reconfigure(encoding="utf-8")
  sys.exit(main(sys.argv[1:]))
