from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select

from ..analytics import (branch_metrics, completed_sales, low_stock, month_label, month_start, monthly_revenue, naive, pct_change, recent_activity, utcnow)
from ..deps import Ctx, as_uuid, current
from ..models import Appointment, Branch, Business, Customer, Employee, Sale
from ..serial import f

router = APIRouter()
UNIT = {"salon": "appointment"}


def _scope(ctx: Ctx):
    rows = ctx.db.scalars(select(Branch).where(Branch.business_id == ctx.business_id).order_by(Branch.created_at)).all()
    return [b for b in rows if b.id in ctx.branch_ids]


@router.get("/dashboard/owner")
def owner(months: int = 6, branchId: str | None = None, ctx: Ctx = Depends(current)):
    ctx.need_owner("The owner dashboard is for the business owner.")
    db, bid = ctx.db, ctx.business_id
    biz = db.get(Business, bid)
    months = months if months in (3, 6, 12) else 6
    allb = _scope(ctx)
    scope = [b for b in allb if str(b.id) == branchId] if branchId and branchId != "all" else allb
    met = branch_metrics(db, bid, scope)
    ids = [b.id for b in scope]
    offs = list(range(-(months - 1), 1))
    sales = completed_sales(db, bid, ids, month_start(-(months - 1))) if ids else []
    rev = monthly_revenue(sales, offs)
    total = sum(m["revenue"] for m in met.values())
    cust_total = sum(m["customers"] for m in met.values())
    new_this = db.scalar(select(func.count()).select_from(Customer).where(Customer.business_id == bid, Customer.branch_id.in_(ids), Customer.joined_on >= (utcnow() - timedelta(days=30)).date())) if ids else 0
    prev_appts = db.scalar(select(func.count()).select_from(Appointment).where(Appointment.business_id == bid, Appointment.branch_id.in_(ids), Appointment.status != "Cancelled",
                                                                             Appointment.date >= (utcnow() - timedelta(days=59)).date(), Appointment.date < (utcnow() - timedelta(days=29)).date())) if ids else 0
    appts = sum(m["appointments"] for m in met.values())
    mix = defaultdict(float)
    for s in sales:
        if naive(s.date) >= utcnow() - timedelta(days=30):
            mix[s.category or "Other"] += float(s.amount)
    mt = sum(mix.values()) or 1
    services = sorted(({"name": k, "pct": round(v / mt * 100)} for k, v in mix.items()), key=lambda x: -x["pct"])[:6]
    best = max(scope, key=lambda b: met[b.id]["revenue"], default=None)
    worst = min(scope, key=lambda b: met[b.id]["growth"], default=None)
    growth = pct_change(total, sum(m["lastMonth"] for m in met.values()))
    low, n_low = low_stock(db, bid, ids) if ids else ([], 0)
    names = {b.id: b.name for b in scope}
    alerts = [{"level": "danger" if i.quantity == 0 else "warning", "text": f"{i.name} is {'out of stock' if i.quantity == 0 else 'running low'} at {names[i.branch_id]} ({i.quantity} left)."} for i in low[:2]]
    if worst and met[worst.id]["growth"] < 0:
        alerts.append({"level": "danger", "text": f"{worst.name} revenue is down {abs(met[worst.id]['growth'])}% versus the previous 30 days."})
    if not alerts:
        alerts.append({"level": "info", "text": "No active alerts. Stock and revenue look healthy."})
    recs = []
    if worst and len(scope) > 1:
        recs.append(f"{worst.name} has the weakest month-on-month growth ({met[worst.id]['growth']:+.1f}%). Consider a local promotion.")
    if best and total:
        recs.append(f"{best.name} leads revenue over the last 30 days. Review what is working there and replicate it.")
    if n_low:
        recs.append(f"{n_low} product(s) are at or below their reorder level. Restock before the weekend.")
    return {
        "business": {"name": biz.name, "type": biz.type}, "branches": [{"id": str(b.id), "name": b.name} for b in allb],
        "kpis": {"revenue": total, "revenueGrowth": growth, "branches": len(scope), "branchesActive": sum(b.status == "Active" for b in scope), "customers": cust_total,
                 "customersGrowth": round(new_this / (cust_total - new_this) * 100, 1) if cust_total - new_this > 0 else 0.0,
                 "employees": sum(m["employees"] for m in met.values()), "appointments": appts, "appointmentsGrowth": pct_change(appts, prev_appts)},
        "trend": [{"month": month_label(o), "revenue": round(rev[o], 2)} for o in offs],
        "branchShare": [{"name": b.name, "revenue": met[b.id]["revenue"], "pct": round(met[b.id]["revenue"] / total * 100) if total else 0} for b in scope],
        "comparison": [{"name": b.name, "thisMonth": met[b.id]["revenue"], "lastMonth": met[b.id]["lastMonth"]} for b in scope],
        "services": services,
        "branchTable": [{"id": str(b.id), "name": b.name, "location": b.city or b.name, "revenue": met[b.id]["revenue"], "customers": met[b.id]["customers"],
                         "appointments": met[b.id]["appointments"], "growth": met[b.id]["growth"], "status": b.status} for b in scope],
        "insight": (f"Revenue {'increased' if growth >= 0 else 'decreased'} by {abs(growth):.1f}% in the last 30 days. {best.name} is currently the best-performing branch."
                    if best and total else "No completed sales in the last 30 days. Record a sale to see insights."),
        "recommendations": recs, "alerts": alerts, "activity": recent_activity(db, bid, scope, UNIT.get(biz.type, "order")) if scope else [],
    }


@router.get("/dashboard/manager")
def manager(branchId: str | None = None, ctx: Ctx = Depends(current)):
    ctx.need("sales.view")  # revenue figures: not for staff
    db, bid = ctx.db, ctx.business_id
    biz = db.get(Business, bid)
    assigned = _scope(ctx)
    if not assigned:
        return {"branches": [], "branch": None}
    branch = next((b for b in assigned if str(b.id) == branchId), assigned[0])
    m = branch_metrics(db, bid, [branch])[branch.id]
    now = utcnow()
    since = (now - timedelta(days=13)).replace(hour=0, minute=0, second=0, microsecond=0)
    daily = defaultdict(float)
    for s in completed_sales(db, bid, [branch.id], since):
        daily[naive(s.date).date()] += float(s.amount)
    days = [(since + timedelta(days=i)).date() for i in range(14)]
    ap = db.scalars(select(Appointment).where(Appointment.business_id == bid, Appointment.branch_id == branch.id,
                                              Appointment.date >= (now - timedelta(days=29)).date(), Appointment.date <= (now + timedelta(days=30)).date())).all()
    done = sum(a.status == "Completed" for a in ap)
    canc = sum(a.status == "Cancelled" for a in ap)
    low, _ = low_stock(db, bid, [branch.id])
    emps = db.scalars(select(Employee).where(Employee.business_id == bid, Employee.branch_id == branch.id, Employee.status == "Active").order_by(Employee.performance.desc()).limit(5)).all()
    cnt = dict(db.execute(select(Appointment.employee_id, func.count()).where(Appointment.business_id == bid, Appointment.branch_id == branch.id, Appointment.status == "Completed").group_by(Appointment.employee_id)).all())
    perf = [{"name": e.name, "rating": round(e.performance / 20, 1), "services": cnt.get(e.id, 0)} for e in emps]
    wk = [v for d, v in daily.items() if d.weekday() >= 5]
    wd = [v for d, v in daily.items() if d.weekday() < 5]
    insights = [f"{branch.name} revenue {'grew' if m['growth'] >= 0 else 'fell'} {abs(m['growth']):.1f}% versus the previous 30 days."]
    if wk and wd and sum(wd):
        insights.append(f"Weekend days average ₹{sum(wk) / len(wk):,.0f} versus ₹{sum(wd) / len(wd):,.0f} on weekdays.")
    if perf:
        insights.append(f"{perf[0]['name']} has the highest performance score on the team.")
    return {"business": {"name": biz.name, "type": biz.type}, "branches": [{"id": str(b.id), "name": b.name} for b in assigned], "branch": {"id": str(branch.id), "name": branch.name},
            "kpis": {"revenue": m["revenue"], "revenueGrowth": m["growth"], "customers": m["customers"], "appointments": m["appointments"], "employees": m["employees"]},
            "dailySales": [{"day": f"{d.day} {d.strftime('%b')}", "revenue": round(daily.get(d, 0.0), 2)} for d in days],
            "appointmentOverview": {"total": len(ap), "completed": done, "upcoming": len(ap) - done - canc, "cancelled": canc},
            "inventoryAlerts": [{"product": i.name, "stock": i.quantity, "reorder": i.reorder_level} for i in low[:3]], "employeePerformance": perf,
            "insights": insights, "activity": recent_activity(db, bid, [branch], UNIT.get(biz.type, "order"))}
