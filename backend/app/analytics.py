"""KPI calculations straight from database rows. Only completed sales count as revenue.
(Payments/refunds tables are a later phase; when added, revenue becomes net collected = successful payments - refunds.)"""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

DAYS = 30  # KPI window: last 30 days vs the 30 days before

from sqlalchemy import func, select

from .models import Appointment, Customer, Employee, InventoryItem, Sale

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def naive(d):
    return d.replace(tzinfo=None) if d is not None and getattr(d, "tzinfo", None) else d


def month_start(offset=0, today=None):
    t = today or utcnow()
    m = t.year * 12 + (t.month - 1) + offset
    return datetime(m // 12, m % 12 + 1, 1)


def month_label(offset):
    return MONTHS[month_start(offset).month - 1]


def pct_change(cur, prev):
    return round((cur - prev) / prev * 100, 1) if prev else 0.0


def rel_time(dt):
    s = (utcnow() - naive(dt)).total_seconds()
    if s < 3600:
        return f"{max(1, int(s // 60))} min ago"
    if s < 86400:
        return f"{int(s // 3600)} hr ago"
    d = int(s // 86400)
    return "Yesterday" if d == 1 else f"{d} days ago"


def completed_sales(db, business_id, branch_ids, since):
    q = select(Sale).where(Sale.business_id == business_id, Sale.branch_id.in_(branch_ids), Sale.status == "Completed")
    return [s for s in db.scalars(q) if naive(s.date) >= since]


def monthly_revenue(sales, offsets):
    out = {o: 0.0 for o in offsets}
    starts = {o: (month_start(o), month_start(o + 1)) for o in offsets}
    for s in sales:
        d = naive(s.date)
        for o, (a, b) in starts.items():
            if a <= d < b:
                out[o] += float(s.amount)
    return out


def branch_metrics(db, business_id, branches):
    """Per-branch real numbers: revenue this/last month, customers, appointments, employees."""
    ids = [b.id for b in branches]
    if not ids:
        return {}
    now = utcnow()
    cur_start = now - timedelta(days=DAYS)
    sales = completed_sales(db, business_id, ids, now - timedelta(days=2 * DAYS))
    d0, d1 = (now - timedelta(days=DAYS - 1)).date(), now.date()
    rev, prev = defaultdict(float), defaultdict(float)
    for s in sales:
        (rev if naive(s.date) >= cur_start else prev)[s.branch_id] += float(s.amount)
    cust = dict(db.execute(select(Customer.branch_id, func.count()).where(Customer.business_id == business_id, Customer.branch_id.in_(ids)).group_by(Customer.branch_id)).all())
    emp = dict(db.execute(select(Employee.branch_id, func.count()).where(Employee.business_id == business_id, Employee.branch_id.in_(ids), Employee.status == "Active").group_by(Employee.branch_id)).all())
    appts = dict(db.execute(select(Appointment.branch_id, func.count()).where(Appointment.business_id == business_id, Appointment.branch_id.in_(ids), Appointment.status != "Cancelled",
                                                                             Appointment.date >= d0, Appointment.date <= d1).group_by(Appointment.branch_id)).all())
    return {b.id: {"revenue": round(rev[b.id], 2), "lastMonth": round(prev[b.id], 2), "customers": cust.get(b.id, 0), "employees": emp.get(b.id, 0),
                   "appointments": appts.get(b.id, 0), "growth": pct_change(rev[b.id], prev[b.id])} for b in branches}


def low_stock(db, business_id, branch_ids, limit=5):
    rows = db.scalars(select(InventoryItem).where(InventoryItem.business_id == business_id, InventoryItem.branch_id.in_(branch_ids),
                                                  InventoryItem.quantity <= InventoryItem.reorder_level).order_by(InventoryItem.quantity)).all()
    return rows[:limit], len(rows)


def recent_activity(db, business_id, branches, unit, limit=5):
    names = {b.id: b.name for b in branches}
    ids = list(names)
    ev = []
    for s in db.scalars(select(Sale).where(Sale.business_id == business_id, Sale.branch_id.in_(ids)).order_by(Sale.date.desc()).limit(limit)):
        ev.append((naive(s.date), f"Sale {s.txn} of ₹{float(s.amount):,.0f} at {names[s.branch_id]}"))
    for c in db.scalars(select(Customer).where(Customer.business_id == business_id, Customer.branch_id.in_(ids)).order_by(Customer.created_at.desc()).limit(limit)):
        ev.append((naive(c.created_at), f"New customer {c.name} at {names[c.branch_id]}"))
    for a in db.scalars(select(Appointment).where(Appointment.business_id == business_id, Appointment.branch_id.in_(ids)).order_by(Appointment.created_at.desc()).limit(limit)):
        ev.append((naive(a.created_at), f"{unit.capitalize()} booked at {names[a.branch_id]}"))
    ev.sort(key=lambda x: x[0], reverse=True)
    return [{"text": t, "time": rel_time(d)} for d, t in ev[:limit]]
