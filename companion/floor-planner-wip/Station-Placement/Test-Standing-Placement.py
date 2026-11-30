"""Check a real mixed-drill editor export against the surveyed deck and the reopened route bank."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


def load_builder():
    source = Path(__file__).with_name("Build-Paired-Station.py")
    spec = importlib.util.spec_from_file_location("paired_station",source)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def run(assets, source, export, output):
    output.mkdir()
    builder = load_builder()
    mixed = json.loads(export.read_bytes())
    version = "1.0.0-scene.23"
    accepted, excluded = {}, {}

    def check(name, draft, selected=version, build=False, reject=None):
        f = export.resolve() if build else output/(name+".json")
        if not build:
            builder.write_json(f,draft)
        options = SimpleNamespace(assets=assets,planner_source=source,draft=f,training_version=selected,
                                  review=not build,output=output/(name+"-candidate"))
        try:
            result = builder.compile_station(options)
        except (ValueError, RuntimeError) as error:
            if reject is None or reject.lower() not in str(error).lower():
                raise
            excluded[name] = str(error)
            return None
        if reject is not None:
            raise AssertionError(name+" unexpectedly passed")
        accepted[name] = result["trainingVersion"]
        return result

    arm = copy.deepcopy(mixed)
    arm["annotations"] = [r for r in arm["annotations"] if not r["id"].startswith("edit-standing-punch-")]
    standing = copy.deepcopy(mixed)
    standing["annotations"] = [r for r in standing["annotations"] if not r["id"].startswith("edit-arm-check-")]
    check("legacy-arm",arm,"1.0.0-scene.21")
    check("current-arm",arm)
    separate = check("punch-only",standing)
    assert set(separate["drillFootprints"]) == {"standing-punch"} and set(separate["standingPunchStations"]) == {2}
    both = check("both",mixed)
    assert set(both["stations"]) == {1} and set(both["standingPunchStations"]) == {2}
    assert set(both["drillFootprints"]) == {"arm-check","standing-punch"}
    check("incompatible-controller",standing,"1.0.0-scene.21",reject="scene.23")

    conflict = copy.deepcopy(standing)
    side = next(r for r in conflict["annotations"] if r["id"] == "edit-standing-punch-2a-stand")
    side.pop("binding",None)
    side["vertices"][0]["x"] += .05
    check("changed-spacing",conflict,reject="Conflicting points")
    bad_deck = copy.deepcopy(standing)
    side = next(r for r in bad_deck["annotations"] if r["id"] == "edit-standing-punch-2a-stand")
    side["worldY"] += 1
    check("different-height",bad_deck,reject="deck height")

    marks = separate["punchPlan"][1]["marks"]
    a,b = [row["nodes"][row["standingNode"]] for row in marks]
    centre = {axis:(a[axis]+b[axis])/2 for axis in "xyz"}
    side = next(r for r in standing["annotations"] if r["id"] == "edit-standing-punch-2a-stand")
    for shape in ("point","polygon"):
        masked = copy.deepcopy(standing)
        mark = {key:side[key] for key in ("layoutId","platformId","floorId","worldY")}
        mark.update(id="protected-training-test",category="protected",kind=shape,vertices=[centre])
        if shape == "polygon":
            mark["vertices"] = [dict(centre,x=centre["x"]+dx,z=centre["z"]+dz)
                               for dx,dz in ((-.009,-.007),(.009,-.007),(.009,.007),(-.009,.007))]
        masked["annotations"].append(mark)
        check("protected-"+shape,masked,reject="protected")
    over_water = copy.deepcopy(standing)
    for mark in over_water["annotations"]:
        if mark["id"].startswith("edit-standing-punch-"):
            mark.pop("binding",None)
            mark["vertices"][0]["x"] += 160
    check("outside-platform",over_water,reject="support")

    result = check("mixed",mixed,build=True)
    assert result["draftSHA256"] == hashlib.sha256(export.read_bytes()).hexdigest()
    assert result["unchangedRoutes"] == 740 and result["rollbackFPKByteExact"]
    assert result["changedStations"] == [1] and result["changedPunchStations"] == [2]
    assert result["baselineControllerSHA256"] == "fca6a99cc96867f5640b47b3e5bfa9b08b7f99378270c5449518f3564e0ab353"
    receipt = {"exportSHA256":hashlib.sha256(export.read_bytes()).hexdigest(),"accepted":accepted,
               "excluded":excluded,"candidate":result,"installed":False,"nativePlayed":False}
    builder.write_json(output/"TEST-RESULT.json",receipt)
    print("Two editor placements compiled together. Four station routes changed; 740 retained their original bytes.")
    print("Protected points and narrow outlines between the soldiers were rejected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("assets","source","export","output"):
        parser.add_argument("--"+key,type=Path,required=True)
    run(**vars(parser.parse_args()))
