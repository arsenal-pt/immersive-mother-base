"""Exercise both measured counter stations and a rigid draft edit through the real planner."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import threading
import urllib.request
import uuid


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(packet, work, geometry, live_draft, browser_path):
    from playwright.sync_api import expect, sync_playwright
    case = work / ("browser-" + uuid.uuid4().hex)
    case.mkdir()
    preview = case / "source"
    preview.mkdir()
    for item in (packet / "source").iterdir():
        if item.is_file() and item.suffix in {".py", ".js", ".json", ".html", ".css"}:
            staged = work / "source" / item.name
            shutil.copyfile(staged if staged.is_file() else item, preview / item.name)
    shutil.copyfile(work / "source/gun-counter-stations.json", preview / "gun-counter-stations.json")
    # Actual reference photos stay with this private local preview.
    shutil.copytree(packet / "source/references", preview / "references")
    state = case / "draft"
    state.mkdir()
    draft_hash = file_hash(live_draft)
    shutil.copyfile(live_draft, state / live_draft.name)
    sys.path.insert(0, str(preview))
    from planner_server import Handler, PlannerAPI, PlannerStore, ThreadingHTTPServer
    store = PlannerStore(state, geometry)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    server.api = PlannerAPI(preview, store, port)
    runner = threading.Thread(target=server.serve_forever, daemon=True)
    runner.start()
    origin = f"http://127.0.0.1:{port}"
    def get(route):
        with urllib.request.urlopen(origin + route, timeout=8) as response:
            return json.load(response)
    def save_click(page, selector):
        with page.expect_response(lambda response: response.url == origin + "/planner-draft"
                                  and response.request.method == "POST" and response.status == 200):
            page.locator(selector).click()
        page.locator("#status").filter(has_text="Saved").wait_for()
    try:
        references = get("/planner-references")
        counter = {r["id"]: r for r in references["features"] if r.get("trainingDrill") == "gun-counter"}
        if len(counter) != 12 or sum(w["stand"] in counter for w in references["walkIns"]) != 4:
            raise ValueError("The planner API did not return both complete counter stations")
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(browser_path), headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(origin + "/#gun-counter", timeout=35000)
            page.locator("#status").filter(has_text="Draft ready").wait_for(timeout=35000)
            expect(page.locator("#training-drill")).to_have_value("gun-counter")
            expect(page.locator("[data-feature^=gun-counter-]")).to_have_count(12)
            expect(page.locator("[data-role-change]")).to_have_count(4)
            expect(page.locator("[data-training-walk][data-version=baseline]")).to_have_count(4)
            expect(page.locator("[data-feature^=standing-punch], [data-feature^=arm-check]")).to_have_count(0)
            page.screenshot(path=str(case / "Command-1-counter-stations.png"))
            anchor = counter["gun-counter-2a-stand"]
            page.locator("#item-search").fill("Counter 2A")
            page.locator("#annotations button").filter(has_text="Round 1").click()
            save_click(page, "#edit-feature")
            if not page.locator("#vertices").is_visible():
                page.locator("#vertices").locator("xpath=ancestor::details[1]/summary").click()
            pivot = anchor["vertices"][0]
            target_x, target_z = pivot["x"] + .25, pivot["z"] + .15
            angle = math.radians(15)
            page.locator("#vertices").fill(f"{target_x}, {target_z}")
            page.locator("#heading").fill(str((anchor["heading"] + 15) % 360))
            save_click(page, "#move-pair")
            changed = {a["id"][5:]: a for a in get("/planner-draft")["draft"]["annotations"] if a["id"].startswith("edit-gun-counter-")}
            expected = {k for k, row in counter.items() if row["trainingSlot"].startswith("2")}
            if set(changed) != expected:
                raise ValueError("The whole-station edit missed a mark or moved the other pair")
            largest = 0
            for name, row in changed.items():
                original = counter[name]
                before = original["vertices"][0]
                dx, dz = before["x"] - pivot["x"], before["z"] - pivot["z"]
                x = target_x + dx * math.cos(angle) + dz * math.sin(angle)
                z = target_z - dx * math.sin(angle) + dz * math.cos(angle)
                after = row["vertices"][0]
                error = math.hypot(x - after["x"], z - after["z"])
                largest = max(largest, error)
                yaw_error = abs((row["heading"] - original["heading"] - 15 + 180) % 360 - 180)
                if error > .001 or yaw_error > .001 or row["floorId"] != original["floorId"]:
                    raise ValueError("One of the approach, initial or role-change marks drifted")
            save_click(page, "#undo")
            if sum(a["id"].startswith("edit-gun-counter-") for a in get("/planner-draft")["draft"]["annotations"]) != 1:
                raise ValueError("Undo did not restore the pre-move draft")
            save_click(page, "#redo")
            page.locator("#training-drill").select_option("arm-check")
            expect(page.locator("[data-training-walk][data-version=baseline]")).to_have_count(4)
            expect(page.locator("[data-feature^=gun-counter-], [data-mark^=edit-gun-counter-]")).to_have_count(0)
            page.locator("#training-drill").select_option("standing-punch")
            expect(page.locator("[data-feature^=standing-punch]")).to_have_count(4)
            expect(page.locator("[data-training-pair][data-version=baseline]")).to_have_count(2)
            page.goto(origin + "/#gun-counter")
            expect(page.locator("[data-mark^=edit-gun-counter-]")).to_have_count(6)
            expect(page.locator("[data-training-walk][data-version=draft]")).to_have_count(2)
            browser.close()
        if errors:
            raise ValueError(str(errors))
        report = {"marks": len(counter), "routeWalks": 4, "roundTwoMarks": 4, "rigidEditMarks": len(changed),
                  "largestEditErrorMetres": largest, "undoRedoReload": True, "otherDrillsVerified": 2,
                  "draftBefore": draft_hash, "draftAfter": file_hash(live_draft),
                  "screenshot": str(case / "Command-1-counter-stations.png"), "nativeGameplay": False}
        (case / "BROWSER-VERIFIED.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report))
    finally:
        server.shutdown()
        server.server_close()
        runner.join(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "work", "geometry", "live_draft", "browser_path"):
        parser.add_argument(name, type=Path)
    check(**vars(parser.parse_args()))
