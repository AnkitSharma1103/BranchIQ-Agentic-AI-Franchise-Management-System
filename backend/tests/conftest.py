import os
import tempfile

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


def reg(client, name, email, btype="salon", city="Meerut"):
    r = client.post("/api/v1/businesses/register", json={"business": {"name": name, "type": btype, "city": city}, "operations": {},
                                                          "owner": {"fullName": "Owner " + name, "email": email, "password": "Secret@123"}})
    assert r.status_code == 200, r.text
    code = r.json()["businessId"]
    t = client.post("/api/v1/auth/login", json={"businessId": code, "email": email, "password": "Secret@123"})
    assert t.status_code == 200, t.text
    j = t.json()
    return code, {"Authorization": "Bearer " + j["token"]}, j
