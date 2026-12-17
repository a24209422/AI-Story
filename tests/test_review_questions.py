from ai_story.review import buildQuestions
from conftest import makeNode, makeProject

ENTITIES = {"c-a": "角色", "c-b": "角色", "i-x": "物品", "i-y": "物品", "i-z": "物品", "a-fly": "能力"}
WORLD_DATA = {
  "entities": [
    {"id": "c-a", "name": "阿甲"}, {"id": "c-b", "name": "阿乙"}, {"id": "i-x", "name": "鑰匙"},
    {"id": "i-y", "name": "青燈"}, {"id": "i-z", "name": "銅鏡"}, {"id": "a-fly", "name": "御風"},
  ],
  "secrets": [{"id": "s-1", "text": "掌門是被毒死的"}],
}


def resolution(means="i-y", who="c-a", setupRef="n-1"):
  return [{"who": who, "obstacle": "門被鎖住", "means": means, "setup_ref": setupRef}]


def choice(causeRef="n-1", knows=()):
  return [{"who": "c-a", "kind": "放手", "choice": "放走阿乙", "cause_ref": causeRef, "knows": list(knows)}]


def project(nodes, priorNodes=()):
  result = makeProject(nodes, priorNodes=priorNodes, entities=ENTITIES, secrets={"s-1": set()})
  result.worldData = WORLD_DATA
  return result


def richNodes():
  n1 = makeNode(
    1, "n-1", summary="阿甲拿到鑰匙", introduces=["i-x"],
    state_changes=[{"entity": "i-z", "change": "取得", "detail": ""}],
    abilities_used=[{"who": "c-a", "ability": "a-fly", "witnesses": []}],
    learns=[{"who": "c-a", "secret": "s-1"}],
  )
  n2 = makeNode(2, "n-2", summary="銅鏡又被找回", state_changes=[{"entity": "i-z", "change": "取得", "detail": ""}])
  n3 = makeNode(
    3, "n-3", summary="阿甲用青燈開門",
    cast=[{"who": "c-a", "where": ""}, {"who": "c-b", "where": ""}], resolutions=resolution(),
  )
  return [n1, n2, n3]


def test_resolutionAndChoiceQuestions():
  nodes = richNodes() + [makeNode(4, "n-4", summary="阿甲放走阿乙", choices=choice())]
  questions = buildQuestions(project(nodes))
  assert [q.key for q in questions] == ["n-3.resolutions[0]", "n-4.choices[0]"]
  assert [q.code for q in questions] == ["SEM001", "SEM002"]
  assert [q.chapter for q in questions] == [3, 4]
  assert [q.nodeId for q in questions] == ["n-3", "n-4"]


def test_naturalOrder():
  nodes = [makeNode(1, "n-1", introduces=["i-x"])]
  nodes += [makeNode(c, f"n-{c}", resolutions=resolution()) for c in (5, 10)]
  keys = [q.key for q in buildQuestions(project(nodes))]
  assert keys == ["n-5.resolutions[0]", "n-10.resolutions[0]"]


def test_resolutionsBeforeChoicesInSameNode():
  nodes = [makeNode(1, "n-1", introduces=["i-x"]), makeNode(2, "n-2", choices=choice(), resolutions=resolution())]
  assert [q.key for q in buildQuestions(project(nodes))] == ["n-2.resolutions[0]", "n-2.choices[0]"]


def test_candidatesCollected():
  question = buildQuestions(project(richNodes()))[0]
  assert question.candidateIds == ("a-fly", "c-b", "i-x", "i-z", "s-1")
  item = next(c for c in question.payload["candidates"] if c["id"] == "i-z")
  assert item == {"id": "i-z", "name": "銅鏡", "type": "物品", "sources": ["n-1", "n-2"]}
  castItem = next(c for c in question.payload["candidates"] if c["id"] == "c-b")
  assert castItem["sources"] == ["n-3"]


def test_secretCandidateUsesSecretText():
  question = buildQuestions(project(richNodes()))[0]
  item = next(c for c in question.payload["candidates"] if c["id"] == "s-1")
  assert (item["name"], item["type"]) == ("掌門是被毒死的", "秘密")


def test_candidatesExcluded():
  n1 = makeNode(
    1, "n-1", introduces=["i-y", "i-x", "c-b"],
    state_changes=[{"entity": "i-x", "change": "取得", "detail": ""}],
  )
  n2 = makeNode(2, "n-2", state_changes=[
    {"entity": "c-b", "change": "死亡", "detail": ""}, {"entity": "i-x", "change": "失去", "detail": ""},
  ])
  n3 = makeNode(3, "n-3", introduces=["i-z"], resolutions=resolution(setupRef="n-1"))
  n4 = makeNode(4, "n-4", introduces=["a-fly"])
  assert [q.code for q in buildQuestions(project([n1, n2, n3, n4]))] == []


def test_lostThenRegainedIsCandidate():
  n1 = makeNode(1, "n-1", state_changes=[{"entity": "i-x", "change": "失去", "detail": ""}])
  n2 = makeNode(2, "n-2", state_changes=[{"entity": "i-x", "change": "取得", "detail": ""}])
  n3 = makeNode(3, "n-3", resolutions=resolution())
  assert buildQuestions(project([n1, n2, n3]))[0].candidateIds == ("i-x",)


def test_otherCharactersAbilityOnlyWhenInCast():
  n1 = makeNode(1, "n-1", abilities_used=[{"who": "c-b", "ability": "a-fly", "witnesses": []}], introduces=["i-x"])
  absent = makeNode(2, "n-2", resolutions=resolution())
  assert buildQuestions(project([n1, absent]))[0].candidateIds == ("i-x",)
  present = makeNode(2, "n-2", cast=[{"who": "c-b", "where": ""}], resolutions=resolution())
  assert buildQuestions(project([n1, present]))[0].candidateIds == ("a-fly", "c-b", "i-x")


def test_priorNodesAreDataOnly():
  prior = makeNode(1, "n-1", introduces=["i-x"], resolutions=resolution(means="i-z"))
  current = makeNode(2, "n-2", resolutions=resolution(setupRef=""))
  questions = buildQuestions(project([current], priorNodes=[prior]))
  assert [q.key for q in questions] == ["n-2.resolutions[0]"]
  assert questions[0].candidateIds == ("i-x",)


def test_resolutionPayloadAndQuotable():
  question = buildQuestions(project(richNodes()))[0]
  payload = question.payload
  assert payload["code"] == "SEM001"
  assert payload["question"] == "c-a 用 i-y 解決「門被鎖住」的當下，手上是否有更直接、卻沒有被阻斷的辦法？"
  assert payload["setup"]["id"] == "n-1"
  assert "approved" not in payload["node"] and "basis" not in payload["node"]
  assert [n["id"] for n in payload["source_nodes"]] == ["n-1", "n-2", "n-3"]
  assert question.quotable == {"n-3": "阿甲用青燈開門", "n-1": "阿甲拿到鑰匙", "n-2": "銅鏡又被找回"}


def test_choicePayload():
  n1 = makeNode(1, "n-1", summary="阿乙救了阿甲")
  n2 = makeNode(2, "n-2", summary="阿甲在洞裡發現藥渣", learns=[{"who": "c-a", "secret": "s-1"}])
  n3 = makeNode(3, "n-3", summary="阿甲放走阿乙", choices=choice(knows=["s-1"]))
  question = buildQuestions(project([n1, n2, n3]))[0]
  assert question.code == "SEM002"
  assert question.candidateIds == ()
  assert question.payload["cause"]["id"] == "n-1"
  assert question.payload["choice"] == choice(knows=["s-1"])[0]
  assert question.payload["secrets"] == [{
    "id": "s-1", "text": "掌門是被毒死的", "learned_at": {"chapter": 2, "id": "n-2", "summary": "阿甲在洞裡發現藥渣"},
  }]
  assert question.payload["question"] == "c-a 的選擇「放走阿乙」，憑這個原因加上他當時知道的事，撐得起來嗎？"
  assert question.quotable == {"n-3": "阿甲放走阿乙\n放走阿乙", "n-1": "阿乙救了阿甲", "s-1": "掌門是被毒死的"}


def test_choiceSecretNeverLearned():
  nodes = [makeNode(1, "n-1"), makeNode(2, "n-2", choices=choice(knows=["s-1"]))]
  assert buildQuestions(project(nodes))[0].payload["secrets"][0]["learned_at"] is None


def chainNodes():
  return [makeNode(1, "n-1", summary="起因"), makeNode(2, "n-2", summary="無關"), makeNode(3, "n-3", choices=choice())]


def test_hashChangesWithAttachedNode():
  before = buildQuestions(project(chainNodes()))[0].hash
  nodes = chainNodes()
  nodes[0]["summary"] = "起因改了"
  assert buildQuestions(project(nodes))[0].hash != before


def test_hashIgnoresUnrelatedNode():
  before = buildQuestions(project(chainNodes()))[0].hash
  nodes = chainNodes()
  nodes[1]["summary"] = "無關也改了"
  assert buildQuestions(project(nodes))[0].hash == before


def test_hashIgnoresApproval():
  before = buildQuestions(project(chainNodes()))[0].hash
  nodes = chainNodes()
  nodes[2]["approved"] = False
  nodes[2]["basis"] = {"kind": "AI提案", "refs": ["d-2"]}
  assert buildQuestions(project(nodes))[0].hash == before
