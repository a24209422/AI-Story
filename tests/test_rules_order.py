from ai_story.rules_order import checkCauses, checkSetups
from conftest import codes, makeNode, makeProject


def resolution(setupRef):
  return [{"who": "c-a", "obstacle": "", "means": "i-x", "setup_ref": setupRef}]


def choice(causeRef):
  return [{"who": "c-a", "kind": "放手", "choice": "", "cause_ref": causeRef, "knows": []}]


def test_setupAfterResolution():
  project = makeProject([makeNode(2, "n-2", resolutions=resolution("n-3")), makeNode(3, "n-3", introduces=["i-x"])])
  assert codes(checkSetups(project)) == ["PLAN010"]


def test_setupSameChapter():
  project = makeProject([makeNode(2, "n-2", introduces=["i-x"], resolutions=resolution("n-2"))])
  assert codes(checkSetups(project)) == ["PLAN010"]


def test_setupNodeDoesNotShowMeans():
  project = makeProject([makeNode(1, "n-1"), makeNode(2, "n-2", resolutions=resolution("n-1"))])
  assert codes(checkSetups(project)) == ["PLAN011"]


def test_setupViaAcquire():
  n1 = makeNode(1, "n-1", state_changes=[{"entity": "i-x", "change": "取得", "detail": ""}])
  assert checkSetups(makeProject([n1, makeNode(2, "n-2", resolutions=resolution("n-1"))])) == []


def test_setupViaAbilityUsed():
  n1 = makeNode(1, "n-1", abilities_used=[{"who": "c-a", "ability": "i-x", "witnesses": []}])
  assert checkSetups(makeProject([n1, makeNode(2, "n-2", resolutions=resolution("n-1"))])) == []


def test_setupInPriorVolume():
  prior = makeNode(1, "n-1", introduces=["i-x"])
  assert checkSetups(makeProject([makeNode(2, "n-2", resolutions=resolution("n-1"))], priorNodes=[prior])) == []


def test_missingSetupExceptChapterOne():
  assert checkSetups(makeProject([makeNode(1, "n-1", resolutions=resolution(""))])) == []
  assert codes(checkSetups(makeProject([makeNode(2, "n-2", resolutions=resolution(""))]))) == ["PLAN012"]


def test_unknownSetupRefSkipped():
  assert checkSetups(makeProject([makeNode(2, "n-2", resolutions=resolution("n-9"))])) == []


def test_causeAfterChoice():
  project = makeProject([makeNode(2, "n-2", choices=choice("n-3")), makeNode(3, "n-3")])
  assert codes(checkCauses(project)) == ["PLAN020"]


def test_causeWithoutChange():
  project = makeProject([makeNode(1, "n-1", changes=[]), makeNode(2, "n-2", choices=choice("n-1"))])
  assert codes(checkCauses(project)) == ["PLAN021"]


def test_goodCausePasses():
  project = makeProject([makeNode(1, "n-1"), makeNode(2, "n-2", choices=choice("n-1"))])
  assert checkCauses(project) == []
