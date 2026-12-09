import secrets
import string
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

from .config import settings

_ph = PasswordHasher()  # argon2-cffi default type is Argon2id


def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, pw)
    except (VerifyMismatchError, InvalidHashError):
        return False


def make_token(user_id: str, business_uuid: str, token_version: int = 0) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode({"sub": user_id, "biz": business_uuid, "ver": token_version, "typ": "access", "exp": exp}, settings.jwt_secret, algorithm="HS256")


def read_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])


_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "0O1I")


def new_business_code() -> str:
    return "FAI-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))


def invite_token() -> str:
    return secrets.token_urlsafe(32)


# Simple in-memory login throttle: 5 failures / 15 min per (ip, business, email). Use Redis for multi-instance prod.
_fails: dict[str, list[float]] = defaultdict(list)


def throttled(key: str) -> bool:
    cutoff = time.time() - 900
    _fails[key] = [t for t in _fails[key] if t > cutoff]
    return len(_fails[key]) >= 5


def record_failure(key: str):
    _fails[key].append(time.time())


def clear_failures(key: str):
    _fails.pop(key, None)
