from ai_story.rules_state import checkDeaths, checkSecrets, checkThreads
from conftest import codes, makeNode, makeProject

SECRETS = {"s-x": set()}
DEATH = [{"entity": "c-b", "change": "死亡", "detail": ""}]


def test_actsOnUnknownSecret():
  project = makeProject([makeNode(1, "n-1", acts_on=[{"who": "c-a", "secret": "s-x"}])], secrets=SECRETS)
  assert codes(checkSecrets(project)) == ["PLAN030"]


def test_learnedInPriorVolume():
  prior = makeNode(1, "n-1", learns=[{"who": "c-a", "secret": "s-x"}])
  node = makeNode(2, "n-2", acts_on=[{"who": "c-a", "secret": "s-x"}])
  assert checkSecrets(makeProject([node], priorNodes=[prior], secrets=SECRETS)) == []


def test_otherCharacterLearnedDoesNotCount():
  n1 = makeNode(1, "n-1", learns=[{"who": "c-b", "secret": "s-x"}])
  n2 = makeNode(2, "n-2", acts_on=[{"who": "c-a", "secret": "s-x"}])
  assert codes(checkSecrets(makeProject([n1, n2], secrets=SECRETS))) == ["PLAN030"]


def test_learnAndActSameChapter():
  node = makeNode(1, "n-1", learns=[{"who": "c-a", "secret": "s-x"}], acts_on=[{"who": "c-a", "secret": "s-x"}])
  assert checkSecrets(makeProject([node], secrets=SECRETS)) == []


def test_learnLaterDoesNotCount():
  n1 = makeNode(1, "n-1", acts_on=[{"who": "c-a", "secret": "s-x"}])
  n2 = makeNode(2, "n-2", learns=[{"who": "c-a", "secret": "s-x"}])
  assert codes(checkSecrets(makeProject([n1, n2], secrets=SECRETS))) == ["PLAN030"]


def test_knownByInWorld():
  node = makeNode(1, "n-1", choices=[{"who": "c-a", "kind": "背叛", "choice": "", "cause_ref": "", "knows": ["s-x"]}])
  assert checkSecrets(makeProject([node], secrets={"s-x": {"c-a"}})) == []


def test_choiceKnowsUnknownSecret():
  node = makeNode(1, "n-1", choices=[{"who": "c-a", "kind": "背叛", "choice": "", "cause_ref": "", "knows": ["s-x"]}])
  assert codes(checkSecrets(makeProject([node], secrets=SECRETS))) == ["PLAN030"]


def test_deadCharacterActs():
  n1 = makeNode(1, "n-1", state_changes=DEATH)
  n2 = makeNode(2, "n-2", cast=[{"who": "c-b", "where": ""}])
  assert codes(checkDeaths(makeProject([n1, n2]))) == ["PLAN031"]


def test_deathChapterItselfAllowed():
  n1 = makeNode(1, "n-1", state_changes=DEATH, cast=[{"who": "c-b", "where": ""}])
  assert checkDeaths(makeProject([n1])) == []


def test_deathInPriorVolume():
  prior = makeNode(1, "n-1", state_changes=DEATH)
  node = makeNode(2, "n-2", choices=[{"who": "c-b", "kind": "背叛", "choice": "", "cause_ref": "", "knows": []}])
  assert codes(checkDeaths(makeProject([node], priorNodes=[prior]))) == ["PLAN031"]


def test_flashbackAllowed():
  n1 = makeNode(1, "n-1", state_changes=DEATH)
  n2 = makeNode(2, "n-2", cast=[{"who": "c-b", "where": ""}], is_flashback=True)
  assert checkDeaths(makeProject([n1, n2])) == []


def test_payoffWithoutSetup():
  project = makeProject([makeNode(2, "n-2", payoffs=["t-x"])], threads={"t-x": None})
  assert codes(checkThreads(project)) == ["PLAN040"]


def test_setupAndPayoffSameChapter():
  project = makeProject([makeNode(2, "n-2", setups=["t-x"], payoffs=["t-x"])], threads={"t-x": None})
  assert checkThreads(project) == []


def test_threadOverdue():
  project = makeProject([makeNode(1, "n-1", setups=["t-x"]), makeNode(2, "n-2")], threads={"t-x": 2})
  assert [(f.code, f.node) for f in checkThreads(project)] == [("PLAN041", "n-2")]


def test_threadOverdueAttachesToNextChapter():
  project = makeProject([makeNode(1, "n-1", setups=["t-x"]), makeNode(3, "n-3")], threads={"t-x": 2})
  assert [(f.code, f.node) for f in checkThreads(project)] == [("PLAN041", "n-3")]


def test_threadPaidOnTime():
  project = makeProject([makeNode(1, "n-1", setups=["t-x"]), makeNode(2, "n-2", payoffs=["t-x"])], threads={"t-x": 2})
  assert checkThreads(project) == []


def test_threadDueLaterNotReported():
  project = makeProject([makeNode(1, "n-1", setups=["t-x"])], threads={"t-x": 5})
  assert checkThreads(project) == []


def test_threadDueInPriorVolumeNotReported():
  project = makeProject([makeNode(3, "n-3")], priorNodes=[makeNode(1, "n-1", setups=["t-x"])], threads={"t-x": 1})
  assert checkThreads(project) == []
