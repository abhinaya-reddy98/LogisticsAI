"""Tests run against a SEPARATE database (logisticsai_test) on your MySQL server.
The MySQL user in backend/.env needs the CREATE privilege (root has it)."""
import os

os.environ["MYSQL_DATABASE"] = "logisticsai_test"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["GEMINI_API_KEY"] = ""
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-definitely-long-enough-123")

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app
from app import models  # noqa: F401
from app.security import login_limiter


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:          # runs lifespan -> creates DB + tables
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        yield c


@pytest.fixture()
def auth(client):
    login_limiter._fails.clear()
    import uuid
    email = f"user_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "full_name": "Test User", "password": "Passw0rdTest"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def shipment_payload(**over):
    from datetime import date, timedelta
    base = {"cargo_description": "Test cargo", "carrier": "Maersk", "origin": "Mumbai, IN",
            "destination": "Rotterdam, NL", "estimated_delivery": str(date.today() + timedelta(days=10)),
            "status": "in_transit", "weight_kg": 120.5}
    base.update(over)
    return base
