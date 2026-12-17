"""讀結構檔、設定庫與作者決定紀錄，並檢查格式。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from .findings import Finding
from .schema import DECISIONS_SCHEMA, PLAN_SCHEMA, Schema


class DataError(Exception):
  """檔案讀不到、不是合法格式，或不能用來檢查的資料。"""


@dataclass
class World:
  entities: dict[str, str]
  secrets: dict[str, set[str]]
  threads: dict[str, int | None]

  def allIds(self) -> set[str]:
    return set(self.entities) | set(self.secrets) | set(self.threads)


@dataclass
class Project:
  nodes: list[dict]
  priorNodes: list[dict]
  world: World
  decisions: list[dict] = field(default_factory=list)
  # 語意檢查出題要用名稱與秘密說明，World 只留了代號
  worldData: dict = field(default_factory=dict)

  @property
  def allNodes(self) -> list[dict]:
    return sorted(self.priorNodes + self.nodes, key=lambda node: node["chapter"])

  @property
  def nodesById(self) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for node in self.allNodes:
      result.setdefault(node["id"], node)
    return result

  @property
  def decisionIds(self) -> set[str]:
    return {decision["id"] for decision in self.decisions}

  @property
  def acceptedPairs(self) -> set[tuple[str, str]]:
    return {(item["code"], item["node"]) for decision in self.decisions for item in decision.get("accepts", [])}


def readText(path: Path) -> str:
  try:
    return path.read_text(encoding="utf-8-sig")
  except OSError as exc:
    raise DataError(f"讀不到 {path}：{exc.strerror or exc}") from exc
  except UnicodeDecodeError as exc:
    raise DataError(f"{path} 不是 UTF-8 編碼，請用 UTF-8 重新存檔（記事本「另存新檔」選 UTF-8）") from exc


def loadJson(path: Path) -> Any:
  try:
    return json.loads(readText(path))
  except json.JSONDecodeError as exc:
    raise DataError(f"{path} 不是合法的 JSON：第 {exc.lineno} 行第 {exc.colno} 個字，{exc.msg}") from exc


def schemaErrors(data: Any, schema: Schema) -> list[str]:
  errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: list(map(str, e.absolute_path)))
  lines = []
  for error in errors[:10]:
    path = "/".join(str(part) for part in error.absolute_path) or "（最外層）"
    lines.append(f"{path}: {error.message}")
  if len(errors) > 10:
    lines.append(f"……還有 {len(errors) - 10} 個格式錯誤")
  return lines


def loadWorld(path: Path) -> World:
  data = readWorldData(path)
  return parseWorld(data, str(path))


def readWorldData(path: Path) -> Any:
  # 產生 prompt 要用到名稱與說明，所以另外提供未整理的原始資料
  try:
    return yaml.safe_load(readText(path)) or {}
  except yaml.YAMLError as exc:
    # PyYAML 的預設訊息有好幾行，只取問題與行號，維持「讀檔失敗只印一行」
    mark = getattr(exc, "problem_mark", None)
    where = f"第 {mark.line + 1} 行，" if mark else ""
    problem = getattr(exc, "problem", None) or "格式不對"
    raise DataError(f"{path} 不是合法的 YAML：{where}{problem}") from exc


def parseWorld(data: Any, source: str) -> World:
  if not isinstance(data, dict):
    raise DataError(f"{source} 的最外層要是對照表")
  if "base" in data:
    raise DataError(f"{source} 有 base:，同人作品第一批還不支援，請先不要用在同人作品")
  try:
    entities = {str(item["id"]): str(item.get("type", "")) for item in data.get("entities") or []}
    secrets = {str(item["id"]): set(item.get("known_by") or []) for item in data.get("secrets") or []}
    threads = {str(item["id"]): item.get("payoff_chapter") for item in data.get("threads") or []}
  except (TypeError, KeyError, AttributeError) as exc:
    raise DataError(f"{source} 的 entities、secrets 或 threads 格式不對：每一項都要有 id") from exc
  return World(entities=entities, secrets=secrets, threads=threads)


def loadDecisions(path: Path) -> list[dict]:
  # 作品剛開始還沒有任何決定，沒有檔案就是空紀錄
  if not path.exists():
    return []
  data = loadJson(path)
  errors = schemaErrors(data, DECISIONS_SCHEMA)
  if errors:
    raise DataError(f"{path} 的格式不對：" + "；".join(errors))
  return data["decisions"]


def loadProject(planPath: Path, priorPaths: list[Path]) -> tuple[Project | None, list[Finding]]:
  plan = loadJson(planPath)
  if schemaErrors(plan, PLAN_SCHEMA):
    return buildProject(plan, [], {}, [], planPath.name)
  priorPlans = []
  for priorPath in priorPaths:
    prior = loadJson(priorPath)
    priorErrors = schemaErrors(prior, PLAN_SCHEMA)
    if priorErrors:
      raise DataError(f"前面的卷 {priorPath} 格式不對，請先單獨檢查它：" + "；".join(priorErrors))
    priorPlans.append(prior)
  folder = planPath.parent
  # 指令的錯誤訊息要帶檔案路徑，所以前幾卷與設定庫在這裡讀檔驗證，不交給 buildProject
  worldPath = folder / plan["world"]
  worldData = readWorldData(worldPath)
  world = parseWorld(worldData, str(worldPath))
  decisions = loadDecisions(folder / plan["decisions"])
  priorNodes = [node for prior in priorPlans for node in prior["chapters"]]
  project = Project(nodes=plan["chapters"], priorNodes=priorNodes, world=world, decisions=decisions, worldData=worldData)
  return project, []


def buildProject(
  plan: Any, priorPlans: list[Any], worldData: Any, decisions: list[dict], source: str,
) -> tuple[Project | None, list[Finding]]:
  errors = schemaErrors(plan, PLAN_SCHEMA)
  if errors:
    return None, [Finding("PLAN001", "", 0, f"{source}：{line}") for line in errors]
  priorNodes: list[dict] = []
  for index, prior in enumerate(priorPlans, start=1):
    priorErrors = schemaErrors(prior, PLAN_SCHEMA)
    if priorErrors:
      raise DataError(f"前面的第 {index} 份結構檔格式不對，請先單獨檢查它：" + "；".join(priorErrors))
    priorNodes.extend(prior["chapters"])
  world = parseWorld(worldData, "world")
  return Project(nodes=plan["chapters"], priorNodes=priorNodes, world=world, decisions=decisions), []
