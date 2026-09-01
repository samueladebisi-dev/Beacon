import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="beacon-test-"))
os.environ.update({"BEACON_ENV": "test", "BEACON_DATA_DIR": str(_tmp), "BEACON_DATABASE_URL": f"sqlite:///{_tmp / 't.db'}",
                   "BEACON_JWT_SECRET": "test-secret-not-for-production-0123456789", "BEACON_RATE_LOGIN": "1000",
                   "BEACON_RATE_CHAT": "1000", "BEACON_ADMIN_PASSWORD": "test-password-1"})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db as dbmod  # noqa: E402
from scripts.seed import seed  # noqa: E402


@pytest.fixture(scope="session")
def client():
    seed()
    from app.main import app
    with TestClient(app) as c:
        yield c


def _login(client, email):
    r = client.post("/api/auth/login", json={"email": email, "password": "test-password-1"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return _login(client, "admin@beacon.demo")


@pytest.fixture(scope="session")
def agent(client):
    return _login(client, "agent@beacon.demo")
