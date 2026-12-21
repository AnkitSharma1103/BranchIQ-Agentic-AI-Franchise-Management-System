"""Customers, employees, inventory, sales, appointments. Tenant + branch scope always comes from the session."""
import uuid
from collections import defaultdict
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..analytics import naive, utcnow
from ..deps import Ctx, as_uuid, current
from ..models import (Appointment, Branch, Customer, Employee, InventoryItem, InventoryTransaction, Sale)
from ..serial import f, iso

router = APIRouter()
D = lambda n: n  # noqa: E731


def _names(db, business_id):
    br = {b.id: b.name for b in db.scalars(select(Branch).where(Branch.business_id == business_id))}
    cu = {c.id: c.name for c in db.scalars(select(Customer).where(Customer.business_id == business_id))}
    em = {e.id: e.name for e in db.scalars(select(Employee).where(Employee.business_id == business_id))}
    return br, cu, em


def ser_sales(db, bid, rows):
    br, cu, _ = _names(db, bid)
    return [{"id": str(s.id), "businessId": str(s.business_id), "branchId": str(s.branch_id), "customerId": str(s.customer_id) if s.customer_id else None,
             "txn": s.txn, "item": s.item, "category": s.category, "details": s.details or {}, "amount": f(s.amount), "payment": s.payment, "status": s.status,
             "date": iso(naive(s.date)) + "Z", "customerName": ("Walk-in" if not s.customer_id else cu.get(s.customer_id, "Deleted customer")),
             "branchName": br.get(s.branch_id)} for s in rows]


def ser_customers(db, bid, rows, mask=False):
    br, _, _ = _names(db, bid)
    ids = [c.id for c in rows]
    agg = {}
    if ids:
        for cid, n, tot, last in db.execute(select(Sale.customer_id, func.count(), func.sum(Sale.amount), func.max(Sale.date))
                                            .where(Sale.business_id == bid, Sale.customer_id.in_(ids), Sale.status == "Completed").group_by(Sale.customer_id)):
            agg[cid] = (n, float(tot or 0), naive(last))
    now, out = utcnow(), []
    for c in rows:
        n, tot, last = agg.get(c.id, (0, 0.0, None))
        age_m = max((now.date() - c.joined_on).days / 30, 1)
        days = (now - last).days if last else None
        seg = "At-risk" if n and days is not None and days > 60 else "High-value" if tot >= 25000 else "Regular" if n >= 5 else "Occasional"
        out.append({"id": str(c.id), "businessId": str(c.business_id), "branchId": str(c.branch_id), "name": c.name, "phone": c.phone, "email": c.email or "",
                    "details": c.details or {}, "joinedOn": iso(c.joined_on), "visits": n, "totalSpend": 0.0 if mask else tot, "lastVisit": iso(last.date()) if last else None, "segment": seg,
                    "visitsPerMonth": round(n / age_m, 1), "branchName": br.get(c.branch_id)})
    return out


def ser_inventory(db, bid, rows):
    br, _, _ = _names(db, bid)
    return [{"id": str(i.id), "businessId": str(i.business_id), "branchId": str(i.branch_id), "name": i.name, "category": i.category, "sku": i.sku,
             "quantity": i.quantity, "reorderLevel": i.reorder_level, "unitPrice": f(i.unit_price),
             "status": "Out of stock" if i.quantity == 0 else "Low stock" if i.quantity <= i.reorder_level else "In stock",
             "value": round(i.quantity * f(i.unit_price), 2), "branchName": br.get(i.branch_id)} for i in rows]


def ser_employees(db, bid, rows):
    br, _, _ = _names(db, bid)
    ids = [e.id for e in rows]
    done, up = {}, {}
    if ids:
        done = dict(db.execute(select(Appointment.employee_id, func.count()).where(Appointment.business_id == bid, Appointment.employee_id.in_(ids),
                                                                                   Appointment.status == "Completed").group_by(Appointment.employee_id)).all())
        up = dict(db.execute(select(Appointment.employee_id, func.count()).where(Appointment.business_id == bid, Appointment.employee_id.in_(ids), Appointment.status == "Scheduled",
                                                                                 Appointment.date >= utcnow().date()).group_by(Appointment.employee_id)).all())
    return [{"id": str(e.id), "businessId": str(e.business_id), "branchId": str(e.branch_id), "empCode": e.emp_code, "name": e.name, "position": e.position,
             "phone": e.phone or "", "email": e.email or "", "joinedOn": iso(e.joined_on), "performance": e.performance, "status": e.status,
             "monthlySalary": f(e.monthly_salary), "payrollAmount": f(e.payroll_amount),
             "branchName": br.get(e.branch_id), "completed": done.get(e.id, 0), "upcoming": up.get(e.id, 0)} for e in rows]


def ser_appointments(db, bid, rows):
    br, cu, em = _names(db, bid)
    return [{"id": str(a.id), "businessId": str(a.business_id), "branchId": str(a.branch_id), "customerId": str(a.customer_id), "employeeId": str(a.employee_id),
             "service": a.service, "date": iso(a.date), "time": a.time.strftime("%H:%M"), "price": f(a.price), "status": a.status,
             "saleId": str(a.sale_id) if a.sale_id else None, "customerName": cu.get(a.customer_id, "Deleted customer"),
             "employeeName": em.get(a.employee_id, "Former employee"), "branchName": br.get(a.branch_id)} for a in rows]


# ---------- shared helpers ----------
SER = {"sales": ser_sales, "customers": ser_customers, "inventory": ser_inventory, "employees": ser_employees, "appointments": ser_appointments}
MODEL = {"sales": Sale, "customers": Customer, "inventory": InventoryItem, "employees": Employee, "appointments": Appointment}
READ = {"sales": "sales.view", "customers": "customers.manage", "inventory": "inventory.manage", "employees": "employees.view", "appointments": "appointments.manage"}
OWNER_WRITE = {"sales", "employees"}  # per the original spec: managers can view but not add/edit these
REQUIRED = {"sales": ["branchId", "item", "amount", "payment"], "customers": ["branchId", "name", "phone"], "inventory": ["branchId", "name", "category", "quantity", "reorderLevel", "unitPrice"],
            "employees": ["branchId", "name", "position"], "appointments": ["branchId", "customerId", "employeeId", "service", "date", "time", "price"]}
FIELDS = {"sales": ["branchId", "customerId", "item", "category", "details", "amount", "payment", "status", "date"], "customers": ["branchId", "name", "phone", "email", "details", "joinedOn"],
          "inventory": ["branchId", "name", "category", "sku", "quantity", "reorderLevel", "unitPrice"], "employees": ["branchId", "name", "position", "phone", "email", "joinedOn", "performance", "status", "monthlySalary", "payrollAmount"],
          "appointments": ["branchId", "customerId", "employeeId", "service", "date", "time", "price", "status"]}
SNAKE = {"branchId": "branch_id", "customerId": "customer_id", "employeeId": "employee_id", "joinedOn": "joined_on", "reorderLevel": "reorder_level", "unitPrice": "unit_price", "monthlySalary": "monthly_salary", "payrollAmount": "payroll_amount"}
NUM = {"amount", "quantity", "reorderLevel", "unitPrice", "price", "performance", "monthlySalary", "payrollAmount"}
VALID = {"payment": {"UPI", "Cash", "Card", "Wallet"}, "status": None}


def bad(msg, code=400):
    raise HTTPException(code, msg)


def clean(coll, body: dict) -> dict:
    out = {}
    for k in FIELDS[coll]:
        if k not in body or body[k] is None and k != "customerId":
            continue
        v = body[k]
        if k == "details" and v is not None and not isinstance(v, dict):
            bad("details must be an object.")
        if isinstance(v, str):
            v = v.strip()
        if k in NUM:
            try:
                v = Decimal(str(v))
            except InvalidOperation:
                bad(f"{k} must be a number.")
            if v < 0:
                bad(f"{k} must be a non-negative number.")
            v = int(v) if k in ("quantity", "reorderLevel", "performance") else v
        if k in ("date", "joinedOn") and v:
            try:
                if coll == "sales":
                    v = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
                    v = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
                else:
                    v = date.fromisoformat(str(v)[:10])
            except ValueError:
                bad("Enter a valid date.")
        if k == "time" and v:
            try:
                v = time.fromisoformat(str(v)[:5])
            except ValueError:
                bad("Enter a valid time.")
        if k in ("branchId", "customerId", "employeeId") and v:
            v = as_uuid(v, k)
        out[SNAKE.get(k, k)] = v if v != "" else None
    return out


def need_fields(coll, rec):
    for k in REQUIRED[coll]:
        if rec.get(SNAKE.get(k, k)) in (None, ""):
            bad(f"{k} is required.")


def check_refs(ctx: Ctx, rec: dict):
    db, bid = ctx.db, ctx.business_id
    br = rec.get("branch_id")
    if not db.scalar(select(Branch.id).where(Branch.id == br, Branch.business_id == bid)):
        bad("Choose a valid branch.")
    if not ctx.branch_ok(br):
        bad("You are not assigned to this branch.", 403)
    if rec.get("customer_id") and not db.scalar(select(Customer.id).where(Customer.id == rec["customer_id"], Customer.business_id == bid, Customer.branch_id == br)):
        bad("That customer does not belong to this branch.")
    if rec.get("employee_id") and not db.scalar(select(Employee.id).where(Employee.id == rec["employee_id"], Employee.business_id == bid, Employee.branch_id == br)):
        bad("That employee does not belong to this branch.")


def ser(ctx: Ctx, coll, rows):
    if coll == "customers":  # lifetime spend is confidential: hidden unless the user holds finance.confidential
        return ser_customers(ctx.db, ctx.business_id, rows, mask=not ctx.can("finance.confidential"))
    out = SER[coll](ctx.db, ctx.business_id, rows)
    if coll == "employees" and not (ctx.can("finance.confidential") or ctx.is_franchise_owner):
        for row in out:
            row.pop("monthlySalary", None)
            row.pop("payrollAmount", None)
    return out


def scoped(ctx: Ctx, coll):
    M = MODEL[coll]
    return select(M).where(M.business_id == ctx.business_id, M.branch_id.in_(ctx.branch_ids or [uuid.uuid4()]))


def open_(ctx: Ctx, coll, write=False):
    if write and coll in OWNER_WRITE and not ctx.can_manage_outlets:
        raise HTTPException(403, f"Only an owner can change {coll}.")
    ctx.need(READ[coll])


def next_txn(db, bid):
    n = db.scalar(select(func.count()).select_from(Sale).where(Sale.business_id == bid)) or 0
    while True:
        t = f"TXN-{10001 + n}"
        if not db.scalar(select(Sale.id).where(Sale.business_id == bid, Sale.txn == t)):
            return t
        n += 1


def next_emp_code(db, bid):
    n = db.scalar(select(func.count()).select_from(Employee).where(Employee.business_id == bid)) or 0
    while True:
        c = f"EMP-{n + 1:03d}"
        if not db.scalar(select(Employee.id).where(Employee.business_id == bid, Employee.emp_code == c)):
            return c
        n += 1


def log_stock(db, ctx, item, change, reason):
    db.add(InventoryTransaction(business_id=ctx.business_id, item_id=item.id, change=change, quantity_after=item.quantity, reason=reason, created_by=ctx.user.id))


def make_sale(db, ctx, **kw):
    s = Sale(business_id=ctx.business_id, txn=next_txn(db, ctx.business_id), created_by=ctx.user.id, **kw)
    db.add(s)
    db.flush()
    return s


SORT = {"sales": lambda r: r["date"], "appointments": lambda r: r["date"] + r["time"], "customers": lambda r: r["name"], "inventory": lambda r: r["name"], "employees": lambda r: r["empCode"]}


def build(coll):
    def lst(branchId: str | None = None, ctx: Ctx = Depends(current)):
        open_(ctx, coll)
        q = scoped(ctx, coll)
        if branchId:
            b = as_uuid(branchId, "branchId")
            if not ctx.branch_ok(b):
                bad("You are not assigned to this branch.", 403)
            q = q.where(MODEL[coll].branch_id == b)
        out = ser(ctx, coll, ctx.db.scalars(q).all())
        return sorted(out, key=SORT[coll], reverse=coll in ("sales", "appointments"))

    def create(body: dict, ctx: Ctx = Depends(current)):
        open_(ctx, coll, True)
        db = ctx.db
        rec = clean(coll, body or {})
        need_fields(coll, rec)
        check_refs(ctx, rec)
        M = MODEL[coll]
        if coll == "sales":
            rec.setdefault("status", "Completed")
            if rec["payment"] not in VALID["payment"]:
                bad("Choose a valid payment method.")
            obj = make_sale(db, ctx, **{"date": rec.pop("date", None) or datetime.now(timezone.utc), **rec})
        else:
            if coll == "customers":
                rec["phone"] = " ".join(rec["phone"].split())
                if db.scalar(select(Customer.id).where(Customer.business_id == ctx.business_id, Customer.phone == rec["phone"])):
                    bad("A customer with this phone number already exists.", 409)
            if coll == "employees":
                rec["emp_code"] = next_emp_code(db, ctx.business_id)
            if coll == "inventory":
                rec["sku"] = rec.get("sku") or f"SKU-{uuid.uuid4().int % 90000 + 10000}"
            obj = M(business_id=ctx.business_id, **rec)
            db.add(obj)
            db.flush()
            if coll == "inventory":
                log_stock(db, ctx, obj, obj.quantity, "initial stock")
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            bad("That record conflicts with an existing one (duplicate SKU, phone or code).", 409)
        return ser(ctx, coll, [obj])[0]

    def patch(rid: str, body: dict, ctx: Ctx = Depends(current)):
        open_(ctx, coll, True)
        db, M = ctx.db, MODEL[coll]
        obj = db.scalar(scoped(ctx, coll).where(M.id == as_uuid(rid)))
        if not obj:
            bad("Record not found.", 404)
        reason = (body or {}).get("reason") or "manual adjustment"
        patch_ = clean(coll, body or {})
        merged = {c: getattr(obj, c) for c in ("branch_id", "customer_id", "employee_id") if hasattr(obj, c)}
        merged.update({k: v for k, v in patch_.items() if k in merged})
        check_refs(ctx, merged)
        was_done, old_qty = getattr(obj, "status", None) == "Completed", getattr(obj, "quantity", None)
        if coll == "customers" and "phone" in patch_:
            patch_["phone"] = " ".join(patch_["phone"].split())
            if db.scalar(select(Customer.id).where(Customer.business_id == ctx.business_id, Customer.phone == patch_["phone"], Customer.id != obj.id)):
                bad("A customer with this phone number already exists.", 409)
        if coll == "sales":
            patch_.pop("date", None)
        for k, v in patch_.items():
            setattr(obj, k, v)
        sale_created = False
        if coll == "inventory" and obj.quantity != old_qty:
            log_stock(db, ctx, obj, obj.quantity - old_qty, reason)
        if coll == "appointments" and obj.status == "Completed" and not was_done and not obj.sale_id:
            s = make_sale(db, ctx, branch_id=obj.branch_id, customer_id=obj.customer_id, item=obj.service, category="Service", amount=obj.price,
                          payment="UPI", status="Completed", date=datetime.now(timezone.utc))
            obj.sale_id, sale_created = s.id, True
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            bad("That change conflicts with an existing record.", 409)
        out = ser(ctx, coll, [obj])[0]
        return {**out, "saleCreated": sale_created} if coll == "appointments" else out

    def delete(rid: str, ctx: Ctx = Depends(current)):
        open_(ctx, coll, True)
        db, M = ctx.db, MODEL[coll]
        obj = db.scalar(scoped(ctx, coll).where(M.id == as_uuid(rid)))
        if not obj:
            bad("Record not found.", 404)
        if coll in ("customers", "employees"):
            col = Appointment.customer_id if coll == "customers" else Appointment.employee_id
            if db.scalar(select(Appointment.id).where(Appointment.business_id == ctx.business_id, col == obj.id, Appointment.status == "Scheduled")):
                bad("Cancel or reassign their scheduled appointments first.", 409)
            if db.scalar(select(Appointment.id).where(Appointment.business_id == ctx.business_id, col == obj.id)):
                bad("This record has appointment history and cannot be deleted. " + ("Set the employee to Inactive instead." if coll == "employees" else ""), 409)
            if coll == "customers":
                for s in db.scalars(select(Sale).where(Sale.business_id == ctx.business_id, Sale.customer_id == obj.id)):
                    s.customer_id = None
        db.delete(obj)
        db.commit()
        return {"removed": True}

    router.add_api_route(f"/{coll}", lst, methods=["GET"])
    router.add_api_route(f"/{coll}", create, methods=["POST"])
    router.add_api_route(f"/{coll}/{{rid}}", patch, methods=["PATCH"])
    router.add_api_route(f"/{coll}/{{rid}}", delete, methods=["DELETE"])


for _c in MODEL:
    build(_c)


@router.get("/customers/{cid}/history")
def history(cid: str, ctx: Ctx = Depends(current)):
    open_(ctx, "customers")
    db = ctx.db
    c = db.scalar(scoped(ctx, "customers").where(Customer.id == as_uuid(cid)))
    if not c:
        bad("Customer not found.", 404)
    sales = sorted(db.scalars(select(Sale).where(Sale.business_id == ctx.business_id, Sale.customer_id == c.id)).all(), key=lambda s: naive(s.date), reverse=True)
    appts = sorted(db.scalars(select(Appointment).where(Appointment.business_id == ctx.business_id, Appointment.customer_id == c.id)).all(), key=lambda a: (a.date, a.time), reverse=True)
    return {"sales": ser_sales(db, ctx.business_id, sales) if ctx.can("finance.confidential") else [], "appointments": ser_appointments(db, ctx.business_id, appts)}
