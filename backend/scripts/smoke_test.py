"""Live smoke test against a RUNNING backend (default http://localhost:8000).

    python -m scripts.smoke_test
    python -m scripts.smoke_test --url http://localhost:8000 --email demo@logisticsai.com --password Demo@12345

Exercises login, dashboard, CRUD, search/filter, status update and AI analysis, and prints PASS/FAIL.
It creates and then deletes one temporary shipment, so the demo data is left unchanged.
"""
import argparse
import sys
from datetime import date, timedelta

import httpx


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--email", default="demo@logisticsai.com")
    ap.add_argument("--password", default="Demo@12345")
    a = ap.parse_args()
    c = httpx.Client(base_url=a.url, timeout=60)
    failures = 0

    def check(name, cond, extra=""):
        nonlocal failures
        print(f"  {'PASS' if cond else 'FAIL'}  {name} {extra if not cond else ''}")
        failures += 0 if cond else 1

    try:
        h = c.get("/api/health")
    except httpx.HTTPError:
        print(f"Cannot reach {a.url}. Start the backend first."); return 2
    check("health endpoint", h.status_code == 200)
    check("unauthenticated request is rejected", c.get("/api/shipments").status_code == 401)

    r = c.post("/api/auth/login", json={"email": a.email, "password": a.password})
    check("login", r.status_code == 200, r.text)
    if r.status_code != 200:
        return 1
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    check("current user", c.get("/api/auth/me").json()["email"] == a.email)

    d = c.get("/api/dashboard/summary").json()
    cnt = d["counts"]
    check("dashboard counts add up", cnt["total"] == cnt["delivered"] + cnt["in_transit"] + cnt["delayed"] + cnt["pending"], str(cnt))

    page = c.get("/api/shipments", params={"page_size": 5, "sort_by": "estimated_delivery", "order": "asc"}).json()
    check("list + sort + paginate", len(page["items"]) <= 5 and page["total"] == cnt["total"])
    check("filter by status", all(s["status"] == "delayed" for s in c.get("/api/shipments", params={"status": "delayed"}).json()["items"]))

    new = c.post("/api/shipments", json={
        "cargo_description": "Smoke test cargo", "carrier": "SmokeCarrier", "origin": "Pune, IN",
        "destination": "Colombo, LK", "status": "in_transit", "progress_percent": 5,
        "ship_date": str(date.today() - timedelta(days=8)),
        "estimated_delivery": str(date.today() + timedelta(days=2))})
    check("create shipment", new.status_code == 201, new.text)
    sid = new.json()["id"]
    try:
        check("update shipment", c.put(f"/api/shipments/{sid}", json={"carrier": "SmokeCarrier2"}).json()["carrier"] == "SmokeCarrier2")
        st = c.post(f"/api/shipments/{sid}/status", json={"status": "delayed", "description": "Smoke delay"}).json()
        check("status update adds tracking event", st["status"] == "delayed" and st["events"][0]["description"] == "Smoke delay")
        an = c.post(f"/api/shipments/{sid}/analyze")
        check("AI analysis endpoint", an.status_code == 200 and an.json()["recommendations"], an.text[:200])
        if an.status_code == 200:
            j = an.json()
            print(f"        source={j['source']} risk={j['risk_level']} score={j['risk_score']}"
                  + (f" (fallback reason: {j['fallback_reason']})" if j["fallback_reason"] else ""))
            check("analysis never changes carrier status", c.get(f"/api/shipments/{sid}").json()["status"] == "delayed")
    finally:
        check("delete shipment", c.delete(f"/api/shipments/{sid}").status_code == 204)
    check("deleted shipment returns 404", c.get(f"/api/shipments/{sid}").status_code == 404)
    print("\nAll smoke checks passed." if not failures else f"\n{failures} check(s) FAILED.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
