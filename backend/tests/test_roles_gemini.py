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
    # no key -> fully offline
    monkeypatch.setattr(settings, "gemini_api_key", "")
    r = ask(client, owner, "sales", "Summarize sales")
    assert r["source"] == "offline" and not any(b["type"] in ("ai_insight", "note") for b in r["blocks"])
    # key present + Gemini answers -> offline facts + an AI-labelled insight
    seen = {}
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(gemini, "insight", lambda q, a, role, bt, facts: seen.update(facts=facts, role=role) or "Revenue is healthy. Suggestion: promote Hapur.")
    r = ask(client, owner, "customers", "Which customers are at risk?")
    assert r["source"] == "gemini" and r["blocks"][-1]["type"] == "ai_insight" and any(b["type"] == "table" for b in r["blocks"])
    sent = json.dumps(seen["facts"])
    names = [c["name"] for c in client.get(f"{API}/customers", headers=owner).json()]
    phones = [c["phone"] for c in client.get(f"{API}/customers", headers=owner).json()]
    assert not any(n in sent for n in names) and not any(p in sent for p in phones) and "Customer 1" in sent
    # online toggle off -> offline even with a key
    assert ask(client, owner, "sales", "Summarize sales", online=False)["source"] == "offline"
    # Gemini down -> graceful fallback, answer still complete
    monkeypatch.setattr(gemini, "insight", lambda *a, **k: None)
    r = ask(client, owner, "sales", "Summarize sales")
    assert r["source"] == "offline-fallback" and r["blocks"][-1]["type"] == "note" and any(b["type"] == "metrics" for b in r["blocks"])
    # a manager's facts to Gemini respect the same limits (no lifetime spend)
    monkeypatch.setattr(gemini, "insight", lambda q, a, role, bt, facts: seen.update(facts=facts, role=role) or "ok")
    ask(client, login(client, "manager@demo.com"), "customers", "Which customers are at risk?")
    assert "Lifetime spend" not in json.dumps(seen["facts"]) and seen["role"] == "MANAGER"
