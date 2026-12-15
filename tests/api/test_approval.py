"""同意節點：記決定、改節點、連帶更新、失敗時全部不改。"""
from __future__ import annotations

from conftest import makeNode

from ai_story.api.services import approvalService

from .conftest import makePlan, setupFogHarbor, setupWorkWithDecision

PROPOSAL = {"kind": "AI提案", "refs": ["d-1"]}
CHOICE = [{"who": "c-a", "kind": "背叛", "choice": "", "cause_ref": "", "knows": []}]


def approve(client, workId, headers, nodeId, number=1, text="我同意"):
  return client.post(f"/works/{workId}/volumes/{number}/nodes/{nodeId}/approve", json={"text": text}, headers=headers)


def gateCodes(client, workId, headers, number=1):
  body = client.post(f"/works/{workId}/volumes/{number}/lint", json={"gate": True}, headers=headers).json()
  return [finding["code"] for finding in body["result"]["findings"]]


def nodeOf(client, workId, headers, nodeId, number=1):
  plan = client.get(f"/works/{workId}/volumes/{number}", headers=headers).json()["plan"]
  return next(node for node in plan["chapters"] if node["id"] == nodeId)


def decisionCount(client, workId, headers):
  return len(client.get(f"/works/{workId}/decisions", headers=headers).json())


def derived(chapter, nodeId, source, **overrides):
  return makeNode(chapter, nodeId, basis={"kind": "推導", "refs": [source]}, approved=False, **overrides)


def setupChain(client, headers, **n5):
  workId = setupWorkWithDecision(client, headers)
  chapters = [
    makeNode(3, "n-3", basis=PROPOSAL, approved=False),
    derived(5, "n-5", "n-3", **n5),
    derived(7, "n-7", "n-5"),
  ]
  client.put(f"/works/{workId}/volumes/1", json=makePlan(chapters), headers=headers)
  return workId


def test_approveFogHarbor(client, alice):
  workId = setupFogHarbor(client, alice)
  response = approve(client, workId, alice, "n-3", text="第三章沈青把通行證給阿禾，我同意")
  assert response.status_code == 200
  assert response.json()["decision"]["id"] == "d-4"
  assert response.json()["cascaded"] == []
  assert gateCodes(client, workId, alice) == []


def test_approvalPersists(client, alice):
  workId = setupFogHarbor(client, alice)
  approve(client, workId, alice, "n-3", text="同意第三章")
  volume = client.get(f"/works/{workId}/volumes/1", headers=alice).json()
  node = nodeOf(client, workId, alice, "n-3")
  assert node["approved"] is True
  assert "d-4" in node["basis"]["refs"]
  assert volume["version"] == 2
  decisions = client.get(f"/works/{workId}/decisions", headers=alice).json()
  assert decisions[-1]["id"] == "d-4"
  assert decisions[-1]["text"] == "同意第三章"


def test_approveTwiceIs409(client, alice):
  workId = setupFogHarbor(client, alice)
  approve(client, workId, alice, "n-3")
  response = approve(client, workId, alice, "n-3")
  assert response.status_code == 409
  assert response.json()["error"]["message"] == "這個節點已經同意過"
  assert decisionCount(client, workId, alice) == 4


def test_approveNotNeededIs409(client, alice):
  workId = setupFogHarbor(client, alice)
  response = approve(client, workId, alice, "n-1")
  assert response.status_code == 409
  assert response.json()["error"]["message"] == "這個節點不需要同意"
  assert decisionCount(client, workId, alice) == 3


def test_unknownNodeIs404(client, alice):
  workId = setupFogHarbor(client, alice)
  response = approve(client, workId, alice, "n-99")
  assert response.status_code == 404
  assert response.json()["error"]["message"] == "找不到這個節點"


def test_blankTextIs422(client, alice):
  workId = setupFogHarbor(client, alice)
  assert approve(client, workId, alice, "n-3", text="  ").status_code == 422
  assert decisionCount(client, workId, alice) == 3


def test_cascadeSameVolume(client, alice):
  workId = setupChain(client, alice)
  response = approve(client, workId, alice, "n-3")
  assert response.status_code == 200
  assert response.json()["cascaded"] == [{"volume": 1, "node": "n-5"}, {"volume": 1, "node": "n-7"}]
  codes = gateCodes(client, workId, alice)
  assert "PLAN004" not in codes
  assert "PLAN005" not in codes
  assert nodeOf(client, workId, alice, "n-7")["basis"]["refs"] == ["n-5"]


def test_cascadeAcrossVolumes(client, alice):
  workId = setupWorkWithDecision(client, alice)
  client.put(f"/works/{workId}/volumes/1", json=makePlan([makeNode(3, "n-3", basis=PROPOSAL, approved=False)]), headers=alice)
  client.put(f"/works/{workId}/volumes/2", json=makePlan([derived(5, "n-5", "n-3")]), headers=alice)
  response = approve(client, workId, alice, "n-3")
  assert response.json()["cascaded"] == [{"volume": 2, "node": "n-5"}]
  assert client.get(f"/works/{workId}/volumes/2", headers=alice).json()["version"] == 2
  assert nodeOf(client, workId, alice, "n-5", number=2)["approved"] is True
  assert "PLAN004" not in gateCodes(client, workId, alice, number=2)


def test_derivedWithChoiceNotCascaded(client, alice):
  workId = setupChain(client, alice, choices=CHOICE)
  response = approve(client, workId, alice, "n-3")
  assert {"volume": 1, "node": "n-5"} not in response.json()["cascaded"]
  assert nodeOf(client, workId, alice, "n-5")["approved"] is False


def test_failureRollsBack(client, alice, monkeypatch):
  workId = setupChain(client, alice)

  def explode(project):
    raise RuntimeError("boom")

  monkeypatch.setattr(approvalService, "cascadeApprovals", explode)
  response = approve(client, workId, alice, "n-3")
  assert response.status_code == 500
  assert decisionCount(client, workId, alice) == 1
  assert client.get(f"/works/{workId}/volumes/1", headers=alice).json()["version"] == 1
  assert nodeOf(client, workId, alice, "n-3")["approved"] is False


def test_duplicateNodeIdsRejected(client, alice):
  # 不同卷用了相同代號時，同意的判斷會混在一起，可能把需要同意的節點連帶改掉，先擋下
  workId = setupWorkWithDecision(client, alice)
  client.put(f"/works/{workId}/volumes/1", json=makePlan([makeNode(3, "n-3", basis=PROPOSAL, approved=False)]), headers=alice)
  client.put(f"/works/{workId}/volumes/2", json=makePlan([
    makeNode(6, "n-6", basis=PROPOSAL, approved=False),
    derived(8, "n-3", "n-6"),
  ]), headers=alice)
  response = approve(client, workId, alice, "n-3")
  assert response.status_code == 409
  assert "n-3" in response.json()["error"]["message"]
  assert decisionCount(client, workId, alice) == 1
  assert nodeOf(client, workId, alice, "n-3", number=2)["approved"] is False
