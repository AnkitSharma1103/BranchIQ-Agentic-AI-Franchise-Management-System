import re

from .conftest import reg, seed_registration_verification

API = "/api/v1"


def test_registration_and_login(client):
    code, h, j = reg(client, "Alpha Salon", "a@alpha.com")
    assert re.fullmatch(r"FAI-[A-Z0-9]{6}", code)
    assert j["user"]["role"] == "OWNER" and len(j["branches"]) == 1
    assert "password" not in str(j).lower()
    bad = client.post(f"{API}/auth/login", json={"businessId": code, "email": "a@alpha.com", "password": "wrong"})
    assert bad.status_code == 401
    assert client.post(f"{API}/auth/login", json={"businessId": "FAI-NOPE00", "email": "a@alpha.com", "password": "x"}).status_code == 404
    dup = client.post(f"{API}/businesses/register", json={"business": {"name": "Alpha Salon", "type": "salon"}, "operations": {},
                        "verificationToken": seed_registration_verification("a@alpha.com"),
                        "owner": {"fullName": "X Y", "email": "a@alpha.com", "password": "Secret@123"}})
    assert dup.status_code == 409


def test_protected_routes_need_token(client):
    assert client.get(f"{API}/customers").status_code == 401
    assert client.get(f"{API}/customers", headers={"Authorization": "Bearer junk"}).status_code == 401


def flow(client, h):
    br = client.get(f"{API}/branches/options", headers=h).json()[0]["id"]
    c = client.post(f"{API}/customers", headers=h, json={"branchId": br, "name": "Sneha K", "phone": "+91 90000 11111"})
    assert c.status_code == 200, c.text
    return br, c.json()


def test_customer_duplicate_phone_and_sale_kpis(client):
    code, h, _ = reg(client, "Beta Salon", "b@beta.com")
    br, cust = flow(client, h)
    assert client.post(f"{API}/customers", headers=h, json={"branchId": br, "name": "Dup", "phone": "+91 90000  11111"}).status_code == 409
    s = client.post(f"{API}/sales", headers=h, json={"branchId": br, "customerId": cust["id"], "item": "Haircut", "category": "Hair", "amount": 600, "payment": "UPI"})
    assert s.status_code == 200 and s.json()["txn"].startswith("TXN-")
    client.post(f"{API}/sales", headers=h, json={"branchId": br, "item": "Facial", "category": "Skin", "amount": 1500, "payment": "Cash"})
    d = client.get(f"{API}/dashboard/owner", headers=h).json()
    assert d["kpis"]["revenue"] == 2100 and d["kpis"]["customers"] == 1
    hist = client.get(f"{API}/customers/{cust['id']}/history", headers=h).json()
    assert len(hist["sales"]) == 1


def test_business_specific_customer_and_sale_details_persist(client):
    _, h, _ = reg(client, "BrightPath Academy", "academy@example.com", btype="education")
    br = client.get(f"{API}/branches/options", headers=h).json()[0]["id"]
    student = client.post(f"{API}/customers", headers=h, json={
        "branchId": br, "name": "Aarav Sharma", "phone": "+91 90000 22222",
        "details": {"grade": "Class 8", "guardianName": "Anita Sharma"},
    })
    assert student.status_code == 200, student.text
    assert student.json()["details"] == {"grade": "Class 8", "guardianName": "Anita Sharma"}

    sale = client.post(f"{API}/sales", headers=h, json={
        "branchId": br, "customerId": student.json()["id"], "item": "Course Enrolment",
        "category": "Courses", "amount": 12000, "payment": "UPI",
        "details": {"courseLevel": "Intermediate"},
    })
    assert sale.status_code == 200, sale.text
    assert sale.json()["details"] == {"courseLevel": "Intermediate"}
    assert client.get(f"{API}/sales", headers=h).json()[0]["details"] == {"courseLevel": "Intermediate"}
    assert client.patch(f"{API}/customers/{student.json()['id']}", headers=h, json={
        "details": {"grade": "Class 9", "guardianName": "Anita Sharma"},
    }).json()["details"]["grade"] == "Class 9"
    invalid = client.post(f"{API}/customers", headers=h, json={
        "branchId": br, "name": "Invalid Student", "phone": "+91 90000 33333", "details": ["not", "an", "object"],
    })
    assert invalid.status_code == 400


def test_inventory_ledger_and_appointment_creates_sale(client):
    code, h, _ = reg(client, "Gamma Salon", "g@gamma.com")
    br, cust = flow(client, h)
    it = client.post(f"{API}/inventory", headers=h, json={"branchId": br, "name": "Shampoo", "category": "Hair", "quantity": 10, "reorderLevel": 5, "unitPrice": 800}).json()
    up = client.patch(f"{API}/inventory/{it['id']}", headers=h, json={"quantity": 3, "reason": "sold at counter"}).json()
    assert up["status"] == "Low stock"
    from app.db import SessionLocal
    from app.models import InventoryTransaction
    from sqlalchemy import select
    with SessionLocal() as db:
        ch = [t.change for t in db.scalars(select(InventoryTransaction).where(InventoryTransaction.item_id == it["id"]).order_by(InventoryTransaction.created_at))]
    assert ch == [10, -7]
    emp = client.post(f"{API}/employees", headers=h, json={"branchId": br, "name": "Stylist A", "position": "Stylist"}).json()
    ap = client.post(f"{API}/appointments", headers=h, json={"branchId": br, "customerId": cust["id"], "employeeId": emp["id"], "service": "Haircut", "date": "2030-01-01", "time": "11:30", "price": 600}).json()
    done = client.patch(f"{API}/appointments/{ap['id']}", headers=h, json={"status": "Completed"}).json()
    assert done["saleCreated"] is True
    again = client.patch(f"{API}/appointments/{ap['id']}", headers=h, json={"status": "Completed"}).json()
    assert again["saleCreated"] is False
    assert len(client.get(f"{API}/sales", headers=h).json()) == 1


def test_manager_scope_and_permissions(client):
    code, h, _ = reg(client, "Delta Salon", "d@delta.com")
    b1 = client.get(f"{API}/branches/options", headers=h).json()[0]["id"]
    b2 = client.post(f"{API}/branches", headers=h, json={"name": "Second", "city": "Hapur"}).json()["id"]
    inv = client.post(f"{API}/users/invite", headers=h, json={"name": "Mgr One", "email": "m@delta.com", "branchIds": [b1]}).json()
    tok = inv["inviteToken"]
    assert client.post(f"{API}/invitations/{tok}/accept", json={"password": "Manager@123"}).status_code == 200
    assert client.post(f"{API}/invitations/{tok}/accept", json={"password": "Manager@123"}).status_code == 404
    m = client.post(f"{API}/auth/login", json={"businessId": code, "email": "m@delta.com", "password": "Manager@123"}).json()
    mh = {"Authorization": "Bearer " + m["token"]}
    assert [b["id"] for b in client.get(f"{API}/branches/options", headers=mh).json()] == [b1]
    assert client.get(f"{API}/customers?branchId={b2}", headers=mh).status_code == 403
    assert client.get(f"{API}/users", headers=mh).status_code == 403
    assert client.get(f"{API}/dashboard/owner", headers=mh).status_code == 403
    assert client.post(f"{API}/sales", headers=mh, json={"branchId": b1, "item": "x", "amount": 1, "payment": "UPI"}).status_code == 403
    assert client.get(f"{API}/dashboard/manager", headers=mh).json()["branch"]["id"] == b1


def test_cross_tenant_isolation(client):
    _, ha, _ = reg(client, "Tenant A", "a@ta.com")
    _, hb, _ = reg(client, "Tenant B", "b@tb.com")
    ba = client.get(f"{API}/branches/options", headers=ha).json()[0]["id"]
    bb = client.get(f"{API}/branches/options", headers=hb).json()[0]["id"]
    ca = client.post(f"{API}/customers", headers=ha, json={"branchId": ba, "name": "A Cust", "phone": "111"}).json()
    # B cannot read, edit, delete A's records or write into A's branch
    assert client.get(f"{API}/customers", headers=hb).json() == []
    assert client.patch(f"{API}/customers/{ca['id']}", headers=hb, json={"name": "hacked"}).status_code == 404
    assert client.delete(f"{API}/customers/{ca['id']}", headers=hb).status_code == 404
    assert client.get(f"{API}/branches/{ba}", headers=hb).status_code == 404
    assert client.get(f"{API}/customers?branchId={ba}", headers=hb).status_code == 403
    assert client.post(f"{API}/customers", headers=hb, json={"branchId": ba, "name": "x", "phone": "222"}).status_code in (400, 403)
    # B cannot attach A's customer to B's sale
    r = client.post(f"{API}/sales", headers=hb, json={"branchId": bb, "customerId": ca["id"], "item": "x", "amount": 5, "payment": "UPI"})
    assert r.status_code == 400
    # same phone is allowed in a different business
    assert client.post(f"{API}/customers", headers=hb, json={"branchId": bb, "name": "B Cust", "phone": "111"}).status_code == 200


def test_db_rejects_cross_tenant_rows():
    """Even bypassing the API, the composite foreign key refuses a cross-business branch reference."""
    import pytest
    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError
    from app.db import SessionLocal
    from app.models import Branch, Business, Customer
    with SessionLocal() as db:
        a, b = db.scalars(select(Business).order_by(Business.created_at).limit(2)).all()
        branch_of_a = db.scalar(select(Branch).where(Branch.business_id == a.id))
        db.add(Customer(business_id=b.id, branch_id=branch_of_a.id, name="x", phone="999"))
        with pytest.raises(IntegrityError):
            db.commit()
