"""資安紀錄（docs/security-record.md）的四項風險，各自的自動驗證。"""
from __future__ import annotations

import logging

from ai_story.api.middleware import MAX_BODY_BYTES
from ai_story.api.services import lintService

from .conftest import FOG_HARBOR, createWork, setupFogHarbor

INJECTION = "'; DROP TABLE works; --"


def snapshot(client, workId, headers) -> dict:
  return {
    "work": client.get(f"/works/{workId}", headers=headers).json(),
    "decisions": client.get(f"/works/{workId}/decisions", headers=headers).json(),
    "volume": client.get(f"/works/{workId}/volumes/1", headers=headers).json(),
    "runs": client.get(f"/works/{workId}/volumes/1/lint-runs", headers=headers).json(),
  }


def crossRequests(workId: str, runId: str) -> list[tuple[str, str, dict | None]]:
  plan = (FOG_HARBOR / "vol1.json").read_text(encoding="utf-8")
  base = f"/works/{workId}"
  return [
    ("GET", base, None),
    ("PUT", f"{base}/world", {"world": {}}),
    ("POST", f"{base}/decisions", {"text": "乙想偷改"}),
    ("GET", f"{base}/decisions", None),
    ("PUT", f"{base}/volumes/1", plan),
    ("GET", f"{base}/volumes/1", None),
    ("POST", f"{base}/volumes/1/lint", {"gate": True}),
    ("GET", f"{base}/volumes/1/lint-runs", None),
    ("GET", f"{base}/volumes/1/lint-runs/{runId}", None),
    ("POST", f"{base}/volumes/1/nodes/n-3/approve", {"text": "乙代替甲同意"}),
  ]


def test_crossAccessEveryRoute(client, alice, bob):
  workId = setupFogHarbor(client, alice)
  runId = client.post(f"/works/{workId}/volumes/1/lint", json={"gate": False}, headers=alice).json()["id"]
  before = snapshot(client, workId, alice)
  for method, path, body in crossRequests(workId, runId):
    if isinstance(body, str):
      response = client.request(method, path, content=body.encode("utf-8"), headers={**bob, "Content-Type": "application/json"})
    else:
      response = client.request(method, path, json=body, headers=bob)
    assert response.status_code == 404, f"{method} {path} → {response.status_code}"
    assert response.json()["error"]["code"] == "not_found"
  assert snapshot(client, workId, alice) == before


def test_sqlInjectionStrings(client, alice):
  workId = createWork(client, alice, title=INJECTION)
  assert client.get(f"/works/{workId}", headers=alice).json()["title"] == INJECTION
  response = client.post(f"/works/{workId}/decisions", json={"text": INJECTION}, headers={**alice, "Idempotency-Key": INJECTION})
  assert response.status_code == 201
  assert response.json()["text"] == INJECTION
  replay = client.post(f"/works/{workId}/decisions", json={"text": INJECTION}, headers={**alice, "Idempotency-Key": INJECTION})
  assert replay.status_code == 200
  otherId = createWork(client, alice, title="之後的作品")
  assert client.get(f"/works/{otherId}", headers=alice).status_code == 200


def test_oversizedBodyIs413(client, alice):
  workId = createWork(client, alice)
  body = b"{" + b" " * MAX_BODY_BYTES + b"}"
  response = client.put(f"/works/{workId}/volumes/1", content=body, headers={**alice, "Content-Type": "application/json"})
  assert response.status_code == 413
  assert response.json()["error"]["code"] == "payload_too_large"


def test_oversizedStreamIs413(client, alice):
  workId = createWork(client, alice)

  def chunks():
    for _ in range(MAX_BODY_BYTES // 65536 + 2):
      yield b" " * 65536

  response = client.put(f"/works/{workId}/volumes/1", content=chunks(), headers={**alice, "Content-Type": "application/json"})
  assert response.status_code == 413
  assert response.json()["error"]["code"] == "payload_too_large"


def test_internalErrorHidesDetails(client, alice, monkeypatch):
  workId = setupFogHarbor(client, alice)

  def explode(project, gate):
    raise RuntimeError("內部祕密細節")

  monkeypatch.setattr(lintService, "runLint", explode)
  response = client.post(f"/works/{workId}/volumes/1/lint", json={"gate": False}, headers=alice)
  assert response.status_code == 500
  assert response.json()["error"]["code"] == "internal_error"
  assert response.json()["error"]["request_id"]
  assert "內部祕密細節" not in response.text
  assert "Traceback" not in response.text


def test_logsHaveNoSecrets(client, alice, caplog):
  caplog.set_level(logging.INFO, logger="ai_story.api")
  token = alice["Authorization"].removeprefix("Bearer ")
  workId = createWork(client, alice)
  path = f"/works/{workId}/decisions"
  client.post(path, json={"text": "只有作者知道的原話"}, headers=alice)
  lines = [record.getMessage() for record in caplog.records if record.name == "ai_story.api"]
  assert any("POST" in line and path in line and "201" in line for line in lines)
  fullLog = caplog.text + "\n".join(lines)
  assert token not in fullLog
  assert "只有作者知道的原話" not in fullLog


def test_requestLogReachesServerConsole(app):
  # 沒設 handler 時 INFO 會被 Python 預設的 WARNING 門檻吞掉，跑起來的伺服器看不到請求日誌
  logger = logging.getLogger("ai_story.api")
  assert logger.isEnabledFor(logging.INFO)
  assert logger.handlers


def test_databaseErrorsHideParameters(app):
  # 資料庫例外會寫進伺服器日誌；參數裡可能有作者原話，不能跟著印出來
  with app.state.sessionFactory() as session:
    assert session.get_bind().hide_parameters is True
