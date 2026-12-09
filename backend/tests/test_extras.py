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


def test_settings_owner_edits_others_cannot(client, demo):
    o, m = login(client, "owner@demo.com"), login(client, "manager@demo.com")
    assert client.get(f"{API}/business", headers=m).json()["businessId"] == "FAI-DEMO01"
    assert client.patch(f"{API}/business", headers=m, json={"phone": "1"}).status_code == 403
    r = client.patch(f"{API}/business", headers=o, json={"phone": "+91 90000 00000", "city": "Meerut"})
    assert r.status_code == 200 and r.json()["phone"] == "+91 90000 00000" and r.json()["businessId"] == "FAI-DEMO01"
    assert client.patch(f"{API}/business", headers=o, json={"name": "x"}).status_code == 400


def test_notifications_follow_role(client, demo):
    o, s = login(client, "owner@demo.com"), login(client, "staff@demo.com")
    cats = lambda h: {n["category"] for n in client.get(f"{API}/notifications", headers=h).json()}  # noqa: E731
    assert {"Inventory", "Appointments", "Sales"} <= cats(o)
    assert "Sales" not in cats(s) and "Team" not in cats(s) and "Inventory" in cats(s)
    lv = [n["level"] for n in client.get(f"{API}/notifications", headers=o).json()]
    assert lv == sorted(lv, key=lambda x: {"danger": 0, "warning": 1, "info": 2}[x])


def test_report_summary_scope_and_permissions(client, demo):
    o, m, s = login(client, "owner@demo.com"), login(client, "rahul@demo.com"), login(client, "staff@demo.com")
    full = client.get(f"{API}/reports/summary", headers=o).json()
    assert full["kpis"]["sales"] > 0 and len(full["daily"]) == 30 and abs(sum(x["revenue"] for x in full["byBranch"]) - full["kpis"]["revenue"]) < 1
    mine = client.get(f"{API}/reports/summary", headers=m).json()
    assert [b["name"] for b in mine["byBranch"]] == ["Meerut"] and mine["kpis"]["revenue"] < full["kpis"]["revenue"]
    assert client.get(f"{API}/reports/summary", headers=s).status_code == 403
    assert client.get(f"{API}/reports/summary?frm=2026-05-01&to=2026-04-01", headers=o).status_code == 400
    assert client.get(f"{API}/reports/summary?frm=2020-01-01&to=2026-04-01", headers=o).status_code == 400
