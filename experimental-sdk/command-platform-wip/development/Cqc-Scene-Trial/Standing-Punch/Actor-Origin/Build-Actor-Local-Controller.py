"""Build a private test controller paired with the reopened actor-local punch motion."""
import argparse
import hashlib
import json
import math
from pathlib import Path


PARENT_MANIFEST = "59bab68cbb98d724ba069036b24958c05680bd92318ffd058de939088f70341e"
PARENT_CONTROLLER = "8f89ef4c51da88393f582da231dc029efa7c1a52cea725ee86500d410c11070e"
SOURCE_PARTNER = "18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4"
CONTROLLER = "core/GameDir/mod/nlab/NativeCqcTraining.lua"
MARK_XZ = (0.4806535840034485, 0.8024905920028687)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected controller source: " + old[:85])
    return source.replace(old, new, 1)


def staged_lua(original, data):
    new_role = data["after"]["drill_partner"]
    old_role = data["before"]["drill_partner"]
    if (old_role["sha256"] != SOURCE_PARTNER or old_role["sha256"] == new_role["sha256"]
            or new_role["intervals"] != 304 or new_role["virtualPath"] != old_role["virtualPath"]):
        raise ValueError("The independent standing receiver body has not been verified")
    for name in ("firstRoot", "lastRoot"):
        old, new = old_role[name], new_role[name]
        if len(new) != 3 or not all(math.isfinite(v) for v in new):
            raise ValueError("Invalid receiver endpoint")
        if math.dist(old, [new[0]+MARK_XZ[0],new[1],new[2]+MARK_XZ[1]]) > .00001:
            raise ValueError("Receiver endpoints do not use the registered horizontal coordinate change")
    if math.hypot(new_role["firstRoot"][0],new_role["firstRoot"][2]) > .00001:
        raise ValueError("Receiver does not start on its own walked mark")
    for name in ("drill_lead", "hold_punch", "hold_recoil"):
        if data["after"][name] != data["before"][name]:
            raise ValueError("Unexpected change to " + name)
    has_bom = original.startswith(b"\xef\xbb\xbf")
    raw = original.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    source = raw.replace("\r\n","\n")
    # The physical spacing between the two soldiers is still the original scene formation.
    old_comment = "-- Decoded Soldier2 roots, relative to the puncher's frame-2096 position and yaw."
    source = once(source,old_comment,"-- Original spacing between the two walked marks in the standing-punch formation.")
    old_end = "receiver={x=0.480653584003448,y=0,z=0.802490592002869}}"
    x,y,z = new_role["lastRoot"]
    source = once(source,old_end,"receiver={x=%.17g,y=%.17g,z=%.17g}}" % (x,y,z))
    lines = source.splitlines(keepends=True)
    start = next(i for i,line in enumerate(lines) if "-- The receiver's punch clip already carries" in line)
    if lines[start-1].strip()!='if role=="receiver" then' or lines[start+3].strip()!="end":
        raise ValueError("Receiver origin calculation changed")
    if 'formation.ScenePoint' not in lines[start+1] or 'startPoint.x=startPoint.x-offset.x' not in lines[start+2]:
        raise ValueError("Expected the original common-origin correction")
    source = once(source,"".join(lines[start-1:start+4]),"     -- Both continuous role clips now start at the soldier's own walked mark.\n")
    return (b"\xef\xbb\xbf" if has_bom else b"") + source.replace("\n",newline).encode("utf-8")


def main(parent, bindings, expected_bindings, output):
    description = bindings.read_bytes()
    if digest(description) != expected_bindings:
        raise ValueError("Motion binding receipt changed")
    evidence = json.loads(description)
    if not evidence["physicallyReopened"] or not evidence["worldPoseAndBootComparisonPassed"]:
        raise ValueError("A matching physical motion and pose comparison are required")
    for case in ("before", "after"):
        if set(evidence[case]) != {"drill_lead","drill_partner","hold_punch","hold_recoil"}:
            raise ValueError("Incomplete four-role motion binding")
    m = (parent / "installer/package-manifest.json").read_bytes()
    if digest(m)!=PARENT_MANIFEST:
        raise ValueError("Expected the reviewed scene.21 release")
    entries = json.loads(m)["files"]
    if len(entries)!=21:
        raise ValueError("Unexpected number of mod scripts")
    sources = {}
    for entry in entries:
        rel = entry["source"]
        if not rel.startswith("core/GameDir/mod/") or ".." in Path(rel).parts:
            raise ValueError("Invalid script path")
        content = (parent/rel).read_bytes()
        if digest(content)!=entry["sha256"]:
            raise ValueError("Parent script changed: "+rel)
        sources[rel] = content
    if digest(sources[CONTROLLER]) != PARENT_CONTROLLER:
        raise ValueError("Unexpected native CQC controller")
    sources[CONTROLLER] = staged_lua(sources[CONTROLLER],evidence)
    expected = {rel:digest(data) for rel,data in sources.items()}
    # All output here is a test fixture. The release installer gets built separately.
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    for rel,content in sources.items():
        path=output/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as file:
            file.write(content)
    actual={p.relative_to(output).as_posix():digest(p.read_bytes()) for p in (output/"core").rglob("*.lua")}
    if actual != expected:
        raise ValueError("Staged script readback differs")
    report={"parentManifest":PARENT_MANIFEST,"parentController":PARENT_CONTROLLER,
            "controllerSha256":actual[CONTROLLER],"bindingsSha256":expected_bindings,
            "sha256":actual,"gameLaunched":False,"installed":False}
    with (output/"CONTROLLER-BINDINGS.PRIVATE.json").open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
    print("Validated 21 actual scripts; new controller",report["controllerSha256"])


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent",type=Path);parser.add_argument("bindings",type=Path)
    parser.add_argument("expected_bindings");parser.add_argument("output",type=Path)
    a=parser.parse_args()
    main(a.parent,a.bindings,a.expected_bindings,a.output)
