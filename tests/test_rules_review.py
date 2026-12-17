import json

import pytest

from ai_story.lint import runLint
from ai_story.report import formatJson, formatText
from ai_story.review import buildQuestions
from ai_story.review_answers import ReviewStore
from ai_story.rules_review import PendingItem, reviewFindings
from conftest import makeNode, makeProject

ENTITIES = {"c-a": "角色", "c-b": "角色", "i-x": "物品", "i-y": "物品", "i-z": "物品"}


def resolution(means):
  return {"who": "c-a", "obstacle": "門被鎖住", "means": means, "setup_ref": "n-1"}


def choice():
  return {"who": "c-a", "kind": "放手", "choice": "放走阿乙", "cause_ref": "n-1", "knows": []}


def makeReviewProject(resolutions=("i-y",), choices=0, decisions=None, **n2Overrides):
  n1 = makeNode(1, "n-1", summary="阿甲拿到鑰匙", introduces=["i-x", "i-y", "i-z"])
  n2 = makeNode(
    2, "n-2", summary="阿甲開門", resolutions=[resolution(m) for m in resolutions],
    choices=[choice() for _ in range(choices)], **n2Overrides,
  )
  return makeProject([n1, n2], entities=ENTITIES, decisions=decisions)


def emptyStore(tmp_path=None):
  return ReviewStore(path=None, exists=False, prior=[])


def storeWith(project, *answers):
  store = emptyStore()
  questions = {q.key: q for q in buildQuestions(project)}
  for answer in answers:
    store.answers[answer["question"]] = {"hash": questions[answer["question"]].hash, "answer": answer}
  return store


def resolutionAnswer(key="n-2.resolutions[0]", ids=("i-x", "i-z"), status="irrelevant", reason="沒用"):
  return {"question": key, "candidates": [{"id": i, "status": status, "reason": reason} for i in ids]}


def choiceAnswer(verdict="supported", reason=""):
  return {"question": "n-2.choices[0]", "verdict": verdict, "source": "n-1", "quote": "拿到鑰匙", "reason": reason}


def test_unansweredGivesSem000PerNode():
  project = makeReviewProject(resolutions=("i-y", "i-z"))
  findings, pending = reviewFindings(project, emptyStore())
  assert [(f.code, f.node, f.chapter) for f in findings] == [("SEM000", "n-2", 2)]
  assert "n-2.resolutions[0]" in findings[0].message and "n-2.resolutions[1]" in findings[0].message
  assert pending == []


def test_staleAnswerGivesSem000():
  project = makeReviewProject()
  store = storeWith(project, resolutionAnswer())
  project.nodes[0]["summary"] = "阿甲拿到斷掉的鑰匙"
  assert [f.code for f in reviewFindings(project, store)[0]] == ["SEM000"]


def test_availableGivesSem001():
  project = makeReviewProject()
  answer = resolutionAnswer()
  answer["candidates"][0] = {"id": "i-x", "status": "available", "reason": "鑰匙就在身上"}
  findings, pending = reviewFindings(project, storeWith(project, answer))
  assert [f.code for f in findings] == ["SEM001"]
  assert findings[0].message == "n-2.resolutions[0]：用 i-y 解決困境，但 i-x（i-x）當場可用：鑰匙就在身上"
  assert pending == []


def test_availableUsesWorldName():
  project = makeReviewProject()
  project.worldData = {"entities": [{"id": "i-x", "name": "鑰匙"}]}
  answer = resolutionAnswer()
  answer["candidates"][0] = {"id": "i-x", "status": "available", "reason": "就在身上"}
  findings, _ = reviewFindings(project, storeWith(project, answer))
  assert "鑰匙（i-x）當場可用" in findings[0].message


def test_unknownGoesPending():
  project = makeReviewProject()
  answer = resolutionAnswer()
  answer["candidates"][1] = {"id": "i-z", "status": "unknown", "reason": "不知道銅鏡在誰手上"}
  findings, pending = reviewFindings(project, storeWith(project, answer))
  assert findings == []
  assert pending == [PendingItem(2, "n-2", "n-2.resolutions[0]", "i-z：不知道銅鏡在誰手上")]


def test_availableWinsOverUnknown():
  project = makeReviewProject()
  answer = resolutionAnswer()
  answer["candidates"] = [
    {"id": "i-x", "status": "unknown", "reason": "不清楚"}, {"id": "i-z", "status": "available", "reason": "可用"},
  ]
  findings, pending = reviewFindings(project, storeWith(project, answer))
  assert [f.code for f in findings] == ["SEM001"] and pending == []


def test_notSupportedGivesSem002():
  project = makeReviewProject(resolutions=(), choices=1)
  findings, _ = reviewFindings(project, storeWith(project, choiceAnswer("not_supported", "原因太輕")))
  assert [(f.code, f.message) for f in findings] == [("SEM002", "n-2.choices[0]：選擇撐不住：原因太輕")]


def test_choiceUnknownPending():
  project = makeReviewProject(resolutions=(), choices=1)
  _, pending = reviewFindings(project, storeWith(project, choiceAnswer("unknown", "缺動機")))
  assert pending == [PendingItem(2, "n-2", "n-2.choices[0]", "缺動機")]


def test_supportedNothing():
  project = makeReviewProject(resolutions=(), choices=1)
  assert reviewFindings(project, storeWith(project, choiceAnswer())) == ([], [])


def test_noQuestionsNothing():
  project = makeReviewProject(resolutions=())
  assert reviewFindings(project, emptyStore()) == ([], [])


def test_noStoreSkipsReview():
  result = runLint(makeReviewProject(), gate=True)
  assert result.review is None and result.errors == []


def test_gateSem000IsError():
  result = runLint(makeReviewProject(), gate=True, store=emptyStore())
  assert [f.code for f in result.errors] == ["SEM000"]
  assert result.review.skipped is False


def test_draftSem000IsWarning():
  result = runLint(makeReviewProject(), gate=False, store=emptyStore())
  assert result.errors == [] and [f.code for f in result.warnings] == ["SEM000"]


def test_reviewSkippedOnPlanErrors():
  project = makeReviewProject()
  project.nodes[1]["resolutions"][0]["setup_ref"] = "n-9"
  result = runLint(project, gate=False, store=emptyStore())
  assert [f.code for f in result.errors] == ["PLAN002"]
  assert not any(f.code.startswith("SEM") for f in result.warnings)
  assert result.review.skipped is True


def test_gateOnlyPlan005DoesNotSkip():
  project = makeReviewProject(basis={"kind": "AI提案", "refs": []}, approved=False)
  result = runLint(project, gate=True, store=emptyStore())
  assert [f.code for f in result.errors] == ["PLAN005", "SEM000"]
  assert result.review.skipped is False


def test_acceptSem001():
  decisions = [{"id": "d-1", "text": "", "date": "2026-12-17", "accepts": [{"code": "SEM001", "node": "n-2"}]}]
  project = makeReviewProject(decisions=decisions)
  answer = resolutionAnswer()
  answer["candidates"][0] = {"id": "i-x", "status": "available", "reason": "可用"}
  result = runLint(project, gate=True, store=storeWith(project, answer))
  assert result.errors == [] and result.warnings == []
  assert [f.code for f in result.accepted] == ["SEM001"]


def pendingResult():
  project = makeReviewProject()
  answer = resolutionAnswer()
  answer["candidates"][1] = {"id": "i-z", "status": "unknown", "reason": "不知道銅鏡在誰手上"}
  return runLint(project, gate=False, store=storeWith(project, answer))


def test_reportPendingSection():
  lines = formatText(pendingResult()).splitlines()
  assert lines[-3:] == ["待核對：", "第2章 n-2 n-2.resolutions[0]：i-z：不知道銅鏡在誰手上", "錯誤 0、警告 0、已接受 0、待核對 1"]


def test_reportSkippedLine():
  project = makeReviewProject()
  project.nodes[1]["resolutions"][0]["setup_ref"] = "n-9"
  lines = formatText(runLint(project, gate=False, store=emptyStore())).splitlines()
  assert lines[-2:] == ["語意檢查略過：先修錯誤", "錯誤 1、警告 0、已接受 0、待核對 0"]


def test_jsonUnchangedWithoutReview():
  data = json.loads(formatJson(runLint(makeReviewProject(), gate=False)))
  assert "pending" not in data and "review_skipped" not in data


def test_jsonPending():
  data = json.loads(formatJson(pendingResult()))
  assert data["pending"] == [
    {"chapter": 2, "node": "n-2", "question": "n-2.resolutions[0]", "reason": "i-z：不知道銅鏡在誰手上"},
  ]
  assert data["review_skipped"] is False


@pytest.mark.parametrize("spec,expected", [
  ("SEM001@n-5", {"code": "SEM001", "node": "n-5"}), ("SEM002@n-1", {"code": "SEM002", "node": "n-1"}),
])
def test_parseAcceptSem(spec, expected):
  from ai_story.decisions import parseAccept
  assert parseAccept(spec) == expected


def test_parseAcceptSem000Refused():
  from ai_story.decisions import parseAccept
  with pytest.raises(ValueError):
    parseAccept("SEM000@n-5")


@pytest.mark.parametrize("broken", [
  {"question": "n-2.choices[0]"},
  {"question": "n-2.choices[0]", "verdict": "unknown"},
  {"question": "n-2.choices[0]", "verdict": "not_suported", "reason": "拼錯"},
])
def test_handBrokenChoiceAnswerTreatedAsUnanswered(broken):
  project = makeReviewProject(resolutions=(), choices=1)
  findings, pending = reviewFindings(project, storeWith(project, broken))
  assert [f.code for f in findings] == ["SEM000"] and pending == []


def test_handBrokenResolutionAnswerTreatedAsUnanswered():
  project = makeReviewProject()
  broken = {"question": "n-2.resolutions[0]", "candidates": "全部無關"}
  findings, _ = reviewFindings(project, storeWith(project, broken))
  assert [f.code for f in findings] == ["SEM000"]
