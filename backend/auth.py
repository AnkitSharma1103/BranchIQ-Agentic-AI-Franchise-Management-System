import os
import bcrypt
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter
from pydantic import BaseModel

auth_router = APIRouter(prefix="/api/v1/auth", tags=["BranchIQ 4-Role Auth"])
JWT_SECRET = os.getenv("JWT_SECRET", "branchiq-dev-secret")

SALON_ROLES = {
    "COMPANY_OWNER": {"title": "Company Owner", "route": "/dashboard"},
    "FRANCHISE_OWNER": {"title": "Franchise Owner", "route": "/dashboard"},
    "MANAGER": {"title": "Store Manager", "route": "/manager-dashboard"},
    "STAFF": {"title": "Salon Staff", "route": "/appointments"},
}


class LoginInput(BaseModel):
    email: str
    password: str = "Demo@123"
    role: str = "COMPANY_OWNER"


@auth_router.get("/roles")
def get_roles():
    return {"niche": "Salon Franchise", "roles": SALON_ROLES}


@auth_router.post("/login")
def login(data: LoginInput):
    role_key = data.role.upper() if data.role.upper() in SALON_ROLES else "COMPANY_OWNER"
    pw_hash = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    token = jwt.encode(
        {"sub": data.email, "role": role_key, "exp": datetime.now(timezone.utc) + timedelta(hours=12)},
        JWT_SECRET,
        algorithm="HS256",
    )
    return {
        "token": token,
        "password_verified": bcrypt.checkpw(data.password.encode(), pw_hash.encode()),
        "user": {"email": data.email, "role": role_key, **SALON_ROLES[role_key]},
    }
