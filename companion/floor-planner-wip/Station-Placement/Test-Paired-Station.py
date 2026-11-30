"""Exercise planner export, native route-bank readback, rollback and the ordinary DD controller."""
from pathlib import Path
import argparse
import copy
import importlib.util
import json
import math
import shutil
import sys
from types import SimpleNamespace

def load(path, name):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(assets, project, output, browser_draft=None):
    adapter = load(Path(__file__).with_name("Build-Paired-Station.py"),"pair_placement")
    output.mkdir()
    base = assets/"motherbase-floorplanner-20261103/user-plan/floor-planner-draft.json"
    archived = assets/"imb-floorplanner-cqc-20261119/qa/final-test-state/floor-planner-draft.json"
    live_before = base.read_bytes()
    example = json.loads(archived.read_bytes())["draft"]
    anchor = next(row for row in example["annotations"] if row["id"]=="edit-arm-check-1a-stand")
    original_overlay = json.loads((assets/"motherbase-floorplanner-20261110/source/training-stations.json").read_bytes())
    nodes = {q["id"]:q for q in original_overlay["features"]}
    original = nodes["arm-check-1a-stand"]
    assert abs(anchor["vertices"][0]["x"]-original["vertices"][0]["x"]-.25) < 1e-8

    def run(name,document,review=True):
        target=output/(name+".json")
        adapter.write_json(target,document)
        return adapter.compile_station(SimpleNamespace(assets=assets,draft=target,review=review,output=output/(name+"-candidate")))

    positive = run("actual-planner-export",example,False)
    assert positive["changedStations"] == [1] and positive["unchangedRoutes"] == 742
    rotated = copy.deepcopy(example)
    active = next(row for row in rotated["annotations"] if row["id"]==anchor["id"])
    active["heading"] = (active["heading"]+15)%360
    if browser_draft is not None:
        rotated = json.loads(browser_draft.read_bytes())
        rotated = rotated.get("draft", rotated)
    second = run("translated-and-turned",rotated,False)
    candidate=output/"translated-and-turned-candidate"
    proposal=json.loads((candidate/"placement.json").read_bytes())
    assert math.isclose(proposal["transforms"]["1"]["rotationDegrees"],15,abs_tol=1e-6)
    assert all(abs(x["partnerSpacingMetres"]-1.159413241802059) < .000004 for x in second["stations"])
    assert all(abs(length-.6)<.000004 for station in second["stations"] for length in station["approachMetres"])

    def clone_mark(base_id):
        feature=nodes[base_id]
        return dict(id="edit-"+base_id,layoutId=feature["layoutId"],platformId=feature["platformId"],
                    floorId=feature["floorId"],worldY=feature["worldY"],kind="point",category="cqc",
                    vertices=copy.deepcopy(feature["vertices"]),heading=feature["heading"],radius=0,
                    label=feature["label"],notes="")

    moved_b = clone_mark("arm-check-2b-stand")
    moved_b["vertices"][0]["x"] += .25
    both = copy.deepcopy(example)
    both["annotations"].append(moved_b)
    two_stations=run("both-stations",both,False)
    assert two_stations["changedStations"] == [1,2] and two_stations["unchangedRoutes"] == 740

    invalid = {}
    def reject(name,document,reason):
        try:
            run(name,document,False)
        except ValueError as error:
            assert reason in str(error),(name,str(error))
            invalid[name]=str(error)
        else:
            raise AssertionError("Accepted invalid draft: "+name)
        assert not (output/(name+"-candidate")).exists()

    reject("unchosen-player-draft",json.loads(live_before),"no moved")
    stale=copy.deepcopy(example);stale["geometryRevision"]="old";reject("old-survey",stale,"survey revision")
    def with_anchor(**fields):
        doc=copy.deepcopy(example)
        edit=next(row for row in doc["annotations"] if row["id"]==anchor["id"])
        edit.update(fields)
        return doc
    reject("wrong-variant",with_anchor(platformId="ly003:1"),"Command 1")
    reject("wrong-deck",with_anchor(floorId="ly003:0:nav-y:-8.050656"),"main deck")
    reject("mismatched-binding",with_anchor(vertices=[{"x":20,"y":0,"z":-20}]),"coordinates disagree")
    reject("off-deck",with_anchor(binding=None,vertices=[{"x":450,"y":0,"z":-20}]),"deck edge")
    conflict=copy.deepcopy(example);partner=clone_mark("arm-check-1b-stand");partner["vertices"][0]["x"]+=.5
    conflict["annotations"].append(partner);reject("stretched-pair",conflict,"Conflicting points")
    blocker=copy.deepcopy(example);pts=run("map-review",example)["routePlan"]
    middle=[p for q in pts if q["station"]==1 for p in adapter.positions(q)]
    xyz=[sum(p[i] for p in middle)/len(middle) for i in range(3)]
    blocker["annotations"].append(dict(id="protected-between-boots",layoutId="3",platformId=adapter.PLATFORM,
        floorId=adapter.FLOOR,kind="circle",category="protected",radius=.04,worldY=0,
        vertices=[dict(zip("xyz",xyz))]))
    reject("blocked-in-between",blocker,"protected area")
    cover=nodes["arm-check-2a-stand"]["vertices"]
    reject("station-on-station",with_anchor(binding=None,vertices=cover),"overlap")
    duplicate=copy.deepcopy(example);duplicate["annotations"].append(copy.deepcopy(anchor));reject("duplicate-anchor",duplicate,"draft ID")

    run_root=output/"controller-test"
    scene=assets/adapter.TRAINING_PACKAGES[second["trainingVersion"]][0]
    shutil.copytree(scene/"core",run_root/"core")
    runtime=run_root/"core/GameDir/mod/nlab/NativeCqcTraining.lua"
    shutil.copyfile(candidate/"NativeCqcTraining.lua",runtime)
    fixture=run_root/"fixture";fixture.mkdir()
    source=project/"Cqc-Scene-Trial/Arm-Check/Controller"
    for name in ("Test-Arm-Cycle.py","Test-Arm-Cycle.lua"):
        shutil.copyfile(source/name,fixture/name)
    # Feed the independently reopened FoxLib coordinates to the existing ordinary command fixture.
    lua_before=(source/"ArmCycleProfile.lua").read_bytes()
    obs={q["hash"]:q for q in json.loads((candidate/"foxlib-readback.json").read_bytes())["observations"]}
    plan=json.loads((candidate/"route-plan.json").read_bytes())
    angles={q["name"]:math.radians(math.remainder(nodes[f"arm-check-{q['station']}{q['frame']}-stand"]["heading"]+
                proposal["transforms"][str(q["station"])]["rotationDegrees"],360)) for q in plan if str(q["station"]) in proposal["transforms"]}
    expected=adapter.update_controller(lua_before,plan,angles,obs,second["routeFPKSHA256"],
                                       adapter.digest((candidate/"placement.json").read_bytes()))
    (fixture/"ArmCycleProfile.lua").write_bytes(expected)
    tests=load(fixture/"Test-Arm-Cycle.py","ordinary_arm_test")
    checked=tests.run(run_root,assets/"imb-cqc-facing-20261118",project.parent/"python-libs",
                      dest=output/"ordinary-controller.json",cases=["normal","moved_actor","independent_pair_delay"])
    for name,row in checked["cases"].items():
        assert row["maximumPlacementDisplacementMetres"] < 1e-8 and row["cleanup"]
        assert len(row["pairs"])==2 and all(p["rounds"]==4 and p["cycles"]==2 for p in row["pairs"])
    assert base.read_bytes()==live_before
    report=dict(realBrowserExport=positive,turned=second,bothStations=two_stations,excluded=invalid,
                ordinary=checked["cases"],playerDraftSHA256=adapter.digest(live_before),installed=False,native=False)
    adapter.write_json(output/"TEST-RESULT.json",report)
    print(f"Three packed candidates, {len(invalid)} exclusions, two pairs through four rounds in each of three Lua cases.")

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ("assets","project","output"):
        cli.add_argument("--"+name,type=Path,required=True)
    cli.add_argument("--browser-draft",type=Path)
    main(**vars(cli.parse_args()))
