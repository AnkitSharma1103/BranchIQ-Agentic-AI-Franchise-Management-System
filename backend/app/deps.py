import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import Branch, User, UserBranch
from .security import read_token

PERMISSIONS = ["branches.view", "sales.view", "appointments.manage", "customers.manage", "inventory.manage",
               "employees.view", "analytics.view", "ai.use", "reports.generate", "users.invite", "finance.confidential"]
# finance.confidential = customer lifetime-spend rankings, revenue-at-risk and churn value. Owner grants it case by case.
MANAGER_DEFAULT = [p for p in PERMISSIONS if p not in ("users.invite", "finance.confidential")]
FRANCHISE_OWNER_DEFAULT = [p for p in PERMISSIONS if p != "finance.confidential"]
STAFF_DEFAULT = ["appointments.manage", "customers.manage", "inventory.manage", "ai.use"]
# Staff can never hold these, even if one is written into their record.
STAFF_FORBIDDEN = {"sales.view", "employees.view", "analytics.view", "branches.view", "reports.generate", "users.invite", "finance.confidential"}


def default_permissions(role: str) -> list:
    if role == "STAFF":
        return list(STAFF_DEFAULT)
    if role == "FRANCHISE_OWNER":
        return list(FRANCHISE_OWNER_DEFAULT)
    return list(MANAGER_DEFAULT)


def effective_permissions(user) -> list:
    # Franchise Owners always have the full operational feature set; their scope is
    # controlled by outlet assignments, and confidential finance remains excluded.
    if user.role == "FRANCHISE_OWNER":
        return list(FRANCHISE_OWNER_DEFAULT)
    perms = user.permissions if user.permissions is not None else default_permissions(user.role)
    return [p for p in perms if not (user.role == "STAFF" and p in STAFF_FORBIDDEN)]


@dataclass
class Ctx:
    """The authenticated caller. business_id and branch scope always come from here, never from the request."""
    user: User
    db: Session
    branch_ids: set  # branches this user may touch (all of the business's branches for the owner)

    @property
    def business_id(self) -> uuid.UUID:
        return self.user.business_id

    @property
    def is_owner(self) -> bool:
        return self.user.role == "OWNER"

    @property
    def is_franchise_owner(self) -> bool:
        return self.user.role == "FRANCHISE_OWNER"

    @property
    def can_manage_outlets(self) -> bool:
        return self.is_owner or self.is_franchise_owner

    def can(self, perm: str) -> bool:
        if self.is_owner:
            return True
        return perm in effective_permissions(self.user)

    def need(self, perm: str):
        if not self.can(perm):
            raise HTTPException(403, "You don’t have permission to do this.")

    def need_owner(self, msg="Only the business owner can do this."):
        if not self.is_owner:
            raise HTTPException(403, msg)

    def need_outlet_owner(self, msg="Only an owner can do this."):
        if not self.can_manage_outlets:
            raise HTTPException(403, msg)

    def branch_ok(self, branch_id) -> bool:
        return branch_id in self.branch_ids


def as_uuid(v, what="id"):
    try:
        return v if isinstance(v, uuid.UUID) else uuid.UUID(str(v))
    except (ValueError, TypeError):
        raise HTTPException(404 if what == "id" else 400, "Record not found." if what == "id" else f"Invalid {what}.")


def current(request: Request, db: Session = Depends(get_db)) -> Ctx:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(401, "Your session has expired. Log in again.")
    try:
        claims = read_token(auth[7:])
        user = db.get(User, uuid.UUID(claims["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, "Your session has expired. Log in again.")
    if not user or str(user.business_id) != claims.get("biz"):
        raise HTTPException(401, "Your session has expired. Log in again.")
    if user.status != "Active":
        raise HTTPException(403, "This account is suspended.")
    if user.role == "OWNER":
        ids = set(db.scalars(select(Branch.id).where(Branch.business_id == user.business_id)))
    else:
        ids = set(db.scalars(select(UserBranch.branch_id).join(Branch, Branch.id == UserBranch.branch_id)
                             .where(UserBranch.user_id == user.id, Branch.business_id == user.business_id)))
    return Ctx(user=user, db=db, branch_ids=ids)
