from ai_story.approval import approvalReason
from ai_story.rules_basic import checkApproval, checkBasis
from conftest import codes, makeNode, makeProject

CHOICE = {"who": "c-a", "kind": "放手", "choice": "", "cause_ref": "n-2", "knows": []}


def test_proposalNeedsApproval():
  node = makeNode(1, "n-1", basis={"kind": "AI提案", "refs": []}, approved=False)
  assert approvalReason(node, makeProject([node])) == "AI提案"


def test_derivedWithChoiceNeedsApproval():
  n2 = makeNode(2, "n-2")
  n3 = makeNode(3, "n-3", basis={"kind": "推導", "refs": ["n-2"]}, approved=False, choices=[CHOICE])
  assert approvalReason(n3, makeProject([n2, n3])) == "推導帶新選擇或新手段"


def test_derivedWithIntroducesNeedsApproval():
  n1 = makeNode(1, "n-1")
  n2 = makeNode(2, "n-2", basis={"kind": "推導", "refs": ["n-1"]}, introduces=["i-x"])
  assert approvalReason(n2, makeProject([n1, n2])) == "推導帶新選擇或新手段"


def test_derivedFromUnapproved():
  n1 = makeNode(1, "n-1", basis={"kind": "AI提案", "refs": []}, approved=False)
  n2 = makeNode(2, "n-2", basis={"kind": "推導", "refs": ["n-1"]}, approved=False)
  assert approvalReason(n2, makeProject([n1, n2])) == "由未同意的節點推導"


def test_derivedFromApprovedProposalIsFine():
  n1 = makeNode(1, "n-1", basis={"kind": "AI提案", "refs": ["d-1"]}, approved=True)
  n2 = makeNode(2, "n-2", basis={"kind": "推導", "refs": ["n-1"]})
  assert approvalReason(n2, makeProject([n1, n2])) is None


def test_plainDerivedNeedsNothing():
  n1 = makeNode(1, "n-1")
  n2 = makeNode(2, "n-2", basis={"kind": "推導", "refs": ["n-1"]})
  assert approvalReason(n2, makeProject([n1, n2])) is None


def test_cyclicDerivedTerminates():
  n3 = makeNode(3, "n-3", basis={"kind": "推導", "refs": ["n-4"]})
  n4 = makeNode(4, "n-4", basis={"kind": "推導", "refs": ["n-3"]})
  project = makeProject([n3, n4])
  assert approvalReason(n3, project) is None
  assert approvalReason(n4, project) is None


def test_approvedProposalWithoutDecisionIsPlan004():
  node = makeNode(1, "n-1", basis={"kind": "AI提案", "refs": []}, approved=True)
  assert codes(checkBasis(makeProject([node]))) == ["PLAN004"]


def test_authorWithoutDecisionIsPlan004():
  node = makeNode(1, "n-1", basis={"kind": "作者", "refs": ["i-x"]})
  assert codes(checkBasis(makeProject([node]))) == ["PLAN004"]


def test_settingWithoutWorldRefIsPlan004():
  node = makeNode(1, "n-1", basis={"kind": "設定庫", "refs": []})
  assert codes(checkBasis(makeProject([node]))) == ["PLAN004"]


def test_derivedPointingForwardIsPlan004():
  n1 = makeNode(1, "n-1", basis={"kind": "推導", "refs": ["n-2"]})
  assert "PLAN004" in codes(checkBasis(makeProject([n1, makeNode(2, "n-2")])))


def test_plainNodeUnapprovedIsPlan004():
  node = makeNode(1, "n-1", approved=False)
  assert codes(checkBasis(makeProject([node]))) == ["PLAN004"]


def test_unapprovedProposalIsPlan005():
  node = makeNode(1, "n-1", basis={"kind": "AI提案", "refs": []}, approved=False)
  findings = checkApproval(makeProject([node]))
  assert codes(findings) == ["PLAN005"]
  assert "AI提案" in findings[0].message


def test_approvedWithDecisionPasses():
  node = makeNode(1, "n-1", basis={"kind": "AI提案", "refs": ["d-1"]}, approved=True)
  project = makeProject([node])
  assert checkBasis(project) == []
  assert checkApproval(project) == []


def test_longDerivedChainInPriors():
  priors = [makeNode(1, "n-1")]
  for chapter in range(2, 1001):
    priors.append(makeNode(chapter, f"n-{chapter}", basis={"kind": "推導", "refs": [f"n-{chapter - 1}"]}))
  node = makeNode(1001, "n-1001", basis={"kind": "推導", "refs": ["n-1000"]})
  assert approvalReason(node, makeProject([node], priorNodes=priors)) is None
