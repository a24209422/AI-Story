import json
import shutil
from pathlib import Path

from ai_story.cli import main
from ai_story.findings import DRAFT_SEVERITY, ERROR
from ai_story.prompt import FIELD_DOCS, RULE_DOCS
from ai_story.schema import BASIS_KINDS, CHOICE_KINDS, EXTERNAL_CHANGES, NODE_SCHEMA, STATE_CHANGES

EXAMPLE = Path(__file__).parent.parent / "examples" / "fog-harbor"


def copyExample(tmp_path: Path) -> Path:
  target = tmp_path / "fh"
  shutil.copytree(EXAMPLE, target)
  return target


def runPrompt(capsys, *args: str) -> tuple[int, str]:
  code = main(["prompt", *args])
  return code, capsys.readouterr().out


def test_fieldDocsCoverSchema():
  assert set(FIELD_DOCS) == set(NODE_SCHEMA["properties"])


def test_ruleDocsCoverErrorRules():
  errorCodes = {code for code, level in DRAFT_SEVERITY.items() if level == ERROR}
  assert errorCodes <= set(RULE_DOCS)


def test_newPlanPrompt(tmp_path, capsys):
  folder = copyExample(tmp_path)
  (folder / "vol1.json").unlink()
  code, out = runPrompt(capsys, str(folder / "vol1.json"))
  assert code == 0
  assert "第一版" in out
  for text in ("懷錶要從當鋪贖回來", "阿禾被債主扣在帳房", "對質那場要靠懷錶識破假帳"):
    assert text in out
  for worldId in ("c-shen", "c-he", "i-watch", "i-pass", "l-office", "s-forged", "t-watch"):
    assert worldId in out
  for field in NODE_SCHEMA["properties"]:
    assert field in out
  for value in EXTERNAL_CHANGES + STATE_CHANGES + CHOICE_KINDS + BASIS_KINDS:
    assert value in out
  assert "從第 1 章開始" in out
  assert '"title"' in out and '"chapters"' in out


def test_fixPromptListsErrorsAndLockedNodes(tmp_path, capsys):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  plan = json.loads(planPath.read_text(encoding="utf-8"))
  plan["chapters"][2]["cast"].append({"who": "c-ghost", "where": ""})
  planPath.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  code, out = runPrompt(capsys, str(planPath))
  assert code == 0
  assert "請修正" in out
  assert "c-ghost" in out and "PLAN002" in out
  lockedLine = next(line for line in out.splitlines() if line.startswith("不能修改的節點"))
  assert "n-1" in lockedLine and "n-2" in lockedLine and "n-4" in lockedLine
  assert "n-3" not in lockedLine


def test_unreviewedNodesNotListedAsLocked(tmp_path, capsys):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  plan = json.loads(planPath.read_text(encoding="utf-8"))
  planPath.unlink()
  reply = folder / "reply.txt"
  reply.write_text(json.dumps({"title": plan["title"], "chapters": plan["chapters"]}, ensure_ascii=False), encoding="utf-8")
  assert main(["import", str(reply), str(planPath)]) == 0
  written = json.loads(planPath.read_text(encoding="utf-8"))
  written["chapters"][1]["summary"] = "作者改過第二章"
  planPath.write_text(json.dumps(written, ensure_ascii=False), encoding="utf-8")
  capsys.readouterr()
  code, out = runPrompt(capsys, str(planPath))
  assert code == 0
  lockedLine = next(line for line in out.splitlines() if line.startswith("不能修改的節點"))
  assert "n-2" in lockedLine
  assert "n-1" not in lockedLine and "n-4" not in lockedLine


def test_cleanPlanAsksToRevise(tmp_path, capsys):
  folder = copyExample(tmp_path)
  code, out = runPrompt(capsys, str(folder / "vol1.json"))
  assert code == 0
  assert "補完或修改" in out
  assert "目前的 lint 錯誤" not in out
  assert "沈青從當鋪贖回舊懷錶" in out


def test_priorSetsFirstChapter(tmp_path, capsys):
  folder = copyExample(tmp_path)
  code, out = runPrompt(capsys, str(folder / "vol2.json"), "--prior", str(folder / "vol1.json"), "--chapters", "6")
  assert code == 0
  assert "從第 5 章開始" in out
  assert "共 6 章" in out
  assert "沈青把唯一的通行證給阿禾" in out


def test_outputFile(tmp_path, capsys):
  folder = copyExample(tmp_path)
  target = folder / "prompt.md"
  code, out = runPrompt(capsys, str(folder / "vol1.json"), "-o", str(target))
  assert code == 0
  assert "懷錶要從當鋪贖回來" in target.read_text(encoding="utf-8")
  assert str(target) in out


def test_noDecisionsExit2(tmp_path, capsys):
  folder = copyExample(tmp_path)
  (folder / "decisions.json").unlink()
  assert main(["prompt", str(folder / "vol1.json")]) == 2
  assert "ai-story decide" in capsys.readouterr().err


def test_brokenPlanExit2(tmp_path, capsys):
  folder = copyExample(tmp_path)
  (folder / "vol1.json").write_text('{"schema": "plan/1"}', encoding="utf-8")
  assert main(["prompt", str(folder / "vol1.json")]) == 2
  assert "Traceback" not in capsys.readouterr().err
