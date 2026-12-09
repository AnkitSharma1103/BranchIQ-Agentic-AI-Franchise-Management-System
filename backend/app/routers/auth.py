import hashlib
import hmac
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..config import settings
from ..deps import MANAGER_DEFAULT, STAFF_FORBIDDEN, Ctx, as_uuid, current, default_permissions
from ..models import AuditLog, Branch, Business, EmailVerification, Invitation, User, UserBranch
from ..security import (clear_failures, hash_password, invite_token, make_token, new_business_code, record_failure,
                        throttled, verify_password)
from ..serial import branch_min, business_out, invite_row, iso, user_out

router = APIRouter()
log = logging.getLogger("branch_iq.auth")

ALLOWED_EMAIL_DOMAINS = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com",
                         "yahoo.com", "yahoo.co.in", "icloud.com", "me.com", "mac.com", "proton.me", "protonmail.com", "aol.com"}
CODE_LIFETIME = timedelta(minutes=10)
CODE_SEND_WINDOW = timedelta(minutes=15)


def _email_allowed(email: str) -> bool:
    return email.rsplit("@", 1)[-1].lower() in ALLOWED_EMAIL_DOMAINS


def _hash_verification(value: str, purpose: str, email: str) -> str:
    payload = f"{purpose}:{email.lower()}:{value}".encode()
    return hmac.new(settings.jwt_secret.encode(), payload, hashlib.sha256).hexdigest()


def _unexpired(row: EmailVerification, now: datetime) -> bool:
    expiry = row.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    return expiry > now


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
    return {"token": make_token(str(user.id), str(biz.id), user.token_version), "user": user_out(db, user, biz.business_id),
            "business": business_out(biz), "branches": _my_branches(db, user)}


def _my_branches(db, user):
    q = select(Branch).where(Branch.business_id == user.business_id).order_by(Branch.created_at)
    rows = db.scalars(q).all()
    if user.role != "OWNER":
        mine = set(db.scalars(select(UserBranch.branch_id).where(UserBranch.user_id == user.id)))
        rows = [b for b in rows if b.id in mine]
    return [branch_min(b) for b in rows]


class SendCodeIn(BaseModel):
    email: EmailStr
    purpose: Literal["registration", "password_reset"]
    businessId: str | None = None


@router.post("/auth/email-codes/send")
def send_email_code(body: SendCodeIn, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    now = datetime.now(timezone.utc)
    bid = None
    # Password reset always returns the same success response, including for unknown accounts.
    if body.purpose == "password_reset":
        biz = db.scalar(select(Business).where(Business.business_id == (body.businessId or "").strip().upper()))
        bid = biz.id if biz else None
        user = db.scalar(select(User.id).where(User.business_id == bid, func.lower(User.email) == email)) if bid else None
        if not user:
            return {"sent": True, "message": "If the account details match, a verification code will be sent."}
    elif not _email_allowed(email):
        raise HTTPException(400, "Use an email address from Gmail, Outlook/Hotmail, Yahoo, iCloud, Proton, or AOL.")

    db.execute(delete(EmailVerification).where(EmailVerification.created_at < now - timedelta(days=1)))
    match_bid = EmailVerification.business_id.is_(None) if bid is None else EmailVerification.business_id == bid
    recent = db.scalar(select(func.count()).select_from(EmailVerification).where(
        EmailVerification.email == email, EmailVerification.purpose == body.purpose, match_bid,
        EmailVerification.created_at >= now - CODE_SEND_WINDOW)) or 0
    if recent >= 3:
        if body.purpose == "password_reset":
            return {"sent": True, "message": "If the account details match, a verification code will be sent."}
        raise HTTPException(429, "Too many codes requested. Wait 15 minutes and try again.")
    for old in db.scalars(select(EmailVerification).where(EmailVerification.email == email, EmailVerification.purpose == body.purpose, match_bid)):
        old.expires_at = now
    code = f"{secrets.randbelow(1_000_000):06d}"
    row = EmailVerification(email=email, purpose=body.purpose, business_id=bid, code_hash=_hash_verification(code, body.purpose, email),
                            expires_at=now + CODE_LIFETIME, attempts=0)
    db.add(row)
    db.commit()
    try:
        from ..mailer import send_code
        send_code(email, code, body.purpose)
    except Exception as e:  # noqa: BLE001: don't expose SMTP credentials or provider details
        log.warning("Verification email delivery failed: %s", type(e).__name__)
        db.delete(row)
        db.commit()
        if body.purpose == "password_reset":
            return {"sent": True, "message": "If the account details match, a verification code will be sent."}
        raise HTTPException(503, "Email delivery is unavailable. Please try again later.")
    return {"sent": True, "message": "If the account details match, a verification code will be sent."}


class VerifyCodeIn(BaseModel):
    email: EmailStr
    purpose: Literal["registration", "password_reset"]
    code: str = Field(pattern=r"^\d{6}$")
    businessId: str | None = None


@router.post("/auth/email-codes/verify")
def verify_email_code(body: VerifyCodeIn, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    bid = None
    if body.purpose == "registration":
        if not _email_allowed(email):
            raise HTTPException(400, "Use an email address from Gmail, Outlook/Hotmail, Yahoo, iCloud, Proton, or AOL.")
    else:
        biz = db.scalar(select(Business).where(Business.business_id == (body.businessId or "").strip().upper()))
        bid = biz.id if biz else None
    match_bid = EmailVerification.business_id.is_(None) if bid is None else EmailVerification.business_id == bid
    row = db.scalar(select(EmailVerification).where(EmailVerification.email == email, EmailVerification.purpose == body.purpose,
                                                   match_bid).order_by(EmailVerification.created_at.desc()))
    now = datetime.now(timezone.utc)
    if not row or not _unexpired(row, now) or row.attempts >= 5 or not hmac.compare_digest(row.code_hash, _hash_verification(body.code, body.purpose, email)):
        if row and _unexpired(row, now) and row.attempts < 5:
            row.attempts += 1
            db.commit()
        raise HTTPException(400, "That code is invalid or expired. Request a new code and try again.")
    if body.purpose == "password_reset":
        if not bid or not db.scalar(select(User.id).where(User.business_id == bid, func.lower(User.email) == email)):
            raise HTTPException(400, "That code is invalid or expired. Request a new code and try again.")
    ticket = secrets.token_urlsafe(32)
    row.ticket_hash = _hash_verification(ticket, f"{body.purpose}_ticket", email)
    row.verified_at = now
    db.commit()
    return {"verified": True, "verificationToken": ticket}


class PasswordResetIn(BaseModel):
    businessId: str
    email: EmailStr
    verificationToken: str = Field(min_length=32, max_length=100)
    newPassword: str = Field(min_length=8, max_length=128)


@router.post("/auth/password-reset/complete")
def complete_password_reset(body: PasswordResetIn, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    pw = body.newPassword
    if not (any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw) and any(not c.isalnum() for c in pw)):
        raise HTTPException(400, "Use upper and lower case letters, a number, and a symbol in the new password.")
    email = body.email.lower().strip()
    biz = db.scalar(select(Business).where(Business.business_id == body.businessId.strip().upper()))
    row = db.scalar(select(EmailVerification).where(EmailVerification.business_id == (biz.id if biz else None),
                                                   EmailVerification.email == email, EmailVerification.purpose == "password_reset",
                                                   EmailVerification.verified_at.is_not(None))) if biz else None
    ticket_hash = _hash_verification(body.verificationToken, "password_reset_ticket", email)
    if not row or not row.ticket_hash or not hmac.compare_digest(row.ticket_hash, ticket_hash) or not _unexpired(row, now) or not row.business_id:
        raise HTTPException(400, "Your password reset session expired. Request a new code.")
    user = db.scalar(select(User).where(User.business_id == row.business_id, func.lower(User.email) == email))
    if not user:
        raise HTTPException(400, "Your password reset session expired. Request a new code.")
    user.password_hash = hash_password(body.newPassword)
    user.token_version += 1
    db.add(AuditLog(business_id=user.business_id, user_id=user.id, action="password_reset"))
    db.delete(row)
    db.commit()
    return {"reset": True}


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
    operations: dict = {}
    owner: OwnerIn
    verificationToken: str = Field(min_length=32, max_length=100)


@router.post("/businesses/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    owner_email = body.owner.email.lower()
    if not _email_allowed(owner_email):
        raise HTTPException(400, "Use an email address from Gmail, Outlook/Hotmail, Yahoo, iCloud, Proton, or AOL.")
    ticket_hash = _hash_verification(body.verificationToken, "registration_ticket", owner_email)
    verification = db.scalar(select(EmailVerification).where(EmailVerification.email == owner_email, EmailVerification.purpose == "registration",
                                                      EmailVerification.ticket_hash == ticket_hash, EmailVerification.verified_at.is_not(None)))
    if not verification or not _unexpired(verification, datetime.now(timezone.utc)):
        raise HTTPException(400, "Verify the owner email with a current code before registering.")
    dup = db.scalar(select(User.id).join(Business, Business.id == User.business_id)
                    .where(func.lower(User.email) == owner_email, func.lower(Business.name) == body.business.name.strip().lower()))
    if dup:
        raise HTTPException(409, "A business with this name and owner email already exists.")
    # One transaction: business + owner + primary branch(es) are created together or not at all.
    for _ in range(10):
        code = new_business_code()
        if not db.scalar(select(Business.id).where(Business.business_id == code)):
            break
    biz = Business(business_id=code, name=body.business.name.strip(), type=body.business.type, category=body.business.category,
                   email=body.business.email, phone=body.business.phone, website=body.business.website, country=body.business.country,
                   state=body.business.state, city=body.business.city, address=body.business.address,
                   operations={**body.operations, "description": body.business.description})
    db.add(biz)
    db.flush()
    owner = User(business_id=biz.id, name=body.owner.fullName.strip(), email=owner_email, phone=body.owner.phone,
                 password_hash=hash_password(body.owner.password), role="OWNER")
    db.add(owner)
    wanted = body.operations.get("branches") or [{"name": body.business.city or "Main Branch", "city": body.business.city}]
    seen = set()
    for b in wanted:
        name = (b.get("name") or "").strip() or "Main Branch"
        if name.lower() in seen:
            continue
        seen.add(name.lower())
        db.add(Branch(business_id=biz.id, name=name, city=(b.get("city") or body.business.city)))
    db.add(AuditLog(business_id=biz.id, user_id=owner.id, action="register"))
    db.delete(verification)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Could not complete registration. Please try again.")
    return {"businessId": biz.business_id, "businessName": biz.name, "ownerName": owner.name, "businessType": biz.type,
            "status": biz.status, "registeredAt": iso(biz.created_at)}


# ---------- team (owner only) ----------
def _sync_managers(db, business_id, user_id, branch_ids):
    for b in db.scalars(select(Branch).where(Branch.business_id == business_id)):
        if b.manager_id == user_id and b.id not in branch_ids:
            b.manager_id = None
        if b.id in branch_ids and not b.manager_id:
            b.manager_id = user_id


def _clean_perms(role, perms):
    if perms is None:
        return None
    return [p for p in perms if not (role == "STAFF" and p in STAFF_FORBIDDEN)]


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
    ctx.need_owner()
    db = ctx.db
    code = db.scalar(select(Business.business_id).where(Business.id == ctx.business_id))
    users = db.scalars(select(User).where(User.business_id == ctx.business_id).order_by(User.created_at)).all()
    invites = db.scalars(select(Invitation).where(Invitation.business_id == ctx.business_id, Invitation.status == "Pending")).all()
    branches = db.scalars(select(Branch).where(Branch.business_id == ctx.business_id).order_by(Branch.name)).all()
    return {"users": [user_out(db, u, code) for u in users] + [invite_row(i) for i in invites],
            "branches": [{"id": str(b.id), "name": b.name} for b in branches]}


class InviteIn(BaseModel):
    name: str = Field(min_length=2)
    email: EmailStr
    phone: str | None = None
    branchIds: list[str]
    permissions: list[str] | None = None
    role: Literal["MANAGER", "STAFF"] = "MANAGER"


@router.post("/users/invite")
def invite(body: InviteIn, ctx: Ctx = Depends(current)):
    ctx.need_owner()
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


@router.patch("/users/{uid}")
def patch_user(uid: str, body: UserPatch, ctx: Ctx = Depends(current)):
    ctx.need_owner()
    db, rid = ctx.db, as_uuid(uid)
    inv = db.scalar(select(Invitation).where(Invitation.id == rid, Invitation.business_id == ctx.business_id, Invitation.status == "Pending"))
    target = inv or db.scalar(select(User).where(User.id == rid, User.business_id == ctx.business_id))
    if not target:
        raise HTTPException(404, "User not found in your business.")
    if not inv and target.role == "OWNER":
        raise HTTPException(403, "The owner account cannot be changed here.")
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
    ctx.need_owner()
    db, rid = ctx.db, as_uuid(uid)
    inv = db.scalar(select(Invitation).where(Invitation.id == rid, Invitation.business_id == ctx.business_id))
    if inv:
        inv.status = "Revoked"
        db.commit()
        return {"removed": True}
    u = db.scalar(select(User).where(User.id == rid, User.business_id == ctx.business_id))
    if not u:
        raise HTTPException(404, "User not found in your business.")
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
    user = User(business_id=inv.business_id, name=inv.name, email=inv.email, phone=inv.phone, password_hash=hash_password(body.password),
                role=inv.role, permissions=inv.permissions)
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
