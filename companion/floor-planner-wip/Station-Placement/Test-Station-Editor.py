"""Exercise the paired station editor with a disposable copy of the player's draft."""
import argparse
import json
import math
from pathlib import Path
import shutil
import sys
import threading
import urllib.request

def run(assets, source, output):
    output.mkdir()
    private=assets/"motherbase-floorplanner-20261110/source"
    web=output/"source"
    shutil.copytree(private,web)
    for name in ("floor-planner.html","floor-planner.js","planner_server.py","standing-punch-stations.json"):
        shutil.copyfile(source/name,web/name)
    sys.path.insert(0,str(web))
    from planner_server import Handler, ThreadingHTTPServer, PlannerAPI, PlannerStore
    from playwright.sync_api import expect, sync_playwright
    data=assets/"motherbase-floorplanner-20261103"
    original=data/"user-plan/floor-planner-draft.json"
    before=original.read_bytes();state=output/"state";state.mkdir()
    shutil.copyfile(original,state/original.name)
    class PreviewHandler(Handler):
        def log_message(self,*args):
            pass
    with ThreadingHTTPServer(("127.0.0.1",0),PreviewHandler) as server:
        port=server.server_address[1]
        server.api=PlannerAPI(web,PlannerStore(state,data/"geometry/planner-geometry.json"),port)
        thread=threading.Thread(target=server.serve_forever);thread.start()
        base=f"http://127.0.0.1:{port}"
        def saved():
            with urllib.request.urlopen(base+"/planner-draft",timeout=5) as reply:
                return json.load(reply)
        def saved_action(page,action):
            with page.expect_response(lambda res:res.url==base+"/planner-draft" and res.request.method=="POST" and res.status==200,timeout=16000):
                action()
            page.locator("#status").filter(has_text="Saved · revision").wait_for()
        try:
            with sync_playwright() as playwright:
                browser=playwright.chromium.launch(executable_path="C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",headless=True)
                page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
                errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(base+"/#training-stations",wait_until="domcontentloaded")
                page.locator("#status").filter(has_text="Draft ready").wait_for(timeout=35000)
                page.locator("#item-search").fill("CQC 1A")
                page.locator("#annotations button").filter(has_text="Standing mark").click()
                saved_action(page,lambda:page.locator("#edit-feature").click())
                assert page.locator("#move-pair").is_visible()
                before_selection=saved()
                if not page.locator("#vertices").is_visible():
                    page.locator("#vertices").locator("xpath=ancestor::details[1]/summary").click()
                overlay=json.loads((web/"training-stations.json").read_bytes())
                nodes={q["id"]:q for q in overlay["features"]}
                anchor=nodes["arm-check-1a-stand"];old=anchor["vertices"][0]
                page.locator("#vertices").fill(f"{old['x']+.25}, {old['z']}")
                page.locator("#heading").fill(str((anchor["heading"]+15)%360))
                saved_action(page,lambda:page.locator("#move-pair").click())
                result=saved()
                edits={q["id"][5:]:q for q in result["draft"]["annotations"] if q["id"].startswith("edit-arm-check-")}
                assert set(edits)=={k for k in nodes if k.startswith("arm-check-1")}
                for key,edit in edits.items():
                    pt=nodes[key]["vertices"][0];dx,dz=pt["x"]-old["x"],pt["z"]-old["z"]
                    angle=math.radians(15);loc=edit["vertices"][0]
                    assert math.dist((loc["x"],loc["z"]),(old["x"]+.25+dx*math.cos(angle)+dz*math.sin(angle),
                                     old["z"]-dx*math.sin(angle)+dz*math.cos(angle)))<1e-8
                    assert abs(math.remainder(edit["heading"]-nodes[key]["heading"]-15,360))<1e-8
                for path in ("arm-check-1a-stand","arm-check-1b-stand"):
                    paths=page.locator(f'[data-training-walk="{path}"]')
                    assert paths.count()==2 and paths.nth(0).get_attribute("d") != paths.nth(1).get_attribute("d")
                saved_action(page,lambda:page.locator("#undo").click())
                assert saved()["draft"]==before_selection["draft"]
                saved_action(page,lambda:page.locator("#redo").click())
                assert saved()["draft"]==result["draft"]
                if not page.locator("#export").is_visible():
                    page.locator("#export").locator("xpath=ancestor::details[1]/summary").click()
                with page.expect_download() as downloading:page.locator("#export").click()
                downloading.value.save_as(output/"browser-draft.json")
                assert json.loads((output/"browser-draft.json").read_bytes()) == result["draft"]
                page.goto(base+"/#annotation=edit-arm-check-1b-stand",wait_until="domcontentloaded")
                page.locator("#editor").wait_for()
                page.locator("#binding").filter(has_text="edit-arm-check-1b-stand").wait_for(state="attached")
                page.reload(wait_until="domcontentloaded")
                page.locator("#binding").filter(has_text="edit-arm-check-1b-stand").wait_for(state="attached")
                assert page.locator("#training-drill").input_value() == "arm-check"
                page.locator("#training-drill").select_option("standing-punch")
                assert page.url.endswith("#standing-punch")
                expect(page.locator("[data-feature^='standing-punch']")).to_have_count(4)
                expect(page.locator("[data-feature^='arm-check'], [data-mark^='edit-arm-check'], [data-training-walk]")).to_have_count(0)
                expect(page.locator("[data-training-pair][data-version=baseline]")).to_have_count(2)
                punch = json.loads((web/"standing-punch-stations.json").read_bytes())
                points = {row["id"]:row for row in punch["features"]}
                first = points["standing-punch-2b-stand"]
                page.locator('[data-feature="standing-punch-2b-stand"] [data-station-point]').click()
                saved_action(page,lambda:page.locator("#edit-feature").click())
                before_punch = saved()["draft"]
                if not page.locator("#vertices").is_visible():
                    page.locator("#vertices").locator("xpath=ancestor::details[1]/summary").click()
                origin = first["vertices"][0]
                page.locator("#vertices").fill(f"{origin['x']-.35}, {origin['z']+.15}")
                page.locator("#heading").fill(str((first["heading"]-20)%360))
                saved_action(page,lambda:page.locator("#move-pair").click())
                mixed = saved()["draft"]
                arm = lambda draft: [row for row in draft["annotations"] if row["id"].startswith("edit-arm-check-")]
                assert arm(mixed) == arm(result["draft"])
                punch_edits = {row["id"][5:]:row for row in mixed["annotations"] if row["id"].startswith("edit-standing-punch-")}
                assert set(punch_edits) == {"standing-punch-2a-stand","standing-punch-2b-stand"}
                for key, edit in punch_edits.items():
                    point = points[key]["vertices"][0]
                    dx, dz = point["x"]-origin["x"], point["z"]-origin["z"]
                    angle = math.radians(-20)
                    target = edit["vertices"][0]
                    assert math.dist((target["x"],target["z"]),
                        (origin["x"]-.35+dx*math.cos(angle)+dz*math.sin(angle),
                         origin["z"]+.15-dx*math.sin(angle)+dz*math.cos(angle))) < 1e-8
                    assert abs(math.remainder(edit["heading"]-points[key]["heading"]+20,360)) < 1e-8
                expect(page.locator('[data-training-pair="2"][data-version=draft]')).to_have_count(1)
                saved_action(page,lambda:page.locator("#undo").click())
                assert saved()["draft"] == before_punch
                saved_action(page,lambda:page.locator("#redo").click())
                assert saved()["draft"] == mixed
                if not page.locator("#export").is_visible():
                    page.locator("#export").locator("xpath=ancestor::details[1]/summary").click()
                with page.expect_download() as downloading: page.locator("#export").click()
                downloading.value.save_as(output/"mixed-stations.json")
                assert json.loads((output/"mixed-stations.json").read_bytes()) == mixed
                page.goto(base+"/#annotation=edit-standing-punch-2a-stand",wait_until="domcontentloaded")
                page.reload(wait_until="domcontentloaded")
                page.locator("#status").filter(has_text="Draft ready").wait_for(timeout=35000)
                page.locator("#editor").wait_for()
                expect(page.locator("#training-drill")).to_have_value("standing-punch")
                page.locator("#binding").filter(has_text="edit-standing-punch-2a-stand").wait_for(state="attached")
                placement = json.loads(page.locator("#location-reference").input_value())
                assert placement["annotationId"] == "edit-standing-punch-2a-stand", (page.url,placement["annotationId"])
                assert placement["requestedWorldVertices"] == punch_edits["standing-punch-2a-stand"]["vertices"]
                page.locator("#focus-training").click()
                page.screenshot(path=str(output/"standing-punch-desktop.png"))
                page.set_viewport_size({"width":780,"height":960})
                metric=page.context.new_cdp_session(page).send("Page.getLayoutMetrics")
                assert metric["cssContentSize"]["width"] <= metric["cssLayoutViewport"]["clientWidth"]+1
                page.screenshot(path=str(output/"paired-station.png"))
                assert not errors,errors
                browser.close()
        finally:
            server.shutdown();thread.join(10)
            assert not thread.is_alive()
    assert original.read_bytes()==before
    print("Two drills tested in Edge. Each pair retained its spacing and facing; undo, redo, mixed export, deep links and narrow layout passed.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("assets","source","output"):
        parser.add_argument("--"+key,type=Path,required=True)
    run(**vars(parser.parse_args()))
