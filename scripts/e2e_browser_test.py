"""Optional end-to-end browser test + screenshot capture (developer tool).

Needs:  pip install playwright && python -m playwright install chromium
Run with backend (port 8000) and frontend (port 5173) already running and FRESH demo data
(run `python -m scripts.init_db --reset` in backend/ first, because this test modifies the demo data):
    python scripts/e2e_browser_test.py
It drives the REAL UI, asserts behaviour, and saves genuine screenshots to docs/screenshots/.
"""
import re
import sys
import uuid
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

APP = "http://localhost:5173"
SHOTS = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
results = []


def check(name, fn):
    try:
        fn()
        results.append((name, True, ""))
        print(f"  PASS  {name}")
    except Exception as exc:  # noqa: BLE001
        results.append((name, False, str(exc).splitlines()[0][:200]))
        print(f"  FAIL  {name}: {str(exc).splitlines()[0][:200]}")


def shot(page, name):
    """Full-page screenshot with the viewport grown to the page height (keeps the sticky sidebar full-height)."""
    try:  # wait for toast popups to disappear so they do not cover the screenshot
        page.wait_for_function("document.querySelectorAll('.toast').length === 0", timeout=7000)
    except Exception:  # noqa: BLE001
        pass
    page.set_viewport_size({"width": 1440, "height": 900})
    h = min(page.evaluate("document.documentElement.scrollHeight"), 2400)
    page.set_viewport_size({"width": 1440, "height": h})
    page.wait_for_timeout(700)
    page.screenshot(path=SHOTS / name)
    page.set_viewport_size({"width": 1440, "height": 900})


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        console_errors = []
        # 4xx lines are expected here (we deliberately test wrong password / unknown tracking ID)
        page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and console_errors.append(m.text))
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        # ---------------------------------------------------------- auth
        page.goto(f"{APP}/login")
        expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
        page.screenshot(path=SHOTS / "01-login.png")

        def bad_login():
            page.get_by_placeholder("you@company.com").fill("demo@logisticsai.com")
            page.locator("input[type=password]").fill("wrong-password1")
            page.get_by_role("button", name="Log in").click()
            expect(page.get_by_role("alert")).to_contain_text("Incorrect email or password")
        check("login: wrong password shows error", bad_login)

        def good_login():
            page.get_by_role("button", name=re.compile("Use demo account")).click()
            page.get_by_role("button", name="Log in").click()
            expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
        check("login: demo account reaches dashboard", good_login)

        # ----------------------------------------------------- dashboard
        def dashboard():
            expect(page.locator(".stat-value").first).to_have_text("14")
            vals = [t.strip() for t in page.locator(".stat-value").all_inner_texts()]
            assert vals[:4] == ["14", "3", "7", "2"], vals    # total, delivered, in transit, delayed
            assert int(vals[4]) >= 1, vals                    # at-risk
            expect(page.locator(".recharts-surface").first).to_be_visible()
            assert page.locator(".recharts-surface").count() >= 5
            page.wait_for_timeout(900)
            shot(page, "02-dashboard.png")
        check("dashboard: counts + charts render", dashboard)

        # ------------------------------------------------------ shipments
        page.get_by_role("link", name="Shipments").first.click()
        expect(page.get_by_role("heading", name="Shipments")).to_be_visible()
        expect(page.locator("tbody tr")).to_have_count(10)
        page.wait_for_timeout(500)
        shot(page, "03-shipments.png")

        def pagination():
            expect(page.get_by_text("14 shipments · page 1 of 2")).to_be_visible()
            page.get_by_role("button", name=re.compile("Next")).click()
            expect(page.locator("tbody tr")).to_have_count(4)
            page.get_by_role("button", name=re.compile("Prev")).click()
        check("shipments: pagination", pagination)

        def search_filter_sort():
            page.get_by_label("Search shipments").fill("rotterdam")
            expect(page.locator("tbody tr")).to_have_count(2)
            page.get_by_role("button", name="Clear").click()
            page.get_by_label("Filter by status").select_option("delayed")
            expect(page.locator("tbody tr")).to_have_count(2)
            page.get_by_label("Filter by risk").select_option("high")
            expect(page.locator("tbody tr")).to_have_count(2)
            page.get_by_role("button", name="Clear").click()
            expect(page.locator("tbody tr")).to_have_count(10)
            page.get_by_role("columnheader", name=re.compile("ETA")).click()
            first = page.locator("tbody tr").first.inner_text()
            page.get_by_role("columnheader", name=re.compile("ETA")).click()
            assert page.locator("tbody tr").first.inner_text() != first
        check("shipments: search, filters, sorting", search_filter_sort)

        new_tid = {}

        def create():
            page.get_by_role("button", name="New shipment").click()
            page.get_by_role("button", name="Create shipment").click()
            expect(page.locator(".field-error").first).to_be_visible()           # client validation
            m = page.get_by_role("dialog")
            m.get_by_label("Cargo description *").fill("E2E test pallets")
            m.get_by_label("Carrier *").fill("TestCarrier")
            m.get_by_label("Origin *").fill("Pune, IN")
            m.get_by_label("Destination *").fill("Colombo, LK")
            m.get_by_label("Estimated delivery *").fill("2027-01-20")
            m.get_by_label("Weight (kg)").fill("250")
            page.get_by_role("button", name="Create shipment").click()
            expect(page.get_by_text(re.compile(r"Created LAI-"))).to_be_visible()
            page.get_by_label("Search shipments").fill("E2E test pallets")
            expect(page.locator("tbody tr")).to_have_count(1)
            new_tid["id"] = page.locator("tbody tr a.link").inner_text()
        check("shipments: create (validation + success)", create)

        def edit():
            page.get_by_role("button", name=re.compile("Edit LAI-")).click()
            m = page.get_by_role("dialog")
            m.get_by_label("Carrier *").fill("EditedCarrier")
            page.get_by_role("button", name="Save changes").click()
            expect(page.get_by_text("Shipment updated")).to_be_visible()
            expect(page.locator("tbody tr").first).to_contain_text("EditedCarrier")
        check("shipments: edit", edit)

        def delete():
            page.get_by_role("button", name=re.compile("Delete LAI-")).click()
            page.get_by_role("dialog").get_by_role("button", name="Delete").click()
            expect(page.get_by_text("Shipment deleted")).to_be_visible()
            expect(page.get_by_text("No shipments found")).to_be_visible()
        check("shipments: delete with confirmation", delete)
        page.get_by_role("button", name="Clear").click()

        # ------------------------------------------------ shipment details
        page.get_by_label("Filter by status").select_option("delayed")
        expect(page.locator("tbody tr")).to_have_count(2)
        page.locator("tbody tr", has_text="Automotive").locator("a.link").click()

        def detail():
            expect(page.get_by_role("heading", name=re.compile(r"LAI-"))).to_be_visible()
            expect(page.locator(".timeline li")).to_have_count(4)
            expect(page.locator(".stepper")).to_be_visible()
            expect(page.get_by_text("Port congestion at the Suez Canal approach")).to_be_visible()
            page.wait_for_timeout(400)
            shot(page, "04-shipment-details.png")
        check("details: tracking history, stepper, facts", detail)

        def analyze():
            page.get_by_role("button", name="Analyze shipment").click()
            expect(page.locator(".source-tag")).to_contain_text("Rule-based fallback")
            expect(page.get_by_text("Gemini was not used")).to_be_visible()
            expect(page.get_by_text("Recommended corrective actions")).to_be_visible()
            expect(page.locator(".recs li").first).to_be_visible()
            page.locator(".analysis").scroll_into_view_if_needed()
            page.wait_for_timeout(400)
            shot(page, "05-ai-analysis.png")
        check("details: AI analysis (fallback, no key) + recommendations", analyze)

        def status_update():
            sel = page.get_by_label("New status")
            sel.select_option("in_transit")
            page.get_by_label("Current location").fill("Suez Canal, EG")
            page.get_by_label("Note").fill("Congestion cleared, vessel moving")
            page.get_by_role("button", name="Add update").click()
            expect(page.get_by_text("Congestion cleared, vessel moving")).to_be_visible()
            expect(page.locator(".facts").get_by_text("In transit")).to_be_visible()
            expect(page.locator(".timeline li")).to_have_count(5)
        check("details: record status update adds timeline event", status_update)

        def track_box():
            page.get_by_role("link", name="Dashboard").click()
            page.get_by_label("Tracking ID").fill("LAI-DOESNOTEXIST")
            page.get_by_label("Tracking ID").press("Enter")
            expect(page.get_by_text("No shipment found with that tracking ID.")).to_be_visible()
        check("topbar: track-by-ID shows not-found error", track_box)

        def ai_scan():
            page.get_by_role("button", name=re.compile("AI scan")).click()
            expect(page.get_by_text(re.compile(r"Analyzed 5 shipments"))).to_be_visible()
        check("dashboard: AI scan runs", ai_scan)

        # ------------------------------------------------- register / logout
        def register_flow():
            page.get_by_role("button", name="Log out").click()
            expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
            page.get_by_role("link", name="Create an account").click()
            page.screenshot(path=SHOTS / "06-register.png")
            page.get_by_label("Full name").fill("E2E Tester")
            page.get_by_label("Email").fill(f"e2e_{uuid.uuid4().hex[:6]}@example.com")
            pw = page.locator("input[type=password]")
            pw.nth(0).fill("weak")
            pw.nth(1).fill("weak")
            page.get_by_role("button", name="Create account").click()
            expect(page.get_by_role("alert")).to_contain_text("Password needs")
            pw.nth(0).fill("Strong123")
            pw.nth(1).fill("Strong123")
            page.get_by_role("button", name="Create account").click()
            expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
            expect(page.get_by_text("No shipments yet")).to_be_visible()    # new accounts are isolated/empty
        check("auth: register (validation) -> empty isolated workspace", register_flow)

        def protected():
            page.get_by_role("button", name="Log out").click()
            page.goto(f"{APP}/shipments")
            expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
        check("auth: protected route redirects to login", protected)

        # --------------------------------------------------------- mobile
        def mobile():
            m = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
            m.goto(f"{APP}/login")
            m.get_by_role("button", name=re.compile("Use demo account")).click()
            m.get_by_role("button", name="Log in").click()
            expect(m.get_by_role("heading", name="Dashboard")).to_be_visible()
            m.wait_for_timeout(800)
            assert m.evaluate("document.documentElement.scrollWidth") <= 392, "horizontal overflow on mobile"
            m.screenshot(path=SHOTS / "07-mobile-dashboard.png")
        check("responsive: 390px mobile layout has no horizontal overflow", mobile)

        check("browser console has no errors", lambda: (_ for _ in ()).throw(
            AssertionError(console_errors[:3])) if console_errors else None)
        browser.close()

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} browser checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
