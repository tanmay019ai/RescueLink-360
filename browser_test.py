from test_flow import *
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)

    def sign(k):
        page = browser.new_page(viewport={"width": 1240, "height": 810})
        page.on("pageerror", lambda e: print("JS:", e))
        page.goto(base)
        page.locator("[name=name]").fill(k)
        page.locator("[name=password]").fill(accounts[k])
        page.get_by_text("Sign in →").click()
        page.get_by_text("🟢 Live", exact=False).wait_for(timeout=15000)
        return page

    op = sign("operator")
    citizen = sign("citizen")
    title = "Browser drill " + secrets.token_hex(3)
    citizen.get_by_text("＋ Report incident").click()
    citizen.get_by_text("Smoke", exact=True).click()
    for k, v in [("note", title), ("lat", "28.45"), ("lon", "77.49")]:
        citizen.locator("[name=" + k + "]").fill(v)
    citizen.get_by_text("Submit report").click()
    citizen.get_by_text(title).wait_for()
    incident = (
        citizen.locator("small")
        .filter(has_text="01 / INCIDENT")
        .inner_text()
        .split("#")[1]
        .split(" ")[0]
    )
    op.locator("button.row").filter(has_text="#" + incident + " ·").click(timeout=10000)
    op.get_by_text(title).wait_for()
    op.get_by_text("Start review").click()
    citizen.locator("small").filter(has_text="01 / INCIDENT").filter(
        has_text="Under Review"
    ).wait_for(timeout=10000)
    op.get_by_text("Exceptional closure").click()
    op.get_by_placeholder("Justification", exact=False).fill("Browser drill complete")
    op.get_by_role("button", name="Closed", exact=True).click()
    citizen.locator("small").filter(has_text="01 / INCIDENT").filter(
        has_text="Closed"
    ).wait_for(timeout=10000)
    print(
        "PASS: isolated Chrome contexts, two-way notification and status delivery",
        incident,
    )
    browser.close()
