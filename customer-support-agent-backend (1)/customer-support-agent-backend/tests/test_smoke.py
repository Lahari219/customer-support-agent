"""Smoke tests for the Customer Support Agent FastAPI backend."""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "integrations" in body


def test_chat_shipping_delay_flow():
    res = client.post(
        "/api/chat",
        json={
            "message": "Where is my delayed order ORD-9042?",
            "customer_id": "cust-101",
            "session_id": "test-session",
            "use_web_search": True,
            "use_hindsight": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["intent"] == "shipping_delay"
    assert len(body["trace"]) >= 4
    assert body["reply"]


def test_chat_billing_escalation_guardrail():
    res = client.post(
        "/api/chat",
        json={
            "message": "I was charged twice for order ORD-9088 and I am frustrated! Need a human supervisor immediately!",
            "customer_id": "cust-101",
            "session_id": "test-escalation",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["escalated"] is True
    assert body["ticket_id"] is not None
