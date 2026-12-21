from __future__ import annotations

from fastapi.testclient import TestClient

from main import create_app


def test_api_contract_endpoints():
    client = TestClient(create_app())
    h = client.get("/api/v1/health").json()
    assert h["schedulerIntervalSeconds"] == 7 and h["schedulerStatus"] == "STOPPED" and h["apiStatus"] == "HEALTHY"
    d = client.get("/api/v1/dashboard?accountMode=LIVE_PAPER").json()
    assert d["account"]["startingCapital"] == "30000.00" and d["account"]["reservedCapital"] == "5000.00"
    assert d["account"]["realTradingEnabled"] is False and len(d["markets"]) == 4
    s = client.get("/api/v1/settings").json()
    assert s["schedulerIntervalSeconds"] == 7 and s["maxOpenPositions"] == 1 and s["forceCloseTimeIst"] == "15:20"
    replay = client.post("/api/v1/replay/start")
    assert replay.status_code == 200 and replay.json()["state"] == "BLOCKED"
