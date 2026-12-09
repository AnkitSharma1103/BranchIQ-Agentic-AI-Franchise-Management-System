from datetime import date, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from ..analytics import utcnow
from ..deps import Ctx, as_uuid, current
from ..models import Attendance, Branch, Employee

router = APIRouter()
STATUSES = ["Present", "Late", "Half-day", "Absent", "On leave"]


def _day(v, default=None):
    try:
        return date.fromisoformat(v) if v else default
    except ValueError:
        raise HTTPException(400, "Dates must look like 2026-01-31.")


def _t(v):
    if not v:
        return None
    try:
        return time.fromisoformat(str(v)[:5])
    except ValueError:
        raise HTTPException(400, "Times must look like 09:30.")


def _branch_filter(ctx: Ctx, branch_id):
    ids = set(ctx.branch_ids)
    if branch_id:
        b = as_uuid(branch_id, "branchId")
        if b not in ids:
            raise HTTPException(403, "You are not assigned to this branch.")
        ids = {b}
    return ids


def _employees(ctx: Ctx, ids):
    names = {b.id: b.name for b in ctx.db.scalars(select(Branch).where(Branch.business_id == ctx.business_id)) if b.id in ids}
    emps = ctx.db.scalars(select(Employee).where(Employee.business_id == ctx.business_id, Employee.branch_id.in_(ids or [None]), Employee.status != "Inactive").order_by(Employee.emp_code)).all()
    return emps, names


@router.get("/attendance")
def day_sheet(on: str | None = Query(None, alias="date"), branchId: str | None = None, ctx: Ctx = Depends(current)):
    """Everyone in scope for one day, with their mark if there is one (so a manager can fill the sheet in)."""
    ctx.need("employees.view")
    day = _day(on, utcnow().date())
    emps, names = _employees(ctx, _branch_filter(ctx, branchId))
    marks = {a.employee_id: a for a in ctx.db.scalars(select(Attendance).where(Attendance.business_id == ctx.business_id, Attendance.date == day))}
    out = []
    for e in emps:
        a = marks.get(e.id)
        out.append({"employeeId": str(e.id), "empCode": e.emp_code, "name": e.name, "position": e.position, "branchId": str(e.branch_id), "branchName": names.get(e.branch_id),
                    "status": a.status if a else None, "checkIn": a.check_in.strftime("%H:%M") if a and a.check_in else None,
                    "checkOut": a.check_out.strftime("%H:%M") if a and a.check_out else None, "note": a.note if a else None})
    return {"date": day.isoformat(), "rows": out}


class MarkIn(BaseModel):
    employeeId: str
    date: str
    status: str
    checkIn: str | None = None
    checkOut: str | None = None
    note: str | None = None


@router.post("/attendance")
def mark(body: MarkIn, ctx: Ctx = Depends(current)):
    ctx.need("employees.view")
    db = ctx.db
    if body.status not in STATUSES:
        raise HTTPException(400, "Choose a valid attendance status.")
    day = _day(body.date)
    if day > utcnow().date():
        raise HTTPException(400, "You can’t mark attendance for a future date.")
    emp = db.scalar(select(Employee).where(Employee.id == as_uuid(body.employeeId, "employeeId"), Employee.business_id == ctx.business_id))
    if not emp or emp.branch_id not in ctx.branch_ids:
        raise HTTPException(404, "Employee not found.")
    cin, cout = _t(body.checkIn), _t(body.checkOut)
    if cin and cout and cout < cin:
        raise HTTPException(400, "Check-out must be after check-in.")
    if body.status in ("Absent", "On leave"):
        cin = cout = None
    a = db.scalar(select(Attendance).where(Attendance.business_id == ctx.business_id, Attendance.employee_id == emp.id, Attendance.date == day))
    if not a:
        a = Attendance(business_id=ctx.business_id, branch_id=emp.branch_id, employee_id=emp.id, date=day, status=body.status)
        db.add(a)
    a.status, a.check_in, a.check_out, a.note, a.marked_by = body.status, cin, cout, (body.note or "").strip()[:200] or None, ctx.user.id
    db.commit()
    return {"employeeId": str(emp.id), "date": day.isoformat(), "status": a.status, "checkIn": cin.strftime("%H:%M") if cin else None, "checkOut": cout.strftime("%H:%M") if cout else None, "note": a.note}


@router.delete("/attendance/{employee_id}/{day}")
def clear(employee_id: str, day: str, ctx: Ctx = Depends(current)):
    ctx.need("employees.view")
    emp = ctx.db.scalar(select(Employee).where(Employee.id == as_uuid(employee_id), Employee.business_id == ctx.business_id))
    if not emp or emp.branch_id not in ctx.branch_ids:
        raise HTTPException(404, "Employee not found.")
    a = ctx.db.scalar(select(Attendance).where(Attendance.business_id == ctx.business_id, Attendance.employee_id == emp.id, Attendance.date == _day(day)))
    if a:
        ctx.db.delete(a)
        ctx.db.commit()
    return {"removed": True}


def summarize(db, business_id, ids, start, end):
    """Attendance rate = (present + late + half a half-day) / (present + late + half-day + absent). Leave days are excluded."""
    emps = db.scalars(select(Employee).where(Employee.business_id == business_id, Employee.branch_id.in_(ids or [None]), Employee.status != "Inactive").order_by(Employee.emp_code)).all()
    marks = db.scalars(select(Attendance).where(Attendance.business_id == business_id, Attendance.branch_id.in_(ids or [None]), Attendance.date >= start, Attendance.date <= end)).all()
    by = {}
    for a in marks:
        by.setdefault(a.employee_id, []).append(a.status)
    names = {b.id: b.name for b in db.scalars(select(Branch).where(Branch.business_id == business_id))}
    rows = []
    for e in emps:
        st = by.get(e.id, [])
        n = {k: st.count(k) for k in ("Present", "Late", "Half-day", "Absent", "On leave")}
        worked = n["Present"] + n["Late"] + n["Half-day"] + n["Absent"]
        rate = round((n["Present"] + n["Late"] + 0.5 * n["Half-day"]) / worked * 100, 1) if worked else None
        rows.append({"employeeId": str(e.id), "empCode": e.emp_code, "name": e.name, "branchName": names.get(e.branch_id), "present": n["Present"], "late": n["Late"], "halfDay": n["Half-day"],
                     "absent": n["Absent"], "onLeave": n["On leave"], "marked": len(st), "rate": rate})
    return rows


@router.get("/attendance/summary")
def summary(frm: str | None = None, to: str | None = None, branchId: str | None = None, ctx: Ctx = Depends(current)):
    ctx.need("employees.view")
    end = _day(to, utcnow().date())
    start = _day(frm, end - timedelta(days=29))
    if start > end or (end - start).days > 92:
        raise HTTPException(400, "Choose a valid period of up to 3 months.")
    rows = summarize(ctx.db, ctx.business_id, _branch_filter(ctx, branchId), start, end)
    rated = [r["rate"] for r in rows if r["rate"] is not None]
    return {"from": start.isoformat(), "to": end.isoformat(), "rows": rows, "averageRate": round(sum(rated) / len(rated), 1) if rated else None}
