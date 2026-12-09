import json

import pytest

from .conftest import reg

API = "/api/v1"


@pytest.fixture(scope="module")
def demo():
    from app.db import SessionLocal
    from app.seed import seed
    with SessionLocal() as s:
        seed(s)


def login(client, email):
    r = client.post(f"{API}/auth/login", json={"businessId": "FAI-DEMO01", "email": email, "password": "Demo@123"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def ask(client, h, agent, q, **kw):
    r = client.post(f"{API}/agents/chat", headers=h, json={"agentId": agent, "message": q, "routed": True, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def cols_of(res):
    return [c for b in res["blocks"] if b["type"] == "table" for c in b["columns"]]


def metric_labels(res):
    return [m["label"] for b in res["blocks"] if b["type"] == "metrics" for m in b["items"]]


def test_staff_sees_only_operational_data(client, demo):
    h = login(client, "staff@demo.com")
    assert {a["id"] for a in client.get(f"{API}/agents", headers=h).json()} == {"inventory", "demand"}
    for path in ("/sales", "/employees", "/dashboard/manager", "/dashboard/owner", "/analytics/forecast", "/analytics/demand", "/users", "/branches"):
        assert client.get(API + path, headers=h).status_code == 403, path
    assert client.get(f"{API}/inventory", headers=h).status_code == 200
    assert all(c["totalSpend"] == 0 for c in client.get(f"{API}/customers", headers=h).json())
    inv = ask(client, h, "inventory", "Which products need restocking?")
    assert "Est. cost" not in cols_of(inv) and "Est. reorder cost" not in metric_labels(inv)
    # revenue / customer / staff topics are refused even when asked through an allowed agent, or a forbidden one
    for agent, q in (("inventory", "What is the total revenue?"), ("sales", "Summarize sales"), ("customers", "Which customers are at risk?"), ("staff", "How is staff performing?")):
        res = ask(client, h, agent, q)
        assert res["source"] == "denied" and "Access restricted" in res["blocks"][0]["text"], (agent, q)
    r = client.post(f"{API}/agents/route", headers=h, json={"message": "show total sales and revenue"}).json()
    assert r["agentId"] in ("inventory", "demand") and r.get("restricted") is True


def test_staff_cannot_be_granted_financial_permissions(client):
    code, h, _ = reg(client, "Role Test Salon", "o@roletest.com", city="Agra")
    b = client.get(f"{API}/branches/options", headers=h).json()[0]["id"]
    inv = client.post(f"{API}/users/invite", headers=h, json={"name": "Staff One", "email": "s@roletest.com", "branchIds": [b], "role": "STAFF",
                                                              "permissions": ["sales.view", "finance.confidential", "inventory.manage", "customers.manage", "ai.use"]}).json()
    assert inv["role"] == "STAFF" and "sales.view" not in inv["permissions"] and "finance.confidential" not in inv["permissions"]
    assert client.post(f"{API}/invitations/{inv['inviteToken']}/accept", json={"password": "Staff@1234"}).status_code == 200
    s = client.post(f"{API}/auth/login", json={"businessId": code, "email": "s@roletest.com", "password": "Staff@1234"}).json()
    assert s["user"]["role"] == "STAFF" and "sales.view" not in s["user"]["permissions"]
    sh = {"Authorization": "Bearer " + s["token"]}
    assert client.get(f"{API}/sales", headers=sh).status_code == 403
    assert client.post(f"{API}/customers", headers=sh, json={"branchId": b, "name": "Walk In", "phone": "5551"}).status_code == 200


def test_manager_confidential_finance_needs_owner_grant(client, demo):
    owner, mgr = login(client, "owner@demo.com"), login(client, "manager@demo.com")
    assert {a["id"] for a in client.get(f"{API}/agents", headers=mgr).json()} == {"sales", "customers", "inventory", "staff", "analyst", "demand"}
    assert ask(client, mgr, "sales", "Summarize sales")["source"] == "offline"
    res = ask(client, mgr, "customers", "Which customers are at risk?")
    assert "Lifetime spend" not in cols_of(res) and "Revenue at risk (3 mo)" not in metric_labels(res)
    assert "Access restricted" in ask(client, mgr, "customers", "Identify high-value customers")["blocks"][0]["text"]
    assert client.get(f"{API}/analytics/churn", headers=mgr).status_code == 403
    assert client.get(f"{API}/analytics/segmentation", headers=mgr).status_code == 403
    assert all(c["totalSpend"] == 0 for c in client.get(f"{API}/customers", headers=mgr).json())
    uid = next(u["id"] for u in client.get(f"{API}/users", headers=owner).json()["users"] if u["email"] == "manager@demo.com")
    base = client.get(f"{API}/users", headers=owner).json()["users"]
    perms = next(u["permissions"] for u in base if u["id"] == uid)
    try:  # the owner grants the confidential permission
        assert client.patch(f"{API}/users/{uid}", headers=owner, json={"permissions": perms + ["finance.confidential"]}).status_code == 200
        assert client.get(f"{API}/analytics/churn", headers=mgr).status_code == 200
        assert "Lifetime spend" in cols_of(ask(client, mgr, "customers", "Which customers are at risk?"))
        assert any(c["totalSpend"] > 0 for c in client.get(f"{API}/customers", headers=mgr).json())
    finally:
        client.patch(f"{API}/users/{uid}", headers=owner, json={"permissions": perms})
    assert client.get(f"{API}/analytics/churn", headers=mgr).status_code == 403
    # owner sees everything
    assert "Lifetime spend" in cols_of(ask(client, owner, "customers", "Which customers are at risk?"))


def test_hybrid_gemini_online_offline_and_privacy(client, demo, monkeypatch):
    from app import gemini
    from app.config import settings
    owner = login(client, "owner@demo.com")
    seen = {}

    def fake(q, agent, job, role, bt, facts):
        seen.update(q=q, facts=facts, role=role)
        return "Gemini says: here is your answer."
    # no key -> fully offline
    monkeypatch.setattr(settings, "gemini_api_key", "")
    r = ask(client, owner, "sales", "Summarize sales")
    assert r["source"] == "offline" and not any(b["type"] in ("ai_answer", "note") for b in r["blocks"])
    # key present -> Gemini writes the answer to the question; no full report unless asked for
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(gemini, "answer", fake)
    r = ask(client, owner, "staff", "how many staff members do we have")
    assert r["source"] == "gemini" and [b["type"] for b in r["blocks"]] == ["ai_answer"] and seen["q"] == "how many staff members do we have"
    emps = client.get(f"{API}/employees", headers=owner).json()
    assert seen["facts"]["headcount"]["total"] == len(emps)  # the real headcount is what Gemini receives
    # asking for detail adds the report blocks after the answer
    r = ask(client, owner, "customers", "Show a table of customers at risk")
    assert r["blocks"][0]["type"] == "ai_answer" and any(b["type"] == "table" for b in r["blocks"])
    sent = json.dumps(seen["facts"])
    custs = client.get(f"{API}/customers", headers=owner).json()
    assert not any(c["name"] in sent for c in custs) and not any(c["phone"] in sent for c in custs) and "Customer 1" in sent
    assert "@" not in sent  # no email addresses anywhere in what is sent
    # greetings never call Gemini
    seen.clear()
    r = ask(client, owner, "sales", "hi")
    assert not seen and r["blocks"][0]["type"] == "text" and "Sam" in r["blocks"][0]["text"] and r["blocks"][1]["type"] == "bullets"
    # online toggle off -> offline even with a key
    assert ask(client, owner, "sales", "Summarize sales", online=False)["source"] == "offline"
    # Gemini down -> graceful fallback, answer still useful
    monkeypatch.setattr(gemini, "answer", lambda *a, **k: None)
    r = ask(client, owner, "sales", "Summarize sales")
    assert r["source"] == "offline-fallback" and r["blocks"][-1]["type"] == "note" and any(b["type"] == "metrics" for b in r["blocks"])
    # a manager's facts never carry confidential spending
    monkeypatch.setattr(gemini, "answer", fake)
    ask(client, login(client, "manager@demo.com"), "customers", "Which customers are at risk?")
    low = json.dumps(seen["facts"]).lower()
    assert "spend" not in low and seen["role"] == "MANAGER"
    # staff facts: no purchasing costs
    ask(client, login(client, "staff@demo.com"), "inventory", "Which products need restocking?")
    assert "estreordercost" not in json.dumps(seen["facts"]).lower() and seen["role"] == "STAFF"


def test_offline_quick_answers_and_greeting(client, demo, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "gemini_api_key", "")
    owner = login(client, "owner@demo.com")
    emps = client.get(f"{API}/employees", headers=owner).json()
    r = ask(client, owner, "staff", "how many staff members?")
    assert len(r["blocks"]) == 1 and r["blocks"][0]["type"] == "text" and f"You have {len(emps)} staff" in r["blocks"][0]["text"]
    assert ask(client, owner, "staff", "hello")["blocks"][1]["type"] == "bullets"
    # asking for detail still gives the full analysis
    assert any(b["type"] == "table" for b in ask(client, owner, "staff", "show staff performance table")["blocks"])
    n = len(client.get(f"{API}/customers", headers=owner).json())
    assert f"You have {n} customer" in ask(client, owner, "customers", "how many customers do we have")["blocks"][0]["text"]
