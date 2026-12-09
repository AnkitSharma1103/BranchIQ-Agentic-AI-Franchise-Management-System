"""Business settings, notifications and period reports. All read from real records, scoped to the caller's branches."""
from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from ..analytics import low_stock, naive, rel_time, utcnow
from ..deps import Ctx, current
from ..models import Appointment, Branch, Business, Customer, Invitation, Sale
from ..serial import business_out, f
from . import records

router = APIRouter()


# ---------- settings ----------
@router.get("/business")
def get_business(ctx: Ctx = Depends(current)):
    return business_out(ctx.db.get(Business, ctx.business_id))


class BusinessPatch(BaseModel):
    name: str | None = None
    category: str | None = None
    email: str | None = None
    phone: str | None = None
    website: str | None = None
    country: str | None = None
    state: str | None = None
    city: str | None = None
    address: str | None = None


@router.patch("/business")
def update_business(body: BusinessPatch, ctx: Ctx = Depends(current)):
    ctx.need_owner("Only the business owner can change business settings.")
    biz = ctx.db.get(Business, ctx.business_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        v = (v or "").strip()
        if k == "name" and len(v) < 2:
            raise HTTPException(400, "Business name must be at least 2 characters.")
        setattr(biz, k, v or None) if k != "name" else setattr(biz, k, v)
    ctx.db.commit()
    return business_out(biz)


# ---------- notifications ----------
LEVEL = {"danger": 0, "warning": 1, "info": 2}


@router.get("/notifications")
def notifications(ctx: Ctx = Depends(current)):
    db, bid, ids = ctx.db, ctx.business_id, list(ctx.branch_ids)
    now, out = utcnow(), []
    add = lambda level, cat, title, detail, link: out.append({"id": f"{cat}-{len(out)}", "level": level, "category": cat, "title": title, "detail": detail, "link": link})  # noqa: E731
    if not ids:
        return []
    if ctx.can("inventory.manage"):
        items, n = low_stock(db, bid, ids, limit=200)
        zero = [i for i in items if i.quantity == 0]
        if zero:
            add("danger", "Inventory", f"{len(zero)} product{'s' if len(zero) != 1 else ''} out of stock", ", ".join(i.name for i in zero[:3]) + (" and more" if len(zero) > 3 else ""), "/inventory")
        if n - len(zero):
            add("warning", "Inventory", f"{n - len(zero)} product{'s' if n - len(zero) != 1 else ''} running low", "At or below the reorder level. Restock soon.", "/inventory")
    if ctx.can("appointments.manage"):
        ap = db.scalars(select(Appointment).where(Appointment.business_id == bid, Appointment.branch_id.in_(ids), Appointment.date >= now.date() - timedelta(days=7), Appointment.date <= now.date() + timedelta(days=1))).all()
        today = [a for a in ap if a.date == now.date() and a.status == "Scheduled"]
        tomorrow = [a for a in ap if a.date == now.date() + timedelta(days=1) and a.status == "Scheduled"]
        canc = [a for a in ap if a.status == "Cancelled" and a.date <= now.date()]
        add("info", "Appointments", f"{len(today)} scheduled today, {len(tomorrow)} tomorrow", "Check staff cover for busy slots.", "/appointments")
        if canc:
            add("warning", "Appointments", f"{len(canc)} cancellation{'s' if len(canc) != 1 else ''} in the last 7 days", "Consider reminder messages before each booking.", "/appointments")
    if ctx.can("customers.manage"):
        cs = records.ser_customers(db, bid, db.scalars(select(Customer).where(Customer.business_id == bid, Customer.branch_id.in_(ids))).all(), mask=True)
        risk = sum(1 for c in cs if c["segment"] == "At-risk")
        new = sum(1 for c in cs if (now.date() - date.fromisoformat(c["joinedOn"])).days <= 7)
        if risk:
            add("warning", "Customers", f"{risk} customer{'s' if risk != 1 else ''} at risk of lapsing", "No visit in over 60 days. A win-back offer may help.", "/customers")
        if new:
            add("info", "Customers", f"{new} new customer{'s' if new != 1 else ''} this week", "Follow up within a week of their first visit.", "/customers")
    if ctx.can("sales.view"):
        recent = [s for s in db.scalars(select(Sale).where(Sale.business_id == bid, Sale.branch_id.in_(ids))) if naive(s.date) >= now - timedelta(days=7)]
        today = [s for s in recent if naive(s.date).date() == now.date() and s.status == "Completed"]
        refunds = [s for s in recent if s.status == "Refunded"]
        add("info", "Sales", f"{len(today)} sale{'s' if len(today) != 1 else ''} today", f"Total ₹{sum(f(s.amount) for s in today):,.0f}", "/sales")
        if refunds:
            add("warning", "Sales", f"{len(refunds)} refund{'s' if len(refunds) != 1 else ''} in the last 7 days", f"Total ₹{sum(f(s.amount) for s in refunds):,.0f}", "/sales")
    if ctx.is_owner:
        pend = db.scalars(select(Invitation).where(Invitation.business_id == bid, Invitation.status == "Pending")).all()
        if pend:
            add("info", "Team", f"{len(pend)} invitation{'s' if len(pend) != 1 else ''} waiting to be accepted", "Share the invitation link again if needed.", "/settings/users")
    return sorted(out, key=lambda n: LEVEL[n["level"]])


# ---------- reports ----------
def _d(v, default):
    try:
        return date.fromisoformat(v) if v else default
    except ValueError:
        raise HTTPException(400, "Dates must look like 2026-01-31.")


@router.get("/reports/summary")
def report(frm: str | None = None, to: str | None = None, branchId: str | None = None, ctx: Ctx = Depends(current)):
    ctx.need("reports.generate")
    db, bid = ctx.db, ctx.business_id
    end = _d(to, utcnow().date())
    start = _d(frm, end - timedelta(days=29))
    if start > end:
        raise HTTPException(400, "The start date must be on or before the end date.")
    if (end - start).days > 366:
        raise HTTPException(400, "Choose a period of up to one year.")
    ids = set(ctx.branch_ids)
    if branchId:
        b = records.as_uuid(branchId, "branchId")
        if b not in ids:
            raise HTTPException(403, "You are not assigned to this branch.")
        ids = {b}
    names = {b.id: b.name for b in db.scalars(select(Branch).where(Branch.business_id == bid)) if b.id in ids}
    allr = [s for s in db.scalars(select(Sale).where(Sale.business_id == bid, Sale.branch_id.in_(ids or [None]))) if start <= naive(s.date).date() <= end]
    done = [s for s in allr if s.status == "Completed"]
    rev = sum(f(s.amount) for s in done)
    grp = lambda key: sorted(({"name": k, "revenue": round(v[0], 2), "count": v[1]} for k, v in _agg(done, key).items()), key=lambda x: -x["revenue"])  # noqa: E731
    daily = defaultdict(float)
    for s in done:
        daily[naive(s.date).date()] += f(s.amount)
    series = [{"date": (start + timedelta(days=i)).isoformat(), "revenue": round(daily.get(start + timedelta(days=i), 0.0), 2)} for i in range((end - start).days + 1)]
    cust = {c.id: c.name for c in db.scalars(select(Customer).where(Customer.business_id == bid))}
    ap = db.scalars(select(Appointment).where(Appointment.business_id == bid, Appointment.branch_id.in_(ids or [None]), Appointment.date >= start, Appointment.date <= end)).all()
    new_c = db.scalars(select(Customer).where(Customer.business_id == bid, Customer.branch_id.in_(ids or [None]), Customer.joined_on >= start, Customer.joined_on <= end)).all()
    rows = sorted(allr, key=lambda s: naive(s.date), reverse=True)[:5000]
    return {"from": start.isoformat(), "to": end.isoformat(), "kpis": {"revenue": round(rev, 2), "sales": len(done), "avgTicket": round(rev / len(done), 2) if done else 0,
                                                                     "refunded": len(allr) - len(done), "newCustomers": len(new_c),
                                                                     "appointments": {"completed": sum(a.status == "Completed" for a in ap), "cancelled": sum(a.status == "Cancelled" for a in ap), "scheduled": sum(a.status == "Scheduled" for a in ap)}},
            "byBranch": grp(lambda s: names.get(s.branch_id, "—")), "byCategory": grp(lambda s: s.category or "Other"), "byPayment": grp(lambda s: s.payment),
            "topItems": grp(lambda s: s.item)[:8], "daily": series,
            "rows": [{"txn": s.txn, "date": naive(s.date).isoformat(), "branch": names.get(s.branch_id, "—"), "customer": cust.get(s.customer_id, "Walk-in") if s.customer_id else "Walk-in",
                      "item": s.item, "category": s.category, "amount": f(s.amount), "payment": s.payment, "status": s.status} for s in rows]}


def _agg(sales, key):
    m = {}
    for s in sales:
        v = m.setdefault(key(s), [0.0, 0])
        v[0] += f(s.amount)
        v[1] += 1
    return m
