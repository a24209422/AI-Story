import json
import shutil
from pathlib import Path

from ai_story.cli import main
from ai_story.loader import loadProject
from ai_story.review import buildQuestions
from ai_story.review_answers import loadStore, reviewPath

EXAMPLE = Path(__file__).parent.parent / "examples" / "qingdeng"


def prepare(tmp_path: Path) -> Path:
  folder = tmp_path / "qd"
  # 範例旁的答案檔與備份是真的 LLM 回合留下的，測試要從還沒問過的狀態開始
  shutil.copytree(EXAMPLE, folder, ignore=shutil.ignore_patterns("*.review"))
  reviewPath(folder / "vol1.json").unlink(missing_ok=True)
  assert main(["review-prompt", str(folder / "vol1.json"), "-o", str(folder / "review.md")]) == 0
  return folder


def questionsByKey(folder: Path) -> dict:
  project, _ = loadProject(folder / "vol1.json", [])
  return {q.key: q for q in buildQuestions(project)}


def goodAnswers(folder: Path) -> list[dict]:
  answers = []
  for question in questionsByKey(folder).values():
    if question.code == "SEM001":
      answers.append({"question": question.key, "candidates": [
        {"id": c, "status": "irrelevant", "reason": "跟這個阻礙無關"} for c in question.candidateIds
      ]})
    else:
      source = question.payload["cause"]["id"]
      quote = question.quotable[source][:4]
      answers.append({"question": question.key, "verdict": "supported", "source": source, "quote": quote, "reason": ""})
  return answers


def runImport(folder: Path, answers, wrap=True) -> int:
  text = json.dumps({"answers": answers}, ensure_ascii=False, indent=2)
  if wrap:
    text = f"以下是我的判斷：\n```json\n{text}\n```\n"
  replyPath = folder / "reply.txt"
  replyPath.write_text(text, encoding="utf-8")
  return main(["review-import", str(replyPath), str(folder / "vol1.json")])


def backups(folder: Path) -> list[Path]:
  root = folder / "vol1.review"
  return sorted(root.iterdir()) if root.exists() else []


def test_importAcceptsValid(tmp_path, capsys):
  folder = prepare(tmp_path)
  capsys.readouterr()
  assert runImport(folder, goodAnswers(folder)) == 0
  out = capsys.readouterr().out
  assert "收下 2 題、作廢 0 題" in out
  # 範例的 n-4 本來就是未同意的 AI 提案（PLAN005），語意檢查沒有再加警告
  assert out.splitlines()[-1] == "錯誤 0、警告 1、已接受 0、待核對 0"
  store = loadStore(folder / "vol1.json", [])
  assert store.asked == {}
  byKey = questionsByKey(folder)
  assert {key: entry["hash"] for key, entry in store.answers.items()} == {key: q.hash for key, q in byKey.items()}


def test_importRejectsInvalid(tmp_path, capsys):
  folder = prepare(tmp_path)
  answers = goodAnswers(folder)
  answers[0]["quote"] = "根本沒有這句話"
  capsys.readouterr()
  runImport(folder, answers)
  out = capsys.readouterr().out
  assert "收下 1 題、作廢 1 題" in out
  assert "  n-4.choices[0]：quote「根本沒有這句話」" in out
  store = loadStore(folder / "vol1.json", [])
  assert list(store.asked) == ["n-4.choices[0]"] and list(store.answers) == ["n-5.resolutions[0]"]


def test_notInAsked(tmp_path, capsys):
  folder = prepare(tmp_path)
  answers = goodAnswers(folder) + [{"question": "n-1.choices[0]", "verdict": "unknown", "reason": "?"}]
  capsys.readouterr()
  runImport(folder, answers)
  assert "  n-1.choices[0]：不是這一批的題目" in capsys.readouterr().out


def test_duplicateAnswer(tmp_path, capsys):
  folder = prepare(tmp_path)
  answers = goodAnswers(folder)
  answers.append(dict(answers[0]))
  capsys.readouterr()
  runImport(folder, answers)
  out = capsys.readouterr().out
  assert "收下 1 題、作廢 2 題" in out and "同一題答了不只一次" in out
  assert "n-4.choices[0]" not in loadStore(folder / "vol1.json", []).answers


def test_questionChangedSinceAsked(tmp_path, capsys):
  folder = prepare(tmp_path)
  answers = goodAnswers(folder)
  planPath = folder / "vol1.json"
  plan = json.loads(planPath.read_text(encoding="utf-8"))
  plan["chapters"][3]["summary"] += "，而且心意已決"
  planPath.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  capsys.readouterr()
  runImport(folder, answers)
  assert "  n-4.choices[0]：題目在問了之後改過" in capsys.readouterr().out


def test_importTwice(tmp_path, capsys):
  folder = prepare(tmp_path)
  answers = goodAnswers(folder)
  runImport(folder, answers)
  before = reviewPath(folder / "vol1.json").read_text(encoding="utf-8")
  capsys.readouterr()
  runImport(folder, answers)
  assert "收下 0 題、作廢 2 題" in capsys.readouterr().out
  assert reviewPath(folder / "vol1.json").read_text(encoding="utf-8") == before


def test_dropsAnswersForRemovedQuestions(tmp_path):
  folder = prepare(tmp_path)
  path = reviewPath(folder / "vol1.json")
  data = json.loads(path.read_text(encoding="utf-8"))
  data["answers"]["n-9.choices[0]"] = {"hash": "x", "answer": {}}
  path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
  runImport(folder, goodAnswers(folder))
  assert "n-9.choices[0]" not in loadStore(folder / "vol1.json", []).answers


def test_backupAlways(tmp_path):
  folder = prepare(tmp_path)
  runImport(folder, [{"question": "n-4.choices[0]", "verdict": "maybe"}])
  dirs = backups(folder)
  assert len(dirs) == 1 and (dirs[0] / "reply.txt").exists()
  runImport(folder, [])
  assert len(backups(folder)) == 2


def test_noJsonExit2(tmp_path, capsys):
  folder = prepare(tmp_path)
  replyPath = folder / "reply.txt"
  replyPath.write_text("我覺得都還好", encoding="utf-8")
  assert main(["review-import", str(replyPath), str(folder / "vol1.json")]) == 2
  assert "Traceback" not in capsys.readouterr().err


def test_answersNotListExit2(tmp_path, capsys):
  folder = prepare(tmp_path)
  replyPath = folder / "reply.txt"
  replyPath.write_text('{"answers": {"n-4.choices[0]": "supported"}}', encoding="utf-8")
  assert main(["review-import", str(replyPath), str(folder / "vol1.json")]) == 2
  assert "answers" in capsys.readouterr().err


def test_exitCodeFollowsLint(tmp_path):
  folder = prepare(tmp_path)
  answers = [a for a in goodAnswers(folder) if a["question"] != "n-5.resolutions[0]"]
  # 只答一題，另一題仍沒有答案；草稿模式 SEM000 是警告，結束碼 0
  assert runImport(folder, answers) == 0
  planPath = folder / "vol1.json"
  plan = json.loads(planPath.read_text(encoding="utf-8"))
  plan["chapters"][4]["resolutions"][0]["setup_ref"] = "n-9"
  planPath.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
  assert runImport(folder, []) == 1
