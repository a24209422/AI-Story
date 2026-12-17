import json

import pytest

from ai_story.loader import DataError
from ai_story.review import Question
from ai_story.review_answers import ReviewStore, checkAnswer, loadStore, reviewBackupRoot, reviewPath, saveStore

RESOLUTION = Question(
  key="n-3.resolutions[0]", code="SEM001", nodeId="n-3", chapter=3, payload={"a": 1},
  candidateIds=("c-b", "i-x"), quotable={"n-3": "阿甲用青燈開門", "n-1": "阿甲拿到鑰匙，但鑰匙斷了"},
)
CHOICE = Question(
  key="n-4.choices[0]", code="SEM002", nodeId="n-4", chapter=4, payload={"b": 2},
  candidateIds=(), quotable={"n-4": "阿甲放走阿乙\n放走阿乙", "n-1": "阿乙救了阿甲", "s-1": "掌門是被毒死的"},
)


def resolutionAnswer(**override):
  answer = {
    "question": "n-3.resolutions[0]",
    "candidates": [
      {"id": "c-b", "status": "irrelevant", "blocked_by": "", "quote": "", "reason": "阿乙不會開鎖"},
      {"id": "i-x", "status": "blocked", "blocked_by": "n-1", "quote": "鑰匙斷了", "reason": ""},
    ],
  }
  answer.update(override)
  return answer


def candidate(index, **override):
  answer = resolutionAnswer()
  answer["candidates"][index].update(override)
  return answer


def choiceAnswer(**override):
  answer = {"question": "n-4.choices[0]", "verdict": "supported", "source": "n-1", "quote": "阿乙救了阿甲", "reason": ""}
  answer.update(override)
  return answer


def test_paths(tmp_path):
  assert reviewPath(tmp_path / "vol1.json") == tmp_path / "vol1.review.json"
  assert reviewBackupRoot(tmp_path / "vol1.json") == tmp_path / "vol1.review"


def test_missingStoreIsEmpty(tmp_path):
  store = loadStore(tmp_path / "vol2.json", [tmp_path / "vol1.json"])
  assert (store.exists, store.prior, store.asked, store.answers) == (False, ["vol1.json"], {}, {})


def test_saveAndLoadRoundTrip(tmp_path):
  planPath = tmp_path / "vol1.json"
  store = loadStore(planPath, [])
  store.asked = {"n-3.resolutions[0]": "h1"}
  store.answers = {"n-4.choices[0]": {"hash": "h2", "answer": choiceAnswer()}}
  saveStore(store)
  data = json.loads(reviewPath(planPath).read_text(encoding="utf-8"))
  assert data["schema"] == "review/1"
  loaded = loadStore(planPath, [])
  assert (loaded.exists, loaded.asked, loaded.answers) == (True, store.asked, store.answers)


def writeStore(planPath, **override):
  data = {"schema": "review/1", "prior": ["vol1.json"], "asked": {}, "answers": {}}
  data.update(override)
  reviewPath(planPath).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_priorMismatch(tmp_path):
  planPath = tmp_path / "vol2.json"
  writeStore(planPath)
  with pytest.raises(DataError, match="--prior vol1.json"):
    loadStore(planPath, [])


def test_priorMismatchWhenStoreHasNone(tmp_path):
  planPath = tmp_path / "vol2.json"
  writeStore(planPath, prior=[])
  with pytest.raises(DataError, match="沒有 --prior"):
    loadStore(planPath, [tmp_path / "vol1.json"])


def test_priorOrderIgnored(tmp_path):
  planPath = tmp_path / "vol3.json"
  writeStore(planPath, prior=["vol1.json", "vol2.json"])
  store = loadStore(planPath, [tmp_path / "vol2.json", tmp_path / "vol1.json"])
  assert store.exists


def test_badStoreFormat(tmp_path):
  planPath = tmp_path / "vol1.json"
  writeStore(planPath, prior=[], answers=[])
  with pytest.raises(DataError, match="vol1.review.json"):
    loadStore(planPath, [])


def test_badStoreJson(tmp_path):
  planPath = tmp_path / "vol1.json"
  reviewPath(planPath).write_text("{壞掉", encoding="utf-8")
  with pytest.raises(DataError, match="vol1.review.json"):
    loadStore(planPath, [])


def test_validAnswerNeedsMatchingHash(tmp_path):
  store = ReviewStore(path=tmp_path / "x.review.json", exists=True, prior=[], asked={}, answers={
    CHOICE.key: {"hash": CHOICE.hash, "answer": choiceAnswer()},
    RESOLUTION.key: {"hash": "old", "answer": resolutionAnswer()},
  })
  assert store.validAnswer(CHOICE) == choiceAnswer()
  assert store.validAnswer(RESOLUTION) is None


def test_sem001Valid():
  assert checkAnswer(RESOLUTION, resolutionAnswer()) is None


def test_sem001MissingCandidate():
  answer = resolutionAnswer()
  answer["candidates"].pop()
  assert "沒有作答" in checkAnswer(RESOLUTION, answer)


def test_sem001ExtraCandidate():
  answer = resolutionAnswer()
  answer["candidates"].append({"id": "i-q", "status": "irrelevant", "reason": "無關"})
  assert "不在候選清單" in checkAnswer(RESOLUTION, answer)


def test_sem001DuplicateCandidate():
  answer = resolutionAnswer()
  answer["candidates"].append(dict(answer["candidates"][0]))
  assert checkAnswer(RESOLUTION, answer) is not None


def test_badStatus():
  assert "status" in checkAnswer(RESOLUTION, candidate(0, status="maybe"))


def test_blockedByNotAttached():
  assert "n-9" in checkAnswer(RESOLUTION, candidate(1, blocked_by="n-9"))


def test_quoteNotVerbatim():
  assert "原文" in checkAnswer(RESOLUTION, candidate(1, quote="鑰匙壞了"))


def test_quoteStripped():
  assert checkAnswer(RESOLUTION, candidate(1, quote="  鑰匙斷了\n")) is None


def test_emptyQuoteRefused():
  assert checkAnswer(RESOLUTION, candidate(1, quote="  ")) is not None


@pytest.mark.parametrize("status", ["irrelevant", "available", "unknown"])
def test_reasonRequired(status):
  assert "reason" in checkAnswer(RESOLUTION, candidate(0, status=status, reason=" "))


def test_reasonMayBeOmittedForBlocked():
  answer = resolutionAnswer()
  del answer["candidates"][1]["reason"]
  assert checkAnswer(RESOLUTION, answer) is None


def test_sem002Valid():
  assert checkAnswer(CHOICE, choiceAnswer()) is None


def test_sem002SourceIsSecret():
  assert checkAnswer(CHOICE, choiceAnswer(source="s-1", quote="毒死")) is None


def test_sem002QuoteFromChoiceText():
  assert checkAnswer(CHOICE, choiceAnswer(source="n-4", quote="放走阿乙")) is None


def test_sem002BadVerdict():
  assert "verdict" in checkAnswer(CHOICE, choiceAnswer(verdict="yes"))


@pytest.mark.parametrize("verdict", ["not_supported", "unknown"])
def test_sem002ReasonRequired(verdict):
  assert "reason" in checkAnswer(CHOICE, choiceAnswer(verdict=verdict, reason=""))


def test_sem002SourceNotAttached():
  assert checkAnswer(CHOICE, choiceAnswer(source="n-2")) is not None


def test_answerNotObject():
  assert checkAnswer(CHOICE, "是") is not None
  assert checkAnswer(RESOLUTION, resolutionAnswer(candidates="全部無關")) is not None
  assert checkAnswer(RESOLUTION, candidate(0, reason=3)) is not None
