"""串起所有規則，依模式決定嚴重程度，套用作者接受的警告。"""
from __future__ import annotations

from dataclasses import dataclass, field

from .findings import DRAFT_SEVERITY, ERROR, GATE_SEVERITY, Finding
from .loader import Project
from .rules_basic import checkApproval, checkBasis, checkConcrete, checkDuplicates, checkRefs
from .rules_order import checkCauses, checkSetups
from .rules_state import checkDeaths, checkSecrets, checkThreads

RULES = (
  checkRefs, checkDuplicates, checkBasis, checkApproval, checkConcrete,
  checkSetups, checkCauses,
  checkSecrets, checkDeaths, checkThreads,
)


@dataclass
class LintResult:
  errors: list[Finding] = field(default_factory=list)
  warnings: list[Finding] = field(default_factory=list)
  accepted: list[Finding] = field(default_factory=list)


def sortKey(finding: Finding) -> tuple[int, str]:
  return (finding.chapter, finding.code)


def runLint(project: Project, gate: bool) -> LintResult:
  severity = GATE_SEVERITY if gate else DRAFT_SEVERITY
  acceptedPairs = project.acceptedPairs
  result = LintResult()
  for rule in RULES:
    for finding in rule(project):
      if severity[finding.code] == ERROR:
        result.errors.append(finding)
      elif (finding.code, finding.node) in acceptedPairs:
        result.accepted.append(finding)
      else:
        result.warnings.append(finding)
  for items in (result.errors, result.warnings, result.accepted):
    items.sort(key=sortKey)
  return result


def schemaResult(findings: list[Finding]) -> LintResult:
  return LintResult(errors=list(findings))
