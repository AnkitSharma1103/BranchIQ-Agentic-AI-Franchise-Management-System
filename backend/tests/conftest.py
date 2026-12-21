import os
import tempfile
import secrets

import pytest

# Use a real PostgreSQL for tests: TEST_DATABASE_URL if given, else an embedded Postgres via pgserver, else SQLite.
_url = os.environ.get("TEST_DATABASE_URL")
if not _url:
    try:
        import pgserver
        _srv = pgserver.get_server(tempfile.mkdtemp(), cleanup_mode="stop")
        _url = _srv.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
    except Exception:  # noqa: BLE001
        _url = "sqlite:///" + tempfile.mktemp(suffix=".db")
os.environ["DATABASE_URL"] = _url
os.environ.setdefault("OTP_SECRET", "test-only-otp-secret-at-least-32-chars")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app import models  # noqa: E402,F401


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    print("TEST DATABASE:", engine.dialect.name)
    yield


@pytest.fixture()
def client():
    return TestClient(app)


def seed_registration_verification(email):
    from datetime import datetime, timedelta, timezone
    from app.models import EmailOTP
    from sqlalchemy import select
    from app.otp_service import hash_otp, hash_token
    token = "test-registration-" + secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        record = db.scalar(select(EmailOTP).where(
            EmailOTP.email == email.strip().lower(),
            EmailOTP.purpose == "email_verification",
            EmailOTP.account_scope == "registration",
        ))
        if record is None:
            record = EmailOTP(email=email.strip().lower(), purpose="email_verification",
                              account_scope="registration")
            db.add(record)
        record.otp_hash = hash_otp(email, "email_verification", "registration", "123456")
        record.attempts = 0
        record.expires_at = now + timedelta(minutes=5)
        record.verified_at = now
        record.token_hash = hash_token(token)
        record.token_expires_at = now + timedelta(minutes=15)
        record.consumed_at = None
        record.created_at = now
        db.commit()
    return token


def reg(client, name, email, btype="salon", city="Meerut"):
    token = seed_registration_verification(email)
    r = client.post("/api/v1/businesses/register", json={"business": {"name": name, "type": btype, "city": city}, "operations": {},
                                                          "verificationToken": token,
                                                          "owner": {"fullName": "Owner " + name, "email": email, "password": "Secret@123"}})
    assert r.status_code == 200, r.text
    code = r.json()["businessId"]
    t = client.post("/api/v1/auth/login", json={"businessId": code, "email": email, "password": "Secret@123"})
    assert t.status_code == 200, t.text
    j = t.json()
    return code, {"Authorization": "Bearer " + j["token"]}, j
