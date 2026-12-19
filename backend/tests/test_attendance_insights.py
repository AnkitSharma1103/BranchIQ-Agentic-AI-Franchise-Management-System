from datetime import date, timedelta

import pytest

API = "/api/v1"


@pytest.fixture(scope="module")
def demo():
    from app.db import SessionLocal
    from app.seed import seed
    with SessionLocal() as s:
        seed(s)


def login(client, email):
    r = client.post(f"{API}/auth/login", json={"businessId": "FAI-DEMO01", "email": email, "password": "Demo@123"})
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_attendance_mark_update_and_scope(client, demo):
    o, m, s = login(client, "owner@demo.com"), login(client, "rahul@demo.com"), login(client, "staff@demo.com")
    today = date.today().isoformat()
    sheet = client.get(f"{API}/attendance?date={today}", headers=o).json()
    assert sheet["date"] == today and len(sheet["rows"]) > 10 and {r["branchName"] for r in sheet["rows"]} == {"Modinagar", "Meerut", "Hapur"}
    mine = client.get(f"{API}/attendance?date={today}", headers=m).json()["rows"]
    assert {r["branchName"] for r in mine} == {"Meerut"}
    emp = mine[0]["employeeId"]
    # mark, then update the same day (one row per employee per day)
    assert client.post(f"{API}/attendance", headers=m, json={"employeeId": emp, "date": today, "status": "Late", "checkIn": "09:45", "checkOut": "18:00"}).json()["status"] == "Late"
    assert client.post(f"{API}/attendance", headers=m, json={"employeeId": emp, "date": today, "status": "Absent", "checkIn": "09:00"}).json()["checkIn"] is None
    row = next(r for r in client.get(f"{API}/attendance?date={today}", headers=m).json()["rows"] if r["employeeId"] == emp)
    assert row["status"] == "Absent"
    # rules
    assert client.post(f"{API}/attendance", headers=m, json={"employeeId": emp, "date": (date.today() + timedelta(days=1)).isoformat(), "status": "Present"}).status_code == 400
    assert client.post(f"{API}/attendance", headers=m, json={"employeeId": emp, "date": today, "status": "Present", "checkIn": "10:00", "checkOut": "09:00"}).status_code == 400
    assert client.post(f"{API}/attendance", headers=m, json={"employeeId": emp, "date": today, "status": "Nope"}).status_code == 400
    other = next(r["employeeId"] for r in client.get(f"{API}/attendance?date={today}", headers=o).json()["rows"] if r["branchName"] == "Hapur")
    assert client.post(f"{API}/attendance", headers=m, json={"employeeId": other, "date": today, "status": "Present"}).status_code == 404  # another branch
    assert client.get(f"{API}/attendance?date={today}", headers=s).status_code == 403  # staff
    assert client.post(f"{API}/attendance", headers=s, json={"employeeId": emp, "date": today, "status": "Present"}).status_code == 403
    assert client.delete(f"{API}/attendance/{emp}/{today}", headers=m).status_code == 200


def test_attendance_summary_math(client):
    from .conftest import reg
    code, h, _ = reg(client, "Att Salon", "o@att.com", city="Pune")
    b = client.get(f"{API}/branches/options", headers=h).json()[0]["id"]
    e = client.post(f"{API}/employees", headers=h, json={"branchId": b, "name": "Worker", "position": "Stylist"}).json()["id"]
    for i, st in enumerate(["Present", "Present", "Late", "Half-day", "Absent", "On leave"]):
        day = (date.today() - timedelta(days=i + 1)).isoformat()
        assert client.post(f"{API}/attendance", headers=h, json={"employeeId": e, "date": day, "status": st}).status_code == 200
    r = client.get(f"{API}/attendance/summary", headers=h).json()["rows"][0]
    # worked days = 5 (leave excluded); credit = 1+1+1+0.5+0 = 3.5 -> 70.0%
    assert (r["present"], r["late"], r["halfDay"], r["absent"], r["onLeave"], r["rate"]) == (2, 1, 1, 1, 1, 70.0)
    # another business never sees this employee
    code2, h2, _ = reg(client, "Other Att", "o@other-att.com", city="Pune")
    assert client.get(f"{API}/attendance/summary", headers=h2).json()["rows"] == []
    assert client.post(f"{API}/attendance", headers=h2, json={"employeeId": e, "date": date.today().isoformat(), "status": "Present"}).status_code == 404


def test_staff_agent_uses_attendance(client, demo):
    o = login(client, "owner@demo.com")
    r = client.post(f"{API}/agents/chat", headers=o, json={"agentId": "staff", "message": "How is staff performing?", "routed": True}).json()
    assert "Attendance (30d)" in [c for b in r["blocks"] if b["type"] == "table" for c in b["columns"]]
    assert "Avg attendance (30d)" in [m["label"] for b in r["blocks"] if b["type"] == "metrics" for m in b["items"]]


def test_saved_insights_roles_and_visibility(client, demo, monkeypatch):
    from app import gemini
    from app.config import settings
    o, m = login(client, "owner@demo.com"), login(client, "manager@demo.com")
    ask = lambda h, agent, q: client.post(f"{API}/agents/chat", headers=h, json={"agentId": agent, "message": q, "routed": True}).json()  # noqa: E731
    # manual save of an offline answer; saving twice is idempotent
    a = ask(m, "sales", "Summarize sales")
    assert a["runId"]
    s1 = client.post(f"{API}/ai/insights", headers=m, json={"runId": a["runId"]}).json()
    s2 = client.post(f"{API}/ai/insights", headers=m, json={"runId": a["runId"]}).json()
    assert s1["id"] == s2["id"] and s1["source"] == "offline" and s1["blocks"]
    # a user can't save someone else's run
    assert client.post(f"{API}/ai/insights", headers=o, json={"runId": a["runId"]}).status_code == 404
    # a Gemini-written answer can be saved too and is marked as such
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    monkeypatch.setattr(gemini, "answer", lambda *a, **k: "Gemini insight text")
    g = ask(o, "customers", "Which customers are at risk?")
    assert g["source"] == "gemini"
    assert client.post(f"{API}/ai/insights", headers=o, json={"runId": g["runId"]}).json()["source"] == "gemini"
    owner_list = client.get(f"{API}/ai/insights", headers=o).json()
    assert any(i["source"] == "gemini" and i["model"] for i in owner_list) and any(i["id"] == s1["id"] for i in owner_list)  # owner sees the whole business
    # manager sees only their own, never the owner's
    mgr_list = client.get(f"{API}/ai/insights", headers=m).json()
    assert [i["id"] for i in mgr_list] == [s1["id"]]
    # confidential insight is hidden once access is revoked
    monkeypatch.setattr(settings, "gemini_api_key", "")
    uid = next(u for u in client.get(f"{API}/users", headers=o).json()["users"] if u["email"] == "manager@demo.com")
    perms = uid["permissions"]
    try:
        client.patch(f"{API}/users/{uid['id']}", headers=o, json={"permissions": perms + ["finance.confidential"]})
        conf = ask(m, "customers", "Which customers are at risk?")
        cs = client.post(f"{API}/ai/insights", headers=m, json={"runId": conf["runId"]}).json()
        assert cs["id"] in [i["id"] for i in client.get(f"{API}/ai/insights", headers=m).json()]
    finally:
        client.patch(f"{API}/users/{uid['id']}", headers=o, json={"permissions": perms})
    assert cs["id"] not in [i["id"] for i in client.get(f"{API}/ai/insights", headers=m).json()]
    # delete: owner any, manager own only
    assert client.delete(f"{API}/ai/insights/{s1['id']}", headers=o).status_code == 200
    assert client.delete(f"{API}/ai/insights/{s1['id']}", headers=m).status_code == 404
    # denied answers have no run to save
    st = login(client, "staff@demo.com")
    d = client.post(f"{API}/agents/chat", headers=st, json={"agentId": "sales", "message": "Summarize sales", "routed": True}).json()
    assert d["source"] == "denied" and "runId" not in d
