"""Demo data for FAI-DEMO01 (Royal Salon). Run: python -m app.seed   (add --reset to rebuild the demo business).
This is a seed script for demos only; the API itself never invents data."""
import random
import sys
import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import delete, select

from .db import SessionLocal
from .models import (Appointment, Attendance, Branch, Business, Customer, Employee, InventoryItem, InventoryTransaction, Sale, User, UserBranch)
from .security import hash_password

CODE, PASSWORD = "FAI-DEMO01", "Demo@123"
SERVICES = [("Haircut & Styling", 600, "Hair"), ("Hair Spa", 1800, "Hair"), ("Hair Colour", 3500, "Hair"), ("Keratin Treatment", 6500, "Hair"), ("Classic Facial", 1500, "Skin"),
            ("De-tan Cleanup", 1200, "Skin"), ("Manicure & Pedicure", 1400, "Spa"), ("Full Body Massage", 2800, "Spa"), ("Bridal Makeup", 14000, "Others"), ("Threading & Waxing", 500, "Others")]
PRODUCTS = [("Keratin Hair Mask 500ml", "Hair Care", 1450), ("Professional Shampoo 1L", "Hair Care", 820), ("Hair Colour – Natural Brown", "Colour", 560), ("Hair Serum 100ml", "Hair Care", 690),
            ("Facial Kit – Gold", "Skin Care", 1250), ("Disposable Towels (pack)", "Supplies", 320), ("Nail Polish Set", "Nail", 780), ("Wax Strips (100)", "Skin Care", 540), ("Massage Oil 500ml", "Spa", 980)]
POSITIONS = ["Senior Stylist", "Stylist", "Beautician", "Makeup Artist", "Spa Therapist", "Receptionist", "Junior Stylist"]
FIRST = ["Aarav", "Priya", "Rohan", "Sneha", "Vikram", "Anjali", "Karan", "Pooja", "Rahul", "Neha", "Amit", "Kavita", "Sanjay", "Divya", "Arjun", "Meera", "Imran", "Sana", "Deepak", "Ritu"]
LAST = ["Sharma", "Verma", "Gupta", "Singh", "Chauhan", "Kapoor", "Malhotra", "Yadav", "Mehra", "Rathi", "Tyagi", "Saini", "Qureshi", "Jain", "Tomar", "Pandey"]
BRANCHES = [("Modinagar", "usr-owner", 1.0), ("Meerut", None, 0.8), ("Hapur", None, 0.55)]
MANAGERS = [("Aman Verma", "manager@demo.com", "Modinagar"), ("Rahul Singh", "rahul@demo.com", "Meerut"), ("Priya Gupta", "priya@demo.com", "Hapur")]


def seed(db, reset=False):
    biz = db.scalar(select(Business).where(Business.business_id == CODE))
    if biz and not reset:
        if not db.scalar(select(User.id).where(User.business_id == biz.id, User.email == "franchise@demo.com")):
            franchise_owner = User(business_id=biz.id, name="Kabir Mehta", email="franchise@demo.com", phone="+91 98111 22255",
                                   password_hash=hash_password(PASSWORD), role="FRANCHISE_OWNER", monthly_salary=50000, payroll_amount=50000)
            db.add(franchise_owner)
            db.flush()
            for outlet in db.scalars(select(Branch).where(Branch.business_id == biz.id, Branch.name.in_(["Meerut", "Hapur"]))):
                db.add(UserBranch(user_id=franchise_owner.id, branch_id=outlet.id))
            db.commit()
        print("Demo business already exists (use --reset to rebuild).")
        return
    if biz:
        db.delete(biz)
        db.commit()
    r = random.Random(42)
    biz = Business(business_id=CODE, name="Royal Salon", type="salon", category="Unisex Salon", email="hello@royalsalon.in", phone="+91 98765 43210",
                   country="India", state="Uttar Pradesh", city="Modinagar", address="Main Market Road, Modinagar")
    db.add(biz)
    db.flush()
    pw = hash_password(PASSWORD)
    owner = User(business_id=biz.id, name="Riya Sharma", email="owner@demo.com", phone="+91 98765 43210", password_hash=pw, role="OWNER")
    db.add(owner)
    branches = {}
    for name, _, _ in BRANCHES:
        b = Branch(business_id=biz.id, name=name, city=name, address=f"Main Market, {name}")
        db.add(b)
        branches[name] = b
    db.flush()
    for name, email, br in MANAGERS:
        m = User(business_id=biz.id, name=name, email=email, phone="+91 98111 22233", password_hash=pw, role="MANAGER", monthly_salary=39000, payroll_amount=39000)
        db.add(m)
        db.flush()
        db.add(UserBranch(user_id=m.id, branch_id=branches[br].id))
        branches[br].manager_id = m.id
    franchise_owner = User(business_id=biz.id, name="Kabir Mehta", email="franchise@demo.com", phone="+91 98111 22255",
                           password_hash=pw, role="FRANCHISE_OWNER", monthly_salary=50000, payroll_amount=50000)
    db.add(franchise_owner)
    db.flush()
    for outlet in ("Meerut", "Hapur"):
        db.add(UserBranch(user_id=franchise_owner.id, branch_id=branches[outlet].id))
    st = User(business_id=biz.id, name="Sana Qureshi", email="staff@demo.com", phone="+91 98111 22244", password_hash=pw, role="STAFF", monthly_salary=24000, payroll_amount=24000)
    db.add(st)
    db.flush()
    db.add(UserBranch(user_id=st.id, branch_id=branches["Modinagar"].id))
    now = datetime.now(timezone.utc)
    n_sale = n_emp = 0
    for name, _, scale in BRANCHES:
        b = branches[name]
        emps = []
        for i in range(max(4, int(10 * scale))):
            n_emp += 1
            e = Employee(business_id=biz.id, branch_id=b.id, emp_code=f"EMP-{n_emp:03d}", name=f"{r.choice(FIRST)} {r.choice(LAST)}",
                         position="Branch Supervisor" if i == 0 else r.choice(POSITIONS), monthly_salary=30000 if i == 0 else 24000, payroll_amount=30000 if i == 0 else 24000, phone=f"+91 9{r.randint(10**8, 10**9 - 1)}",
                         joined_on=date.today() - timedelta(days=r.randint(60, 1000)), performance=r.randint(68, 97), status="Active" if r.random() < 0.92 else "On leave")
            db.add(e)
            emps.append(e)
        db.flush()
        for e in emps:  # ~30 days of attendance (closed on Sundays)
            rel = r.choice([0.97, 0.93, 0.9, 0.82])
            for off in range(1, 31):
                day = date.today() - timedelta(days=off)
                if day.weekday() == 6:
                    continue
                x = r.random()
                st = "On leave" if e.status == "On leave" and off <= 5 else "Present" if x < rel - 0.06 else "Late" if x < rel else "Half-day" if x < rel + 0.02 else "Absent"
                db.add(Attendance(business_id=biz.id, branch_id=b.id, employee_id=e.id, date=day, status=st,
                                  check_in=None if st in ("Absent", "On leave") else time(9, r.randint(0, 20) if st != "Late" else r.randint(31, 55)),
                                  check_out=None if st in ("Absent", "On leave") else time(18, r.randint(0, 30))))
        custs = []
        for i in range(int(24 * scale) + 6):
            c = Customer(business_id=biz.id, branch_id=b.id, name=f"{r.choice(FIRST)} {r.choice(LAST)}", phone=f"+91 9{r.randint(10**8, 10**9 - 1)}", email=f"c{n_sale}{i}@example.in",
                         joined_on=date.today() - timedelta(days=r.randint(2, 200)))
            db.add(c)
            custs.append(c)
        db.flush()
        for c in custs:  # purchase history over ~5 months, trending upward
            for _ in range(r.randint(1, 9)):
                svc = r.choice(SERVICES)
                ago = int(r.random() ** 1.9 * 150)
                n_sale += 1
                db.add(Sale(business_id=biz.id, branch_id=b.id, customer_id=c.id, txn=f"TXN-{10000 + n_sale}", item=svc[0], category=svc[2],
                            amount=round(svc[1] * (0.9 + r.random() * 0.4), -1), payment=r.choice(["UPI", "UPI", "Cash", "Card", "Wallet"]),
                            status="Completed" if r.random() < 0.96 else "Refunded", date=now - timedelta(days=ago, hours=r.randint(0, 9))))
        for i in range(int(18 * scale) + 6):  # appointments around today
            off = r.randint(-12, 10)
            svc, c, e = r.choice(SERVICES), r.choice(custs), r.choice(emps)
            db.add(Appointment(business_id=biz.id, branch_id=b.id, customer_id=c.id, employee_id=e.id, service=svc[0], date=date.today() + timedelta(days=off),
                               time=time(r.randint(10, 19), r.choice([0, 30])), price=svc[1],
                               status=("Completed" if r.random() < 0.88 else "Cancelled") if off < 0 else ("Cancelled" if r.random() < 0.1 else "Scheduled")))
        for i, (pn, cat, price) in enumerate(PRODUCTS):
            reorder = r.choice([10, 15, 20, 25])
            q = 0 if r.random() < 0.1 else r.randint(1, reorder) if r.random() < 0.3 else reorder + r.randint(8, 50)
            it = InventoryItem(business_id=biz.id, branch_id=b.id, name=pn, category=cat, sku=f"SKU-{20000 + i * 7 + len(name)}", quantity=q, reorder_level=reorder, unit_price=price)
            db.add(it)
            db.flush()
            db.add(InventoryTransaction(business_id=biz.id, item_id=it.id, change=q, quantity_after=q, reason="initial stock"))
    db.commit()
    print(f"Seeded {CODE}: log in with owner@demo.com / {PASSWORD}")


if __name__ == "__main__":
    with SessionLocal() as s:
        seed(s, reset="--reset" in sys.argv)
