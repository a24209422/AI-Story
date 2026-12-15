"""作者決定：發號、原話照存、Idempotency-Key、越權。"""
from __future__ import annotations

from datetime import date

from .conftest import createWork


def post(client, workId, headers, text="懷錶識破假帳", accepts=None, key=None):
  extra = {"Idempotency-Key": key} if key is not None else {}
  body = {"text": text, "accepts": accepts or []}
  return client.post(f"/works/{workId}/decisions", json=body, headers={**headers, **extra})


def listCodes(client, workId, headers):
  return [item["id"] for item in client.get(f"/works/{workId}/decisions", headers=headers).json()]


def test_firstDecisionIsD1(client, alice):
  workId = createWork(client, alice)
  response = post(client, workId, alice)
  assert response.status_code == 201
  assert response.json()["id"] == "d-1"
  assert response.json()["date"] == date.today().isoformat()


def test_codesIncrease(client, alice):
  workId = createWork(client, alice)
  assert post(client, workId, alice, "一").json()["id"] == "d-1"
  assert post(client, workId, alice, "二").json()["id"] == "d-2"
  assert listCodes(client, workId, alice) == ["d-1", "d-2"]


def test_textKeptVerbatim(client, alice):
  workId = createWork(client, alice)
  assert post(client, workId, alice, " 原話 ").json()["text"] == " 原話 "


def test_blankTextIs422(client, alice):
  workId = createWork(client, alice)
  response = post(client, workId, alice, "   ")
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"
  assert listCodes(client, workId, alice) == []


def test_gateCodeInAcceptsIs422(client, alice):
  workId = createWork(client, alice)
  response = post(client, workId, alice, accepts=[{"code": "PLAN005", "node": "n-3"}])
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"


def test_idempotencyKeyTooLongIs422(client, alice):
  workId = createWork(client, alice)
  response = post(client, workId, alice, key="k" * 101)
  assert response.status_code == 422
  assert response.json()["error"]["code"] == "validation_failed"


def test_replaySameKey(client, alice):
  workId = createWork(client, alice)
  first = post(client, workId, alice, key="abc")
  second = post(client, workId, alice, key="abc")
  assert first.status_code == 201
  assert second.status_code == 200
  assert second.json() == first.json()
  assert listCodes(client, workId, alice) == ["d-1"]


def test_sameKeyDifferentBodyIs409(client, alice):
  workId = createWork(client, alice)
  post(client, workId, alice, "一", key="abc")
  response = post(client, workId, alice, "二", key="abc")
  assert response.status_code == 409
  assert response.json()["error"]["code"] == "conflict"
  assert listCodes(client, workId, alice) == ["d-1"]


def test_sameKeyOtherWorkCreates(client, alice):
  first = createWork(client, alice)
  second = createWork(client, alice, title="第二部")
  post(client, first, alice, key="abc")
  response = post(client, second, alice, key="abc")
  assert response.status_code == 201
  assert response.json()["id"] == "d-1"


def test_codesArePerWork(client, alice, bob):
  post(client, createWork(client, alice), alice)
  response = post(client, createWork(client, bob), bob)
  assert response.json()["id"] == "d-1"


def test_otherUsersDecisionsIs404(client, alice, bob):
  workId = createWork(client, alice)
  post(client, workId, alice)
  assert post(client, workId, bob).status_code == 404
  assert client.get(f"/works/{workId}/decisions", headers=bob).status_code == 404
  assert listCodes(client, workId, alice) == ["d-1"]
