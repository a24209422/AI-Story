from ai_story.rules_basic import checkConcrete, checkDuplicates, checkRefs
from conftest import codes, makeNode, makeProject


def test_unknownEntityInCast():
  project = makeProject([makeNode(1, "n-1", cast=[{"who": "c-zzz", "where": ""}])])
  assert [(f.code, f.node) for f in checkRefs(project)] == [("PLAN002", "n-1")]


def test_emptyStringRefsAreFine():
  node = makeNode(
    1, "n-1",
    cast=[{"who": "c-a", "where": ""}],
    resolutions=[{"who": "c-a", "obstacle": "", "means": "i-x", "setup_ref": ""}],
  )
  assert checkRefs(makeProject([node])) == []


def test_payoffMustBeThread():
  project = makeProject([makeNode(1, "n-1", payoffs=["c-a"])])
  assert codes(checkRefs(project)) == ["PLAN002"]


def test_knowsMustBeSecret():
  choice = {"who": "c-a", "kind": "背叛", "choice": "", "cause_ref": "", "knows": ["i-x"]}
  assert codes(checkRefs(makeProject([makeNode(1, "n-1", choices=[choice])]))) == ["PLAN002"]


def test_refToPriorNodeIsFine():
  choice = {"who": "c-a", "kind": "放手", "choice": "", "cause_ref": "n-1", "knows": []}
  node = makeNode(2, "n-2", choices=[choice])
  assert checkRefs(makeProject([node], priorNodes=[makeNode(1, "n-1")])) == []


def test_unknownDecisionRef():
  project = makeProject([makeNode(1, "n-1", basis={"kind": "作者", "refs": ["d-9"]})])
  assert codes(checkRefs(project)) == ["PLAN002"]


def test_priorProblemsNotReported():
  project = makeProject([makeNode(2, "n-2")], priorNodes=[makeNode(1, "n-1", cast=[{"who": "c-zzz", "where": ""}])])
  assert checkRefs(project) == []


def test_duplicateChapterWithPrior():
  project = makeProject([makeNode(1, "n-5")], priorNodes=[makeNode(1, "n-1")])
  assert [(f.code, f.node) for f in checkDuplicates(project)] == [("PLAN003", "n-5")]


def test_duplicateId():
  project = makeProject([makeNode(1, "n-1"), makeNode(2, "n-1")])
  assert "PLAN003" in codes(checkDuplicates(project))


def test_emptyChangesIsAbstract():
  project = makeProject([makeNode(1, "n-1", changes=[])])
  assert codes(checkConcrete(project)) == ["PLAN006"]
