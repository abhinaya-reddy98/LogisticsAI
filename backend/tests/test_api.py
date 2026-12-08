from datetime import date, timedelta

from .conftest import shipment_payload


# ------------------------------------------------------------------ auth
def test_register_login_me(client):
    body = {"email": "Alice@Example.com", "full_name": "Alice", "password": "Secret123"}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201 and r.json()["user"]["email"] == "alice@example.com"
    assert "hashed_password" not in r.text
    assert client.post("/api/auth/register", json=body).status_code == 409
    r = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Secret123"})
    assert r.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["full_name"] == "Alice"


def test_login_failures_and_lockout(client):
    client.post("/api/auth/register", json={"email": "bob@example.com", "full_name": "Bob", "password": "Secret123"})
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "bob@example.com", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "bob@example.com", "password": "Secret123"}).status_code == 429


def test_password_and_email_validation(client):
    assert client.post("/api/auth/register", json={"email": "x@example.com", "full_name": "Xx", "password": "short1"}).status_code == 422
    assert client.post("/api/auth/register", json={"email": "x@example.com", "full_name": "Xx", "password": "onlyletters"}).status_code == 422
    assert client.post("/api/auth/register", json={"email": "not-an-email", "full_name": "Xx", "password": "Secret123"}).status_code == 422


def test_protected_routes_need_token(client):
    assert client.get("/api/shipments").status_code == 401
    assert client.get("/api/shipments", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401


# ------------------------------------------------------------- shipments
def test_crud_flow(client, auth):
    r = client.post("/api/shipments", json=shipment_payload(), headers=auth)
    assert r.status_code == 201
    s = r.json()
    assert s["tracking_id"].startswith("LAI-") and s["current_location"] == "Mumbai, IN"
    assert len(s["events"]) == 1
    sid = s["id"]

    assert client.get(f"/api/shipments/{sid}", headers=auth).json()["tracking_id"] == s["tracking_id"]
    assert client.get(f"/api/shipments/by-tracking/{s['tracking_id'].lower()}", headers=auth).status_code == 200

    r = client.put(f"/api/shipments/{sid}", json={"carrier": "DHL Express", "current_location": "Dubai, AE"}, headers=auth)
    assert r.status_code == 200 and r.json()["carrier"] == "DHL Express"
    assert len(r.json()["events"]) == 2  # location change logged

    assert client.delete(f"/api/shipments/{sid}", headers=auth).status_code == 204
    assert client.get(f"/api/shipments/{sid}", headers=auth).status_code == 404


def test_validation_errors(client, auth):
    bad = [shipment_payload(origin=""), shipment_payload(weight_kg=-5), shipment_payload(status="flying"),
           shipment_payload(progress_percent=150), shipment_payload(estimated_delivery="not-a-date"),
           shipment_payload(ship_date=str(date.today() + timedelta(days=30)))]
    for p in bad:
        assert client.post("/api/shipments", json=p, headers=auth).status_code == 422, p
    sid = client.post("/api/shipments", json=shipment_payload(), headers=auth).json()["id"]
    assert client.put(f"/api/shipments/{sid}", json={"carrier": None}, headers=auth).status_code == 422
    assert client.put(f"/api/shipments/{sid}", json={"estimated_delivery": "2000-01-01"}, headers=auth).status_code == 422
    assert client.get("/api/shipments?sort_by=password", headers=auth).status_code == 422
    assert client.get("/api/shipments?status=bogus", headers=auth).status_code == 422
    assert client.get("/api/shipments/99999999", headers=auth).status_code == 404


def test_status_update_adds_event_and_delivered_sets_100(client, auth):
    sid = client.post("/api/shipments", json=shipment_payload(), headers=auth).json()["id"]
    r = client.post(f"/api/shipments/{sid}/status", headers=auth,
                    json={"status": "delayed", "location": "Port Said, EG", "description": "Port congestion"})
    d = r.json()
    assert d["status"] == "delayed" and d["current_location"] == "Port Said, EG"
    assert d["events"][0]["description"] == "Port congestion" and d["risk_level"] == "medium"
    d = client.post(f"/api/shipments/{sid}/status", json={"status": "delivered"}, headers=auth).json()
    assert d["progress_percent"] == 100 and d["current_location"] == "Rotterdam, NL"


def test_search_filter_sort_paginate(client, auth):
    for i, (carrier, st) in enumerate([("Maersk", "in_transit"), ("DHL", "delayed"), ("DHL", "pending"), ("UPS", "delivered")]):
        client.post("/api/shipments", headers=auth, json=shipment_payload(
            carrier=carrier, status=st, cargo_description=f"Cargo number {i}",
            estimated_delivery=str(date.today() + timedelta(days=-2 if st == "delayed" else 5 + i))))
    g = lambda q: client.get("/api/shipments" + q, headers=auth).json()
    assert g("")["total"] == 4
    assert g("?status=delayed")["total"] == 1
    assert g("?carrier=DHL")["total"] == 2
    assert g("?search=cargo%20number%203")["total"] == 1
    assert g("?search=%25")["total"] == 0            # wildcard characters are escaped
    page = g("?page_size=3&page=2")
    assert page["pages"] == 2 and len(page["items"]) == 1
    etas = [s["estimated_delivery"] for s in g("?sort_by=estimated_delivery&order=asc")["items"]]
    assert etas == sorted(etas)
    assert g("?risk=high")["total"] == 1             # overdue + delayed => high


def test_users_cannot_see_each_others_shipments(client, auth):
    sid = client.post("/api/shipments", json=shipment_payload(), headers=auth).json()["id"]
    other = client.post("/api/auth/register", json={"email": "eve@example.com", "full_name": "Eve", "password": "Secret123"})
    h2 = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.get(f"/api/shipments/{sid}", headers=h2).status_code == 404
    assert client.delete(f"/api/shipments/{sid}", headers=h2).status_code == 404
    assert client.post(f"/api/shipments/{sid}/analyze", headers=h2).status_code == 404
    assert client.get("/api/shipments", headers=h2).json()["total"] == 0


def test_dashboard_counts(client, auth):
    for st in ("delivered", "delivered", "in_transit", "out_for_delivery", "delayed", "pending"):
        client.post("/api/shipments", json=shipment_payload(status=st), headers=auth)
    c = client.get("/api/dashboard/summary", headers=auth).json()["counts"]
    assert (c["total"], c["delivered"], c["in_transit"], c["delayed"], c["pending"]) == (6, 2, 2, 1, 1)
