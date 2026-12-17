import json
import shutil
from pathlib import Path

import pytest

from ai_story.cli import main
from ai_story.loader import DataError
from ai_story.reply import extractJson
from ai_story.workspace import backupOrder

EXAMPLE = Path(__file__).parent.parent / "examples" / "fog-harbor"


def copyExample(tmp_path: Path) -> Path:
  target = tmp_path / "fh"
  shutil.copytree(EXAMPLE, target)
  return target


def readPlan(folder: Path) -> dict:
  return json.loads((folder / "vol1.json").read_text(encoding="utf-8"))


def writeReply(folder: Path, payload, wrap: bool = True) -> Path:
  text = json.dumps(payload, ensure_ascii=False, indent=2)
  if wrap:
    text = f"好的，以下是結構檔：\n```json\n{text}\n```\n有問題再告訴我。"
  path = folder / "reply.txt"
  path.write_text(text, encoding="utf-8")
  return path


def runImport(folder: Path, payload, *extra: str) -> int:
  replyPath = writeReply(folder, payload)
  return main(["import", str(replyPath), str(folder / "vol1.json"), *extra])


def backupDirs(folder: Path) -> list[Path]:
  root = folder / "vol1.fill"
  return sorted(root.iterdir()) if root.exists() else []


# 抽 JSON

def test_extractFromFence():
  assert extractJson('說明\n```json\n{"a": 1}\n```\n結尾') == {"a": 1}


def test_extractWholeText():
  assert extractJson('  {"a": 1}  ') == {"a": 1}


def test_extractBetweenBraces():
  assert extractJson('好的：{"a": {"b": 2}} 以上') == {"a": {"b": 2}}


@pytest.mark.parametrize("text", ["抱歉，我沒辦法寫", "[1, 2]", "```json\n{壞掉\n```"])
def test_extractFails(text):
  with pytest.raises(DataError):
    extractJson(text)


# 匯入

def test_sameContentPasses(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  assert runImport(folder, {"title": plan["title"], "chapters": plan["chapters"]}) == 0
  out = capsys.readouterr().out
  assert out.splitlines()[-1] == "錯誤 0、警告 1、已接受 0"
  assert readPlan(folder) == plan
  [backup] = backupDirs(folder)
  assert json.loads((backup / "original.json").read_text(encoding="utf-8")) == plan
  assert "好的，以下是結構檔" in (backup / "reply.txt").read_text(encoding="utf-8")


def test_pathFieldsComeFromProgram(tmp_path):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  payload = {**plan, "world": "../evil.yaml", "decisions": "other.json", "schema": "plan/9"}
  assert runImport(folder, payload) == 0
  written = readPlan(folder)
  assert (written["schema"], written["world"], written["decisions"]) == ("plan/1", "world.yaml", "decisions.json")


def test_missingTitleKeepsOld(tmp_path):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  assert runImport(folder, {"chapters": plan["chapters"]}) == 0
  assert readPlan(folder)["title"] == plan["title"]


def test_schemaErrorNotWritten(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  chapters = json.loads(json.dumps(plan["chapters"]))
  del chapters[2]["basis"]
  assert runImport(folder, {"title": plan["title"], "chapters": chapters}) == 1
  assert "basis" in capsys.readouterr().out
  assert readPlan(folder) == plan
  assert len(backupDirs(folder)) == 1


def test_changedLockedNodeNotWritten(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  chapters = json.loads(json.dumps(plan["chapters"]))
  chapters[0]["summary"] = "LLM 改寫了作者定的第一章"
  assert runImport(folder, {"title": plan["title"], "chapters": chapters}) == 1
  assert "n-1" in capsys.readouterr().out
  assert readPlan(folder) == plan


def test_deletedLockedNodeNotWritten(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  assert runImport(folder, {"title": plan["title"], "chapters": plan["chapters"][:3]}) == 1
  assert "n-4" in capsys.readouterr().out
  assert readPlan(folder) == plan


def test_selfApprovalRevoked(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  chapters = json.loads(json.dumps(plan["chapters"]))
  chapters[2]["approved"] = True
  chapters[2]["basis"]["refs"].append("d-1")
  assert runImport(folder, {"title": plan["title"], "chapters": chapters}) == 0
  assert readPlan(folder)["chapters"][2]["approved"] is False
  assert "n-3" in capsys.readouterr().out


def test_derivedNodeRevokedWithItsSource(tmp_path):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  chapters = json.loads(json.dumps(plan["chapters"]))
  chapters[2]["approved"] = True
  chapters.append({
    **chapters[1], "chapter": 5, "id": "n-5", "summary": "阿禾拿著通行證離港",
    "basis": {"kind": "推導", "refs": ["n-3"]}, "approved": True,
  })
  assert runImport(folder, {"title": plan["title"], "chapters": chapters}) == 0
  written = {node["id"]: node["approved"] for node in readPlan(folder)["chapters"]}
  assert written["n-3"] is False and written["n-5"] is False


def test_approvedNodeStaysLocked(tmp_path):
  folder = copyExample(tmp_path)
  assert main(["decide", "第三章這樣可以", "--file", str(folder / "decisions.json")]) == 0
  plan = readPlan(folder)
  plan["chapters"][2]["approved"] = True
  plan["chapters"][2]["basis"]["refs"].append("d-4")
  (folder / "vol1.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  assert runImport(folder, {"title": plan["title"], "chapters": plan["chapters"]}) == 0
  assert readPlan(folder)["chapters"][2]["approved"] is True


def test_newPlanFromScratch(tmp_path):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  (folder / "vol1.json").unlink()
  assert runImport(folder, {"title": "新的一卷", "chapters": plan["chapters"]}) == 0
  written = readPlan(folder)
  assert (written["title"], written["world"], written["decisions"]) == ("新的一卷", "world.yaml", "decisions.json")
  [backup] = backupDirs(folder)
  assert not (backup / "original.json").exists()


def importFromScratch(folder: Path) -> dict:
  plan = readPlan(folder)
  (folder / "vol1.json").unlink()
  assert runImport(folder, {"title": plan["title"], "chapters": plan["chapters"]}) == 0
  return readPlan(folder)


def test_importRecordsWrittenPlan(tmp_path):
  folder = copyExample(tmp_path)
  written = importFromScratch(folder)
  [backup] = backupDirs(folder)
  assert json.loads((backup / "imported.json").read_text(encoding="utf-8")) == written


def test_unreviewedAuthorNodeCanBeRewritten(tmp_path):
  folder = copyExample(tmp_path)
  written = importFromScratch(folder)
  chapters = json.loads(json.dumps(written["chapters"]))
  chapters[0]["summary"] = "LLM 修正自己上一輪寫的第一章"
  assert runImport(folder, {"title": written["title"], "chapters": chapters}) == 0
  assert readPlan(folder)["chapters"][0]["summary"] == "LLM 修正自己上一輪寫的第一章"


def test_authorEditedNodeIsLocked(tmp_path, capsys):
  folder = copyExample(tmp_path)
  written = importFromScratch(folder)
  written["chapters"][0]["summary"] = "作者自己改過的第一章"
  (folder / "vol1.json").write_text(json.dumps(written, ensure_ascii=False), encoding="utf-8")
  chapters = json.loads(json.dumps(written["chapters"]))
  chapters[0]["summary"] = "LLM 又改掉"
  assert runImport(folder, {"title": written["title"], "chapters": chapters}) == 1
  assert "n-1" in capsys.readouterr().out
  assert readPlan(folder)["chapters"][0]["summary"] == "作者自己改過的第一章"


def test_rejectedImportDoesNotUnlock(tmp_path):
  folder = copyExample(tmp_path)
  written = importFromScratch(folder)
  written["chapters"][0]["summary"] = "作者自己改過的第一章"
  (folder / "vol1.json").write_text(json.dumps(written, ensure_ascii=False), encoding="utf-8")
  chapters = json.loads(json.dumps(written["chapters"]))
  chapters[0]["summary"] = "LLM 又改掉"
  assert runImport(folder, {"title": written["title"], "chapters": chapters}) == 1
  # 被拒絕的那次沒有寫檔，不能拿它當「上一次匯入的內容」
  assert runImport(folder, {"title": written["title"], "chapters": chapters}) == 1


def test_backupOrderWithinSameSecond():
  names = ["20261217-162814-2", "20261217-162814", "20261217-162815", "20261217-162814-10"]
  assert sorted(names, key=backupOrder) == ["20261217-162814", "20261217-162814-2", "20261217-162814-10", "20261217-162815"]


def test_lintErrorsGiveExit1(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  chapters = json.loads(json.dumps(plan["chapters"]))
  chapters[2]["cast"].append({"who": "c-ghost", "where": ""})
  assert runImport(folder, {"title": plan["title"], "chapters": chapters}) == 1
  assert "PLAN002" in capsys.readouterr().out
  assert readPlan(folder)["chapters"][2]["cast"][-1]["who"] == "c-ghost"


def test_unreadableReplyExit2(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  replyPath = folder / "reply.txt"
  replyPath.write_text("抱歉，我沒辦法寫", encoding="utf-8")
  assert main(["import", str(replyPath), str(folder / "vol1.json")]) == 2
  assert "Traceback" not in capsys.readouterr().err
  assert readPlan(folder) == plan


def test_brokenExistingPlanExit2(tmp_path):
  folder = copyExample(tmp_path)
  plan = readPlan(folder)
  (folder / "vol1.json").write_text('{"schema": "plan/1"}', encoding="utf-8")
  assert runImport(folder, {"title": "x", "chapters": plan["chapters"]}) == 2
