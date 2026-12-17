"""Private-data-free WebKit/Chromium exercise. No real network or app database."""

from pathlib import Path
import json
import sys
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
static = root / "app/static"
stamp = 1797530400


def check(engine, mobile):
    browser = engine.launch()
    page = browser.new_page(
        viewport={"width": 390 if mobile else 1440, "height": 844 if mobile else 950},
        timezone_id="Europe/Copenhagen",
        locale="en-US",
        reduced_motion="reduce",
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    room = dict(
        paused=False,
        quiet=False,
        note_id=None,
        diary=[
            dict(
                created_at=stamp,
                text="I keep coming back to what you said about the sea, how it sounds different in the dark.",
            )
        ],
        memory=[
            dict(
                id=4,
                fact="Train to the coast",
                affect="Excited",
                layer="core",
                category="Travel",
            )
        ],
        notes=[
            dict(
                id="note",
                summary="A late train",
                created=stamp,
                source="rail",
                seconds=13,
                text="The train is late.",
            )
        ],
        week=[dict(date="2026-12-17", observed=True, notes=0)],
        cards=[],
        archive=[dict(id="abc", title="Coast", updated_at=stamp)],
    )
    calls = []

    def intercept(route):
        req = route.request
        path = req.url.split("?")[0].removeprefix("https://room.test/")
        if path.startswith("api/"):
            calls.append((path, req.method))
            if path == "api/room":
                data = room
            elif path == "api/autonomy":
                room.update(req.post_data_json)
                data = room
            elif path == "api/memories/4":
                if req.method == "PUT":
                    room["memory"][0].update(req.post_data_json)
                if req.method == "DELETE":
                    room["memory"] = []
                data = {}
            elif path == "api/conversations/abc":
                data = dict(messages=[dict(role="user", content="<b>Coast</b>")])
            elif path.endswith("/audio"):
                return route.fulfill(status=404, body="")
            else:
                data = []
            route.fulfill(json=data)
        else:
            local = static / (path or "index.html")
            if local.is_file():
                route.fulfill(path=local)
            else:
                route.abort()

    page.route("**/*", intercept)
    page.goto("https://room.test/")
    page.wait_for_selector(".letter")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(250)
    count = page.evaluate(
        """[...document.querySelectorAll('button,a,input,textarea,select,summary')].filter(e => e.offsetWidth && e.getBoundingClientRect().top < innerHeight).length"""
    )
    assert count <= 7 and page.locator("input,textarea").count() == 0
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    if "--capture" in sys.argv and engine.name == "webkit":
        page.screenshot(
            path=root / "docs/design" / ("phone.png" if mobile else "after.png")
        )
    page.locator("#pause").click()
    page.wait_for_selector("#pause[data-paused=true]")
    page.locator('a[href="#memory"]').click()
    page.get_by_text("Train to the coast").click()
    page.get_by_role("textbox", name="Memory", exact=True).fill("Train to Aarhus")
    page.get_by_text("Save memory").click()
    page.get_by_text("Train to Aarhus").click()
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_text("Delete memory").click()
    page.wait_for_selector(".empty")
    page.locator("#sections").select_option("#notes")
    page.get_by_text("A late train").click()
    page.get_by_label("Reply to this note").fill("Thank you")
    page.get_by_text("Save reply").click()
    page.wait_for_selector("dialog", state="hidden")
    assert ("api/notes/note/feedback", "POST") in calls
    page.locator("#sections").select_option("#archive")
    page.locator(".row").click()
    page.get_by_text("<b>Coast</b>").wait_for()
    assert not errors, errors
    print(engine.name, "phone" if mobile else "desktop", count, "controls, passed")
    browser.close()


with sync_playwright() as pw:
    for engine in [pw.webkit, pw.chromium]:
        for mobile in (False, True):
            check(engine, mobile)
