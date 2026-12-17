import json
import shutil
from pathlib import Path

import pytest

from ai_story.cli import main

EXAMPLE = Path(__file__).parent.parent / "examples" / "fog-harbor"


def copyExample(tmp_path: Path) -> Path:
  target = tmp_path / "fh"
  shutil.copytree(EXAMPLE, target)
  return target


def test_exampleDraft(capsys):
  assert main(["lint", str(EXAMPLE / "vol1.json")]) == 0
  out = capsys.readouterr().out
  assert "第3章 n-3 PLAN005 警告" in out
  assert "n-3.choices[0]" in out
  assert out.splitlines()[-1] == "錯誤 0、警告 1、已接受 0、待核對 1"


def test_exampleGateBlocks(capsys):
  assert main(["lint", str(EXAMPLE / "vol1.json"), "--gate", "--format", "json"]) == 1
  data = json.loads(capsys.readouterr().out)
  assert [f["code"] for f in data["findings"]] == ["PLAN005"]


def test_exampleAfterApprovalPasses(tmp_path, capsys):
  folder = copyExample(tmp_path)
  assert main(["decide", "第三章這樣可以", "--file", str(folder / "decisions.json")]) == 0
  newId = capsys.readouterr().out.strip()
  assert newId == "d-4"
  planPath = folder / "vol1.json"
  plan = json.loads(planPath.read_text(encoding="utf-8"))
  plan["chapters"][2]["approved"] = True
  plan["chapters"][2]["basis"]["refs"].append(newId)
  planPath.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  assert main(["lint", str(planPath), "--gate"]) == 0
  # 同意只改 approved 與 basis，語意答案不會失效
  assert capsys.readouterr().out.splitlines()[-1] == "錯誤 0、警告 0、已接受 0、待核對 1"


def test_editedNodeNeedsReviewAgain(tmp_path, capsys):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  plan = json.loads(planPath.read_text(encoding="utf-8"))
  plan["chapters"][2]["summary"] += "，頭也不回"
  planPath.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  assert main(["lint", str(planPath), "--gate", "--format", "json"]) == 1
  data = json.loads(capsys.readouterr().out)
  assert [f["code"] for f in data["findings"]] == ["PLAN005", "SEM000"]


def test_priorVolume(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = json.loads((folder / "vol1.json").read_text(encoding="utf-8"))
  plan["chapters"] = [{
    **plan["chapters"][3], "chapter": 5, "id": "n-5", "learns": [], "payoffs": [], "resolutions": [],
    "acts_on": [{"who": "c-shen", "secret": "s-forged"}],
  }]
  (folder / "vol2.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  assert main(["lint", str(folder / "vol2.json"), "--prior", str(folder / "vol1.json")]) == 0
  assert main(["lint", str(folder / "vol2.json")]) == 1
  assert "PLAN030" in capsys.readouterr().out


def test_missingFileExit2(tmp_path, capsys):
  assert main(["lint", str(tmp_path / "nope.json")]) == 2
  err = capsys.readouterr().err
  assert "nope.json" in err and "Traceback" not in err


def test_brokenYamlExit2(tmp_path, capsys):
  folder = copyExample(tmp_path)
  (folder / "world.yaml").write_text("entities: [\n  - {id: c-shen", encoding="utf-8")
  assert main(["lint", str(folder / "vol1.json")]) == 2
  assert "world.yaml" in capsys.readouterr().err


def test_schemaErrorExit1(tmp_path, capsys):
  folder = copyExample(tmp_path)
  plan = json.loads((folder / "vol1.json").read_text(encoding="utf-8"))
  plan["decisions"] = []
  (folder / "vol1.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  assert main(["lint", str(folder / "vol1.json")]) == 1
  assert "PLAN001" in capsys.readouterr().out


def test_decideAccept(tmp_path, capsys):
  path = tmp_path / "d.json"
  assert main(["decide", "故意的", "--accept", "PLAN010@n-4", "--file", str(path)]) == 0
  data = json.loads(path.read_text(encoding="utf-8"))
  assert data["decisions"][0]["accepts"] == [{"code": "PLAN010", "node": "n-4"}]


def test_decideRejectsPlan005(tmp_path, capsys):
  assert main(["decide", "x", "--accept", "PLAN005@n-3", "--file", str(tmp_path / "d.json")]) == 2
  assert "PLAN005" in capsys.readouterr().err
  assert not (tmp_path / "d.json").exists()


def test_lintBadReviewFileExit2(tmp_path, capsys):
  folder = copyExample(tmp_path)
  (folder / "vol1.review.json").write_text('{"schema": "review/1", "prior": [], "asked": {}, "answers": []}', encoding="utf-8")
  assert main(["lint", str(folder / "vol1.json")]) == 2
  err = capsys.readouterr().err
  assert "vol1.review.json" in err and "Traceback" not in err


def test_lintPriorMismatchExit2(tmp_path, capsys):
  folder = copyExample(tmp_path)
  (folder / "vol1.review.json").write_text(
    '{"schema": "review/1", "prior": ["vol0.json"], "asked": {}, "answers": {}}', encoding="utf-8",
  )
  assert main(["lint", str(folder / "vol1.json")]) == 2
  assert "--prior vol0.json" in capsys.readouterr().err


def test_lintReportsUnreviewed(tmp_path, capsys):
  folder = copyExample(tmp_path)
  (folder / "vol1.review.json").unlink()
  assert main(["lint", str(folder / "vol1.json"), "--gate"]) == 1
  assert "SEM000 錯誤" in capsys.readouterr().out


def test_handBrokenAnswerNoTraceback(tmp_path, capsys):
  folder = copyExample(tmp_path)
  path = folder / "vol1.review.json"
  data = json.loads(path.read_text(encoding="utf-8"))
  data["answers"]["n-3.choices[0]"]["answer"] = {}
  path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
  assert main(["lint", str(folder / "vol1.json"), "--gate"]) == 1
  assert "SEM000 錯誤" in capsys.readouterr().out
