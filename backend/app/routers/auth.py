import uuid
from datetime import datetime, timezone

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..config import settings
from ..otp_manager import issue_otp, verify_otp, consume_token
from ..otp_service import normalize_email
from ..deps import STAFF_FORBIDDEN, Ctx, as_uuid, current, default_permissions
from ..models import AuditLog, Branch, Business, Invitation, User, UserBranch
from ..security import (clear_failures, hash_password, invite_token, make_token, new_business_code, record_failure,
                        throttled, verify_password)
from ..serial import branch_min, business_out, invite_row, iso, user_out

router = APIRouter()


# ---------- login ----------
class LoginIn(BaseModel):
    businessId: str
    email: str
    password: str


@router.post("/auth/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    code, email = body.businessId.strip().upper(), body.email.strip().lower()
    key = f"{request.client.host if request.client else '-'}|{code}|{email}"
    if throttled(key):
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
    biz = db.scalar(select(Business).where(Business.business_id == code))
    if not biz:
        record_failure(key)
        raise HTTPException(404, "No business found with this Business ID.")
    user = db.scalar(select(User).where(User.business_id == biz.id, func.lower(User.email) == email))
    if not user or not verify_password(body.password, user.password_hash):
        record_failure(key)
        raise HTTPException(401, "Email or password is incorrect.")
    if user.status != "Active":
        raise HTTPException(403, "This account is suspended. Contact the business owner.")
    clear_failures(key)
    user.last_login = datetime.now(timezone.utc)
    db.add(AuditLog(business_id=biz.id, user_id=user.id, action="login"))
    db.commit()
    return {"token": make_token(str(user.id), str(biz.id)), "user": user_out(db, user, biz.business_id),
            "business": business_out(biz), "branches": _my_branches(db, user)}


def _my_branches(db, user):
    q = select(Branch).where(Branch.business_id == user.business_id).order_by(Branch.created_at)
    rows = db.scalars(q).all()
    if user.role != "OWNER":
        mine = set(db.scalars(select(UserBranch.branch_id).where(UserBranch.user_id == user.id)))
        rows = [b for b in rows if b.id in mine]
    return [branch_min(b) for b in rows]



# ---------- email OTP authentication ----------

class EmailOTPIn(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def validate_email_length(cls, value):
        if len(value) > 160:
            raise ValueError("Email must be at most 160 characters")
        return value


class EmailOTPVerifyIn(EmailOTPIn):
    otp: str = Field(pattern=r"^[0-9]{6}$")


class ForgotIn(EmailOTPIn):
    businessId: str = Field(
        pattern=r"(?i)^FAI-[A-Z0-9]{6}$"
    )


class ForgotVerifyIn(ForgotIn):
    otp: str = Field(pattern=r"^[0-9]{6}$")


class ResetPasswordIn(ForgotIn):
    token: str = Field(min_length=32, max_length=128)
    newPassword: str = Field(min_length=8, max_length=128)
    confirmPassword: str = Field(min_length=8, max_length=128)


# Send registration OTP
@router.post("/auth/register/send-otp")
def send_registration_otp(
    body: EmailOTPIn,
    db: Session = Depends(get_db),
):
    return issue_otp(
        db,
        email=normalize_email(body.email),
        purpose="email_verification",
        account_scope="registration",
    )


# Verify registration OTP
@router.post("/auth/register/verify-otp")
def verify_registration_otp(
    body: EmailOTPVerifyIn,
    db: Session = Depends(get_db),
):
    return verify_otp(
        db,
        email=normalize_email(body.email),
        otp=body.otp,
        purpose="email_verification",
        account_scope="registration",
    )


# Find the account belonging to the requested business
def _find_reset_user(db, business_code, email):
    biz = db.scalar(
        select(Business).where(
            Business.business_id == business_code
        )
    )

    if not biz:
        return None, None

    user = db.scalar(
        select(User).where(
            User.business_id == biz.id,
            func.lower(User.email) == email,
            User.status == "Active",
        )
    )

    return biz, user


# Send forgot password OTP
@router.post("/auth/forgot-password")
def forgot(
    body: ForgotIn,
    db: Session = Depends(get_db),
):
    code = body.businessId.strip().upper()
    email = normalize_email(body.email)

    biz, user = _find_reset_user(db, code, email)

    if biz and user:
        try:
            issue_otp(
                db,
                email=email,
                purpose="password_reset",
                account_scope=code,
                business_id=biz.id,
                user_id=user.id,
            )
        except HTTPException as exc:
            db.rollback()

            if exc.status_code not in (429, 503):
                raise

    return {
        "sent": True,
        "message": (
            "If the account exists, an OTP will be "
            "sent to the registered email."
        ),
        "expiresIn": settings.otp_expire_minutes * 60,
        "resendAfter": settings.otp_resend_seconds,
    }


# Verify forgot password OTP
@router.post("/auth/forgot-password/verify-otp")
def verify_forgot_password(
    body: ForgotVerifyIn,
    db: Session = Depends(get_db),
):
    code = body.businessId.strip().upper()
    email = normalize_email(body.email)

    biz, user = _find_reset_user(db, code, email)

    if not biz or not user:
        raise HTTPException(
            400, "Invalid or expired OTP."
        )

    return verify_otp(
        db,
        email=email,
        otp=body.otp,
        purpose="password_reset",
        account_scope=code,
    )


# Update password after OTP verification
@router.post("/auth/reset-password")
def reset_password(
    body: ResetPasswordIn,
    db: Session = Depends(get_db),
):
    if body.newPassword != body.confirmPassword:
        raise HTTPException(
            400, "Passwords do not match."
        )

    code = body.businessId.strip().upper()
    email = normalize_email(body.email)

    record = consume_token(
        db,
        email=email,
        token=body.token,
        purpose="password_reset",
        account_scope=code,
    )

    user = db.scalar(
        select(User)
        .join(Business, Business.id == User.business_id)
        .where(
            User.id == record.user_id,
            User.business_id == record.business_id,
            Business.business_id == code,
            func.lower(User.email) == email,
            User.status == "Active",
        )
        .with_for_update(of=User)
    )

    if not user:
        db.rollback()
        raise HTTPException(
            400, "Invalid password reset request."
        )

    user.password_hash = hash_password(body.newPassword)

    db.add(
        AuditLog(
            business_id=user.business_id,
            user_id=user.id,
            action="password_reset",
        )
    )

    db.commit()

    return {
        "success": True,
        "message": "Password updated successfully.",
    }








# ---------- registration ----------
class BizIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    type: str
    category: str | None = None
    email: str | None = None
    phone: str | None = None
    website: str | None = None
    country: str | None = None
    state: str | None = None
    city: str | None = None
    address: str | None = None
    description: str | None = None


class OwnerIn(BaseModel):
    fullName: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = None
    password: str = Field(min_length=8, max_length=128)


class RegisterIn(BaseModel):
    business: BizIn
    operations: dict = Field(default_factory=dict)
    owner: OwnerIn
    verificationToken: str = Field(
        min_length=32,
        max_length=128
    )
@router.post("/businesses/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    owner_email = normalize_email(body.owner.email)
    if len(owner_email) > 160:
        raise HTTPException(422, "Email must be at most 160 characters.")
    verification = consume_token(
        db, email=owner_email, token=body.verificationToken,
        purpose="email_verification", account_scope="registration",
    )
    dup = db.scalar(select(User.id).join(Business, Business.id == User.business_id)
                    .where(func.lower(User.email) == owner_email,
                           func.lower(Business.name) == body.business.name.strip().lower()))
    if dup:
        raise HTTPException(409, "A business with this name and owner email already exists.")
    for _ in range(10):
        code = new_business_code()
        if not db.scalar(select(Business.id).where(Business.business_id == code)):
            break
    else:
        raise HTTPException(503, "Unable to generate Business ID. Please try again.")
    try:
        biz = Business(business_id=code, name=body.business.name.strip(), type=body.business.type,
                       category=body.business.category, email=body.business.email,
                       phone=body.business.phone, website=body.business.website,
                       country=body.business.country, state=body.business.state,
                       city=body.business.city, address=body.business.address,
                       operations={**body.operations, "description": body.business.description})
        db.add(biz)
        db.flush()
        owner = User(business_id=biz.id, name=body.owner.fullName.strip(), email=owner_email,
                     phone=body.owner.phone, password_hash=hash_password(body.owner.password),
                     role="OWNER", email_verified_at=verification.verified_at)
        db.add(owner)
        db.flush()
        wanted = body.operations.get("branches") or [{"name": body.business.city or "Main Branch", "city": body.business.city}]
        seen = set()
        for branch in wanted:
            name = (branch.get("name") or "").strip() or "Main Branch"
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            db.add(Branch(business_id=biz.id, name=name, city=branch.get("city") or body.business.city))
        db.add(AuditLog(business_id=biz.id, user_id=owner.id, action="register"))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Could not complete registration. Please try again.")
    return {"businessId": biz.business_id, "businessName": biz.name, "ownerName": owner.name,
            "businessType": biz.type, "status": biz.status, "registeredAt": iso(biz.created_at),
            "emailVerified": True}


# ---------- team (owner only) ----------
def _sync_managers(db, business_id, user_id, branch_ids):
    for b in db.scalars(select(Branch).where(Branch.business_id == business_id)):
        if b.manager_id == user_id and b.id not in branch_ids:
            b.manager_id = None
        if b.id in branch_ids and not b.manager_id:
            b.manager_id = user_id


def _clean_perms(role, perms):
    if role == "FRANCHISE_OWNER":
        return default_permissions(role)
    if perms is None:
        return None
    return [p for p in perms if not (role == "STAFF" and p in STAFF_FORBIDDEN)]


def _scope_user(ctx: Ctx, user: User):
    if ctx.is_owner:
        return
    if user.role in ("OWNER", "FRANCHISE_OWNER"):
        raise HTTPException(403, "Franchise owners can manage only managers and staff in their outlets.")
    assigned = set(dbid for dbid in ctx.db.scalars(select(UserBranch.branch_id).where(UserBranch.user_id == user.id)))
    if not assigned or not assigned.issubset(ctx.branch_ids):
        raise HTTPException(403, "This team member has access to outlets outside your franchise.")


def _own_branch_ids(ctx: Ctx, raw):
    try:
        ids = [uuid.UUID(str(x)) for x in raw or []]
    except ValueError:
        ids = []
    if not ids or any(i not in ctx.branch_ids for i in ids):
        raise HTTPException(400, "Select at least one of your branches.")
    return ids


@router.get("/users")
def list_users(ctx: Ctx = Depends(current)):
    ctx.need_outlet_owner()
    db = ctx.db
    code = db.scalar(select(Business.business_id).where(Business.id == ctx.business_id))
    users = db.scalars(select(User).where(User.business_id == ctx.business_id).order_by(User.created_at)).all()
    invites = db.scalars(select(Invitation).where(Invitation.business_id == ctx.business_id, Invitation.status == "Pending")).all()
    branches = db.scalars(select(Branch).where(Branch.business_id == ctx.business_id).order_by(Branch.name)).all()
    if ctx.is_franchise_owner:
        users = [u for u in users if u.role not in ("OWNER", "FRANCHISE_OWNER") and
                 (assigned := set(db.scalars(select(UserBranch.branch_id).where(UserBranch.user_id == u.id))) and assigned.issubset(ctx.branch_ids))]
        invites = [i for i in invites if i.role != "FRANCHISE_OWNER" and set(as_uuid(x) for x in i.branch_ids).issubset(ctx.branch_ids)]
        branches = [b for b in branches if b.id in ctx.branch_ids]
    return {"users": [user_out(db, u, code) for u in users] + [invite_row(i) for i in invites],
            "branches": [{"id": str(b.id), "name": b.name} for b in branches]}


class InviteIn(BaseModel):
    name: str = Field(min_length=2)
    email: EmailStr
    phone: str | None = None
    branchIds: list[str]
    permissions: list[str] | None = None
    role: Literal["FRANCHISE_OWNER", "MANAGER", "STAFF"] = "MANAGER"


@router.post("/users/invite")
def invite(body: InviteIn, ctx: Ctx = Depends(current)):
    ctx.need_outlet_owner()
    if ctx.is_franchise_owner and body.role == "FRANCHISE_OWNER":
        raise HTTPException(403, "Only the business owner can invite another franchise owner.")
    db, email = ctx.db, body.email.lower()
    ids = _own_branch_ids(ctx, body.branchIds)
    taken = db.scalar(select(User.id).where(User.business_id == ctx.business_id, func.lower(User.email) == email)) or \
        db.scalar(select(Invitation.id).where(Invitation.business_id == ctx.business_id, Invitation.status == "Pending", Invitation.email == email))
    if taken:
        raise HTTPException(409, "This email already belongs to your team or has a pending invitation.")
    inv = Invitation(business_id=ctx.business_id, token=invite_token(), name=body.name.strip(), email=email, phone=body.phone,
                     role=body.role, branch_ids=[str(i) for i in ids], invited_by=ctx.user.id,
                     permissions=_clean_perms(body.role, body.permissions) or default_permissions(body.role))
    db.add(inv)
    db.commit()
    return invite_row(inv)


class UserPatch(BaseModel):
    name: str | None = None
    phone: str | None = None
    branchIds: list[str] | None = None
    permissions: list[str] | None = None
    status: str | None = None
    monthlySalary: float | None = Field(None, ge=0)
    payrollAmount: float | None = Field(None, ge=0)


@router.patch("/users/{uid}")
def patch_user(uid: str, body: UserPatch, ctx: Ctx = Depends(current)):
    ctx.need_outlet_owner()
    db, rid = ctx.db, as_uuid(uid)
    inv = db.scalar(select(Invitation).where(Invitation.id == rid, Invitation.business_id == ctx.business_id, Invitation.status == "Pending"))
    target = inv or db.scalar(select(User).where(User.id == rid, User.business_id == ctx.business_id))
    if not target:
        raise HTTPException(404, "User not found in your business.")
    if not inv:
        _scope_user(ctx, target)
    elif ctx.is_franchise_owner and (inv.role == "FRANCHISE_OWNER" or not set(as_uuid(x) for x in inv.branch_ids).issubset(ctx.branch_ids)):
        raise HTTPException(403, "Franchise owners can manage invitations only for their outlets.")
    ids = _own_branch_ids(ctx, body.branchIds) if body.branchIds is not None else None
    if body.name:
        target.name = body.name.strip()
    if body.phone is not None:
        target.phone = body.phone
    if body.permissions is not None:
        target.permissions = _clean_perms(target.role if not inv else inv.role, body.permissions)
    if inv:
        if ids is not None:
            inv.branch_ids = [str(i) for i in ids]
        db.commit()
        return invite_row(inv)
    if body.status in ("Active", "Suspended"):
        target.status = body.status
    if body.monthlySalary is not None:
        target.monthly_salary = body.monthlySalary
    if body.payrollAmount is not None:
        target.payroll_amount = body.payrollAmount
    if ids is not None:
        for a in db.scalars(select(UserBranch).where(UserBranch.user_id == target.id)):
            db.delete(a)
        db.flush()
        for i in ids:
            db.add(UserBranch(user_id=target.id, branch_id=i))
    final = set(db.scalars(select(UserBranch.branch_id).where(UserBranch.user_id == target.id))) if ids is None else set(ids)
    if target.role == "MANAGER":
        _sync_managers(db, ctx.business_id, target.id, final if target.status == "Active" else set())
    db.commit()
    code = db.scalar(select(Business.business_id).where(Business.id == ctx.business_id))
    return user_out(db, target, code)


@router.delete("/users/{uid}")
def delete_user(uid: str, ctx: Ctx = Depends(current)):
    ctx.need_outlet_owner()
    db, rid = ctx.db, as_uuid(uid)
    inv = db.scalar(select(Invitation).where(Invitation.id == rid, Invitation.business_id == ctx.business_id))
    if inv:
        if ctx.is_franchise_owner and (inv.role == "FRANCHISE_OWNER" or not set(as_uuid(x) for x in inv.branch_ids).issubset(ctx.branch_ids)):
            raise HTTPException(403, "Franchise owners can manage invitations only for their outlets.")
        inv.status = "Revoked"
        db.commit()
        return {"removed": True}
    u = db.scalar(select(User).where(User.id == rid, User.business_id == ctx.business_id))
    if not u:
        raise HTTPException(404, "User not found in your business.")
    _scope_user(ctx, u)
    if u.role == "OWNER":
        raise HTTPException(403, "The owner cannot be removed.")
    for b in db.scalars(select(Branch).where(Branch.manager_id == u.id)):
        b.manager_id = None
    db.delete(u)
    db.commit()
    return {"removed": True}


# ---------- invitations (public, token-based) ----------
def _pending(db, token):
    inv = db.scalar(select(Invitation).where(Invitation.token == token))
    if not inv or inv.status != "Pending":
        raise HTTPException(404, "This invitation is invalid, already used, or has been revoked.")
    return inv


@router.get("/invitations/{token}")
def get_invitation(token: str, db: Session = Depends(get_db)):
    inv = _pending(db, token)
    biz = db.get(Business, inv.business_id)
    ids = [uuid.UUID(i) for i in inv.branch_ids]
    names = [b.name for b in db.scalars(select(Branch).where(Branch.id.in_(ids), Branch.business_id == inv.business_id))]
    return {"businessId": biz.business_id, "businessName": biz.name, "name": inv.name, "email": inv.email, "branchNames": names}


class AcceptIn(BaseModel):
    password: str = Field(min_length=8, max_length=128)


@router.post("/invitations/{token}/accept")
def accept(token: str, body: AcceptIn, db: Session = Depends(get_db)):
    inv = _pending(db, token)
    biz = db.get(Business, inv.business_id)
    salary = 50000 if inv.role == "FRANCHISE_OWNER" else 39000 if inv.role == "MANAGER" else 24000
    user = User(business_id=inv.business_id, name=inv.name, email=inv.email, phone=inv.phone, password_hash=hash_password(body.password),
                role=inv.role, permissions=inv.permissions, monthly_salary=salary, payroll_amount=salary)
    db.add(user)
    db.flush()
    valid = set(db.scalars(select(Branch.id).where(Branch.business_id == inv.business_id)))
    ids = {uuid.UUID(i) for i in inv.branch_ids} & valid
    for i in ids:
        db.add(UserBranch(user_id=user.id, branch_id=i))
    inv.status = "Accepted"
    db.flush()
    if inv.role == "MANAGER":
        _sync_managers(db, inv.business_id, user.id, ids)
    db.commit()
    return {"businessId": biz.business_id, "email": inv.email}
