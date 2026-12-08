"""AI tests. The Gemini HTTP layer is mocked: these verify request shape, parsing,
validation and fallback behaviour, NOT that Google's live service accepts your key."""
import json
from datetime import date, timedelta

import httpx
import pytest

from app.config import settings
from app.services import ai_service
from .conftest import shipment_payload

GOOD = {"risk_level": "high", "risk_score": 82, "predicted_delay_days": 4, "confidence": "medium",
        "summary": "Likely delay due to slow progress.",
        "risk_factors": [{"factor": "Slow progress", "severity": "high", "detail": "Behind plan."}],
        "recommendations": [{"action": "Ask carrier for revised ETA", "priority": "high", "rationale": "Plan ahead."}]}


def gemini_reply(text, status=200):
    def handler(request):
        handler.last = request
        return httpx.Response(status, json={"candidates": [{"content": {"parts": [{"text": text}]}}]}
                              if status == 200 else {"error": {"message": "boom"}})
    return handler


@pytest.fixture()
def with_key(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "FAKE-TEST-KEY-123")


def mock_gemini(monkeypatch, handler):
    monkeypatch.setattr(ai_service, "make_client",
                        lambda: httpx.Client(transport=httpx.MockTransport(handler)))


def make_shipment(client, auth, **over):
    return client.post("/api/shipments", headers=auth, json=shipment_payload(
        status="in_transit", progress_percent=10, ship_date=str(date.today() - timedelta(days=10)),
        estimated_delivery=str(date.today() + timedelta(days=2)), **over)).json()["id"]


def test_fallback_when_no_key(client, auth):
    sid = make_shipment(client, auth)
    r = client.post(f"/api/shipments/{sid}/analyze", headers=auth)
    assert r.status_code == 200
    a = r.json()
    assert a["source"] == "fallback_rules" and "not configured" in a["fallback_reason"]
    assert a["is_prediction"] is True and a["risk_level"] in ("medium", "high")
    assert a["recommendations"] and a["risk_factors"]
    # analysis must never alter the carrier-confirmed status
    assert client.get(f"/api/shipments/{sid}", headers=auth).json()["status"] == "in_transit"
    assert len(client.get(f"/api/shipments/{sid}/analyses", headers=auth).json()) == 1


def test_gemini_success_and_request_shape(client, auth, with_key, monkeypatch):
    h = gemini_reply(json.dumps(GOOD))
    mock_gemini(monkeypatch, h)
    sid = make_shipment(client, auth)
    a = client.post(f"/api/shipments/{sid}/analyze", headers=auth).json()
    assert a["source"] == "gemini" and a["risk_level"] == "high" and a["risk_score"] == 82
    req = h.last
    assert req.headers["x-goog-api-key"] == "FAKE-TEST-KEY-123"
    assert "FAKE-TEST-KEY" not in str(req.url)                       # key never in the URL
    body = json.loads(req.content)
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert "<shipment_data>" in body["contents"][0]["parts"][0]["text"]
    assert "FAKE-TEST-KEY" not in json.dumps(a)                      # key never returned to client
    s = client.get(f"/api/shipments/{sid}", headers=auth).json()
    assert s["risk_source"] == "gemini" and s["latest_analysis"]["id"] == a["id"]


def test_markdown_fenced_json_is_parsed(client, auth, with_key, monkeypatch):
    mock_gemini(monkeypatch, gemini_reply("```json\n" + json.dumps(GOOD) + "\n```"))
    sid = make_shipment(client, auth)
    assert client.post(f"/api/shipments/{sid}/analyze", headers=auth).json()["source"] == "gemini"


@pytest.mark.parametrize("text", ["I cannot help with that.", '{"risk_level": "high"}',
                                  json.dumps({**GOOD, "risk_score": "very high"}), "{broken json"])
def test_invalid_output_falls_back(client, auth, with_key, monkeypatch, text):
    mock_gemini(monkeypatch, gemini_reply(text))
    sid = make_shipment(client, auth)
    a = client.post(f"/api/shipments/{sid}/analyze", headers=auth).json()
    assert a["source"] == "fallback_rules" and a["fallback_reason"]


@pytest.mark.parametrize("code,expected", [(429, "rate limit"), (404, "not found"), (403, "API key"), (500, "HTTP 500")])
def test_api_errors_fall_back(client, auth, with_key, monkeypatch, code, expected):
    mock_gemini(monkeypatch, gemini_reply("", status=code))
    monkeypatch.setattr(ai_service.time, "sleep", lambda s: None)
    sid = make_shipment(client, auth)
    a = client.post(f"/api/shipments/{sid}/analyze", headers=auth).json()
    assert a["source"] == "fallback_rules" and expected.lower() in a["fallback_reason"].lower()


def test_network_failure_and_scan_short_circuits(client, auth, with_key, monkeypatch):
    calls = []

    def boom(request):
        calls.append(1)
        raise httpx.ConnectError("no network")
    mock_gemini(monkeypatch, boom)
    for _ in range(3):
        make_shipment(client, auth)
    r = client.post("/api/ai/scan?limit=3", headers=auth).json()
    assert r["analyzed"] == 3 and r["fallback_count"] == 3 and r["gemini_count"] == 0
    assert len(calls) == 1          # after a fatal error remaining shipments skip Gemini


def test_level_is_corrected_when_inconsistent_with_score(client, auth, with_key, monkeypatch):
    mock_gemini(monkeypatch, gemini_reply(json.dumps({**GOOD, "risk_level": "low", "risk_score": 90})))
    sid = make_shipment(client, auth)
    assert client.post(f"/api/shipments/{sid}/analyze", headers=auth).json()["risk_level"] == "high"


def test_delivered_shipment_is_rejected_and_status_endpoint(client, auth):
    sid = client.post("/api/shipments", headers=auth, json=shipment_payload(status="delivered")).json()["id"]
    assert client.post(f"/api/shipments/{sid}/analyze", headers=auth).status_code == 400
    assert client.get("/api/ai/status", headers=auth).json()["gemini_configured"] is False
