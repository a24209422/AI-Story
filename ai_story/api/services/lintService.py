"""用作品的設定庫、決定與前幾卷跑 lint，存下結果。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...lint import runLint, schemaResult
from ...loader import buildProject
from ...report import resultToDict
from ..models import Decision, LintRun, Volume, Work
from .decisionService import decisionToDict


def workDecisions(session: Session, work: Work) -> list[dict]:
  decisions = session.scalars(select(Decision).where(Decision.work_id == work.id).order_by(Decision.number))
  return [decisionToDict(decision) for decision in decisions]


def runVolumeLint(session: Session, work: Work, volume: Volume, gate: bool) -> LintRun:
  priorVolumes = session.scalars(
    select(Volume).where(Volume.work_id == work.id, Volume.number < volume.number).order_by(Volume.number),
  )
  # 結構檔裡的 world、decisions 是指令用的檔案路徑；API 不讀檔，一律用這部作品的資料
  project, findings = buildProject(
    volume.plan, [prior.plan for prior in priorVolumes], work.world, workDecisions(session, work),
    source=f"第 {volume.number} 卷",
  )
  result = schemaResult(findings) if project is None else runLint(project, gate)
  run = LintRun(
    volume_id=volume.id, volume_version=volume.version, gate=gate,
    errors=len(result.errors), warnings=len(result.warnings), accepted=len(result.accepted),
    result=resultToDict(result),
  )
  session.add(run)
  return run


def lintRunToDict(run: LintRun) -> dict:
  return {
    "id": run.id, "gate": run.gate, "volume_version": run.volume_version,
    "created_at": run.created_at, "result": run.result,
  }


def isStale(run: LintRun, volume: Volume, work: Work) -> bool:
  return run.volume_version != volume.version or work.updated_at > run.created_at


def latestRun(session: Session, volume: Volume) -> LintRun | None:
  return session.scalar(
    select(LintRun).where(LintRun.volume_id == volume.id).order_by(LintRun.created_at.desc()).limit(1),
  )
