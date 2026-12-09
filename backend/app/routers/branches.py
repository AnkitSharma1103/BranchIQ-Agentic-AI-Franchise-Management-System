import uuid
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from ..analytics import MONTHS, branch_metrics, month_label, month_start, monthly_revenue, completed_sales, naive, utcnow
from ..deps import Ctx, as_uuid, current
from ..models import (Appointment, Branch, Customer, Employee, InventoryItem, Sale, User, UserBranch)
from ..serial import f
from . import records

router = APIRouter()


def _row(db, b: Branch, m: dict) -> dict:
    mgr = db.get(User, b.manager_id) if b.manager_id else None
    owners = db.scalars(select(User.name).join(UserBranch, UserBranch.user_id == User.id).where(
        User.business_id == b.business_id, User.role == "FRANCHISE_OWNER", UserBranch.branch_id == b.id
    )).all()
    return {"id": str(b.id), "businessId": str(b.business_id), "name": b.name, "city": b.city, "address": b.address or "", "phone": b.phone or "",
            "managerId": str(b.manager_id) if b.manager_id else None, "status": b.status, "manager": mgr.name if mgr else None,
            "franchiseOwner": ", ".join(owners) or None,
            "revenue": m["revenue"], "customers": m["customers"], "appointments": m["appointments"], "employees": m["employees"], "growth": m["growth"]}


def _mine(ctx: Ctx):
    rows = ctx.db.scalars(select(Branch).where(Branch.business_id == ctx.business_id).order_by(Branch.created_at)).all()
    return [b for b in rows if b.id in ctx.branch_ids]


@router.get("/branches/options")
def options(ctx: Ctx = Depends(current)):
    return [{"id": str(b.id), "name": b.name, "status": b.status} for b in _mine(ctx)]


@router.get("/branches")
def list_branches(ctx: Ctx = Depends(current)):
    ctx.need("branches.view")
    rows = _mine(ctx)
    m = branch_metrics(ctx.db, ctx.business_id, rows)
    return [_row(ctx.db, b, m[b.id]) for b in rows]


def _get(ctx: Ctx, bid: str) -> Branch:
    b = ctx.db.scalar(select(Branch).where(Branch.id == as_uuid(bid), Branch.business_id == ctx.business_id))
    if not b:
        raise HTTPException(404, "Branch not found.")
    if b.id not in ctx.branch_ids:
        raise HTTPException(403, "You are not assigned to this branch.")
    return b


@router.get("/branches/{bid}")
def detail(bid: str, ctx: Ctx = Depends(current)):
    ctx.need("branches.view")
    db, b = ctx.db, _get(ctx, bid)
    m = branch_metrics(db, ctx.business_id, [b])[b.id]
    offs = list(range(-5, 1))
    rev = monthly_revenue(completed_sales(db, ctx.business_id, [b.id], month_start(-5)), offs)
    done = [s for s in db.scalars(select(Sale).where(Sale.business_id == ctx.business_id, Sale.branch_id == b.id, Sale.status == "Completed"))]
    mix, tot = defaultdict(float), sum(float(s.amount) for s in done) or 1
    for s in done:
        mix[s.category or "Other"] += float(s.amount)
    q = lambda M, *o: db.scalars(select(M).where(M.business_id == ctx.business_id, M.branch_id == b.id, *o))  # noqa: E731
    sales = q(Sale).all()
    sales.sort(key=lambda s: naive(s.date), reverse=True)
    custs = records.ser_customers(db, ctx.business_id, q(Customer).all(), mask=not ctx.can("finance.confidential"))
    custs.sort(key=lambda c: c["totalSpend"], reverse=True)
    today = utcnow().date()
    appts = q(Appointment, Appointment.status == "Scheduled", Appointment.date >= today).all()
    appts.sort(key=lambda a: (a.date, a.time))
    return {"branch": _row(db, b, m), "series": [{"month": month_label(o), "revenue": round(rev[o], 2)} for o in offs],
            "serviceMix": sorted([{"name": k, "pct": round(v / tot * 100)} for k, v in mix.items()], key=lambda x: -x["pct"]),
            "sales": records.ser_sales(db, ctx.business_id, sales[:12]), "employees": records.ser(ctx, "employees", q(Employee).all()),
            "customers": custs[:12], "appointments": records.ser_appointments(db, ctx.business_id, appts[:12]),
            "inventory": records.ser_inventory(db, ctx.business_id, q(InventoryItem).all())}


class BranchIn(BaseModel):
    name: str | None = None
    city: str | None = None
    address: str | None = None
    phone: str | None = None
    status: str | None = None
    managerId: str | None = None


def _set_manager(ctx: Ctx, b: Branch, manager_id):
    db = ctx.db
    for a in db.scalars(select(UserBranch).where(UserBranch.branch_id == b.id)):
        u = db.get(User, a.user_id)
        if u and u.role == "MANAGER" and str(u.id) != str(manager_id):
            db.delete(a)
    b.manager_id = None
    if manager_id:
        m = db.scalar(select(User).where(User.id == as_uuid(manager_id, "manager"), User.business_id == ctx.business_id, User.role == "MANAGER"))
        if not m:
            raise HTTPException(400, "Choose a valid manager.")
        if not db.get(UserBranch, (m.id, b.id)):
            db.add(UserBranch(user_id=m.id, branch_id=b.id))
        b.manager_id = m.id


@router.post("/branches")
def create(body: BranchIn, ctx: Ctx = Depends(current)):
    ctx.need_owner("Only the owner can manage branches.")
    db = ctx.db
    if not (body.name or "").strip() or not (body.city or "").strip():
        raise HTTPException(400, "Branch name and city are required.")
    if db.scalar(select(Branch.id).where(Branch.business_id == ctx.business_id, Branch.name.ilike(body.name.strip()))):
        raise HTTPException(409, "A branch with this name already exists.")
    b = Branch(business_id=ctx.business_id, name=body.name.strip(), city=body.city.strip(), address=(body.address or "").strip(),
               phone=(body.phone or "").strip(), status=body.status or "Active")
    db.add(b)
    db.flush()
    if body.managerId:
        _set_manager(ctx, b, body.managerId)
    db.commit()
    return _row(db, b, {"revenue": 0, "customers": 0, "appointments": 0, "employees": 0, "growth": 0})


@router.patch("/branches/{bid}")
def update(bid: str, body: BranchIn, ctx: Ctx = Depends(current)):
    ctx.need_outlet_owner("Only an owner can manage branches.")
    db = ctx.db
    b = _get(ctx, bid)
    data = body.model_dump(exclude_unset=True)
    if data.get("name") and db.scalar(select(Branch.id).where(Branch.business_id == ctx.business_id, Branch.id != b.id, Branch.name.ilike(data["name"].strip()))):
        raise HTTPException(409, "A branch with this name already exists.")
    for k in ("name", "city", "address", "phone", "status"):
        if k in data and data[k] is not None:
            setattr(b, k, data[k].strip())
    if "managerId" in data:
        _set_manager(ctx, b, data["managerId"] or None)
    db.commit()
    return _row(db, b, branch_metrics(db, ctx.business_id, [b])[b.id])


@router.delete("/branches/{bid}")
def delete(bid: str, ctx: Ctx = Depends(current)):
    ctx.need_owner("Only the owner can manage branches.")
    db = ctx.db
    b = db.scalar(select(Branch).where(Branch.id == as_uuid(bid), Branch.business_id == ctx.business_id))
    if not b:
        raise HTTPException(404, "Branch not found.")
    if len(db.scalars(select(Branch.id).where(Branch.business_id == ctx.business_id)).all()) <= 1:
        raise HTTPException(409, "A business needs at least one branch.")
    # children (customers, employees, sales, appointments, inventory) go with the branch via composite FK cascade
    for tbl in (Appointment, Sale, InventoryItem, Employee, Customer):
        for r in db.scalars(select(tbl).where(tbl.branch_id == b.id)):
            db.delete(r)
        db.flush()
    db.delete(b)
    db.commit()
    return {"removed": True}
