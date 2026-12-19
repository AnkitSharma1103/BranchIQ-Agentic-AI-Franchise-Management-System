"""Row -> JSON dicts in the exact camelCase shape the existing React pages already consume."""
from datetime import date, datetime

from sqlalchemy import select

from .deps import MANAGER_DEFAULT, default_permissions, effective_permissions
from .models import Branch, Business, Invitation, User, UserBranch


def iso(d):
    return d.isoformat() if isinstance(d, (date, datetime)) else d


def f(n):
    return float(n) if n is not None else 0.0


def business_out(b: Business) -> dict:
    return {"businessId": b.business_id, "name": b.name, "type": b.type, "category": b.category, "email": b.email,
            "phone": b.phone, "website": b.website, "country": b.country, "state": b.state, "city": b.city,
            "address": b.address, "status": b.status, "createdAt": iso(b.created_at)}


def branch_ids_for(db, u: User) -> list:
    if u.role == "OWNER":
        return ["*"]
    return [str(x) for x in db.scalars(select(UserBranch.branch_id).where(UserBranch.user_id == u.id))]


def user_out(db, u: User, code: str) -> dict:
    return {"id": str(u.id), "businessId": code, "name": u.name,
            "email": u.email, "phone": u.phone, "role": u.role, "branchIds": branch_ids_for(db, u), "status": u.status,
            "monthlySalary": f(u.monthly_salary), "payrollAmount": f(u.payroll_amount),
            "lastLogin": iso(u.last_login),
            **({"permissions": effective_permissions(u)} if u.role in ("FRANCHISE_OWNER", "MANAGER", "STAFF") else {})}


def branch_min(b: Branch) -> dict:
    return {"id": str(b.id), "name": b.name, "city": b.city, "status": b.status,
            "managerId": str(b.manager_id) if b.manager_id else None}


def invite_row(i: Invitation) -> dict:
    permissions = default_permissions(i.role) if i.role == "FRANCHISE_OWNER" else i.permissions or default_permissions(i.role)
    return {"id": str(i.id), "name": i.name, "email": i.email, "phone": i.phone, "role": i.role,
            "monthlySalary": 50000 if i.role == "FRANCHISE_OWNER" else 39000 if i.role == "MANAGER" else 24000,
            "payrollAmount": 50000 if i.role == "FRANCHISE_OWNER" else 39000 if i.role == "MANAGER" else 24000,
            "branchIds": i.branch_ids, "permissions": permissions, "status": "Invited",
            "lastLogin": None, "inviteToken": i.token}
