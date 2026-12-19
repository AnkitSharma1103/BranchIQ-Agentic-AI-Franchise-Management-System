import pytest
from sqlalchemy import select

from .conftest import reg

API = "/api/v1"


@pytest.fixture(scope="module")
def demo(client_factory=None):
    from app.db import SessionLocal
    from app.seed import seed
    with SessionLocal() as s:
        seed(s)


def login(client, email):
    r = client.post(f"{API}/auth/login", json={"businessId": "FAI-DEMO01", "email": email, "password": "Demo@123"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


QUESTIONS = {"sales": ["Summarize this month’s sales", "Compare branch performance", "Identify revenue changes"],
             "customers": ["Which customers are at risk?", "Identify high-value customers", "Show customer retention insights"],
             "inventory": ["Which products need restocking?"], "staff": ["How is staff performing?", "Who are my top performers?"],
             "analyst": ["Analyze business performance", "Identify weaknesses", "Recommend improvements"], "demand": ["Predict future appointments", "Identify high-demand services"]}


def test_every_agent_answers_from_real_data(client, demo):
    h = login(client, "owner@demo.com")
    assert len(client.get(f"{API}/agents", headers=h).json()) == 6
    for agent, qs in QUESTIONS.items():
        for q in qs:
            r = client.post(f"{API}/agents/chat", headers=h, json={"agentId": agent, "message": q, "routed": True})
            assert r.status_code == 200, (agent, q, r.text)
            blocks = r.json()["blocks"]
            assert blocks and blocks[0]["type"] == "text", (agent, q)
    r = client.post(f"{API}/agents/chat", headers=h, json={"agentId": "sales", "message": "Summarize this month’s sales", "routed": True}).json()
    assert any(b["type"] == "metrics" for b in r["blocks"]) and any(b["type"] == "table" for b in r["blocks"])


def test_supervisor_routing_and_handoff(client, demo):
    h = login(client, "owner@demo.com")
    assert client.post(f"{API}/agents/route", headers=h, json={"message": "Which products need restocking?"}).json()["agentId"] == "inventory"
    assert client.post(f"{API}/agents/route", headers=h, json={"message": "blah"}).json()["fallback"] is True
    r = client.post(f"{API}/agents/chat", headers=h, json={"agentId": "sales", "message": "Which products need restocking?", "routed": False}).json()
    assert r["blocks"][0]["type"] == "handoff" and r["blocks"][0]["agentId"] == "inventory"
    assert client.post(f"{API}/agents/chat", headers=h, json={"agentId": "nope", "message": "hi"}).status_code == 400
    assert client.post(f"{API}/agents/route", headers=h, json={"message": "  "}).status_code == 400


def test_analytics_endpoints(client, demo):
    h = login(client, "owner@demo.com")
    f = client.get(f"{API}/analytics/forecast", headers=h).json()
    assert len(f["forecast"]) == 30 and f["totals"]["next30"] > 0
    s = client.get(f"{API}/analytics/segmentation", headers=h).json()
    assert s["total"] == sum(x["count"] for x in s["segments"])
    c = client.get(f"{API}/analytics/churn", headers=h).json()
    assert c["scored"] > 0 and len(c["distribution"]) == 3
    d = client.get(f"{API}/analytics/demand", headers=h).json()
    assert len(d["series"]) == 28 and d["expectedNext7"] >= d["bookedNext7"]


def test_manager_agent_only_sees_own_branch(client, demo):
    h = login(client, "rahul@demo.com")  # Meerut only
    r = client.post(f"{API}/agents/chat", headers=h, json={"agentId": "sales", "message": "Summarize sales", "routed": True}).json()
    table = next(b for b in r["blocks"] if b["type"] == "table")
    assert [row[0] for row in table["rows"]] == ["Meerut"]
    assert client.get(f"{API}/analytics/forecast", headers=h).status_code == 200
    other = client.get(f"{API}/branches/options", headers=login(client, "owner@demo.com")).json()
    hapur = next(b["id"] for b in other if b["name"] == "Hapur")
    assert client.get(f"{API}/analytics/churn?branchId={hapur}", headers=h).status_code == 403


def test_agents_cannot_see_other_business_and_runs_are_logged(client, demo):
    _, h, _ = reg(client, "Empty Salon", "e@empty.com", city="Nowhere")
    r = client.post(f"{API}/agents/chat", headers=h, json={"agentId": "sales", "message": "Summarize sales", "routed": True}).json()
    assert "no completed sales" in r["blocks"][0]["text"]
    assert not any(n in str(client.post(f"{API}/agents/chat", headers=h, json={"agentId": "analyst", "message": "Analyze business", "routed": True}).json()) for n in ("Meerut", "Modinagar", "Hapur", "Royal"))
    from app.db import SessionLocal
    from app.models import AIAgentRun
    with SessionLocal() as db:
        assert db.scalars(select(AIAgentRun)).first() is not None
    assert client.get(f"{API}/agents").status_code == 401
