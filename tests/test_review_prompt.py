import json
import shutil
from pathlib import Path

from ai_story.cli import main
from ai_story.loader import loadProject
from ai_story.review import buildQuestions
from ai_story.review_answers import loadStore, reviewPath, saveStore

EXAMPLE = Path(__file__).parent.parent / "examples" / "qingdeng"


def copyExample(tmp_path: Path) -> Path:
  target = tmp_path / "qd"
  shutil.copytree(EXAMPLE, target)
  for leftover in (target / "vol1.review.json",):
    leftover.unlink(missing_ok=True)
  return target


def questions(planPath: Path):
  project, _ = loadProject(planPath, [])
  return buildQuestions(project)


def validAnswer(question) -> dict:
  if question.code == "SEM001":
    return {"question": question.key, "candidates": [{"id": c, "status": "irrelevant", "reason": "無關"} for c in question.candidateIds]}
  return {"question": question.key, "verdict": "unknown", "reason": "資料不足"}


def editPlan(planPath: Path, change) -> None:
  plan = json.loads(planPath.read_text(encoding="utf-8"))
  change(plan)
  planPath.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")


def test_reviewPromptMissingPlan(tmp_path, capsys):
  assert main(["review-prompt", str(tmp_path / "vol1.json")]) == 2
  err = capsys.readouterr().err
  assert "vol1.json" in err and "Traceback" not in err


def test_refusesOnLintErrors(tmp_path, capsys):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  editPlan(planPath, lambda plan: plan["chapters"][4]["resolutions"][0].update(setup_ref="n-9"))
  assert main(["review-prompt", str(planPath), "-o", str(folder / "review.md")]) == 1
  out = capsys.readouterr().out
  assert "PLAN002" in out and "先修錯誤" in out
  assert not reviewPath(planPath).exists() and not (folder / "review.md").exists()


def test_promptContents(tmp_path, capsys):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  assert main(["review-prompt", str(planPath), "-o", str(folder / "review.md")]) == 0
  text = (folder / "review.md").read_text(encoding="utf-8")
  for question in questions(planPath):
    assert question.key in text
    assert question.payload["question"] in text
  assert "角色沒想到、沒用、沒等，或作者交代「不能用」，本身都不能當作失效的依據" in text
  assert '"answers"' in text
  assert "review.md" in capsys.readouterr().out


def test_printsWithoutOutput(tmp_path, capsys):
  folder = copyExample(tmp_path)
  assert main(["review-prompt", str(folder / "vol1.json")]) == 0
  assert "n-4.choices[0]" in capsys.readouterr().out


def test_recordsAsked(tmp_path):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  assert main(["review-prompt", str(planPath), "-o", str(folder / "review.md")]) == 0
  store = loadStore(planPath, [])
  assert store.asked == {q.key: q.hash for q in questions(planPath)}
  assert store.prior == []


def test_recordsPrior(tmp_path):
  folder = copyExample(tmp_path)
  shutil.copyfile(folder / "vol1.json", folder / "vol0.json")
  editPlan(folder / "vol0.json", lambda plan: plan.update(chapters=[]))
  assert main(["review-prompt", str(folder / "vol1.json"), "--prior", str(folder / "vol0.json"), "-o", str(folder / "r.md")]) == 0
  assert loadStore(folder / "vol1.json", [folder / "vol0.json"]).prior == ["vol0.json"]


def test_maxTenQuestions(tmp_path, capsys):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  editPlan(planPath, lambda plan: plan["chapters"][3].update(choices=plan["chapters"][3]["choices"] * 11))
  assert len(questions(planPath)) == 12
  assert main(["review-prompt", str(planPath), "-o", str(folder / "review.md")]) == 0
  assert "還有 2 題，匯入後再跑一次" in capsys.readouterr().out
  text = (folder / "review.md").read_text(encoding="utf-8")
  assert "n-4.choices[9]" in text and "n-4.choices[10]" not in text and "n-5.resolutions[0]" not in text
  assert len(loadStore(planPath, []).asked) == 10


def test_skipsAnswered(tmp_path):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  first = questions(planPath)[0]
  store = loadStore(planPath, [])
  store.answers = {first.key: {"hash": first.hash, "answer": validAnswer(first)}}
  saveStore(store)
  assert main(["review-prompt", str(planPath), "-o", str(folder / "review.md")]) == 0
  text = (folder / "review.md").read_text(encoding="utf-8")
  assert first.key not in text and "n-5.resolutions[0]" in text


def test_allAnswered(tmp_path, capsys):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  store = loadStore(planPath, [])
  store.answers = {q.key: {"hash": q.hash, "answer": validAnswer(q)} for q in questions(planPath)}
  saveStore(store)
  assert main(["review-prompt", str(planPath), "-o", str(folder / "review.md")]) == 0
  assert "語意檢查都問過了" in capsys.readouterr().out
  assert not (folder / "review.md").exists()


def test_askedMerged(tmp_path):
  folder = copyExample(tmp_path)
  planPath = folder / "vol1.json"
  store = loadStore(planPath, [])
  store.asked = {"n-4.choices[0]": "old", "n-9.choices[0]": "keep"}
  saveStore(store)
  assert main(["review-prompt", str(planPath), "-o", str(folder / "review.md")]) == 0
  asked = loadStore(planPath, []).asked
  current = {q.key: q.hash for q in questions(planPath)}
  assert asked == {**current, "n-9.choices[0]": "keep"}
