"""Build the scene.22 native launcher and its passive patrol-return recorder."""
from pathlib import Path
import argparse
import hashlib
import json
import re
from uuid import uuid4


PREVIOUS = "1.0.0-scene.21"
VERSION = "1.0.0-scene.22"
PREVIOUS_REPORT = "4c3719860898c7e9aad58f62e94b63f14f6e2bfb286614dfcf45b85322281e45"
PREVIOUS_LAUNCHER = "612d0e39c4b9157b2198923ac405f9b1c9af552e24951153139aec6ff4fa2832"
PREVIOUS_OBSERVER = "9878fbac14680adb82f6cce4d369b04ddd8ae90b7b43980f52f3284fd998dfc3"
PROOF = "2133898d5f136d3e2e9636120270c1cfd921177f464e6957b1520e7500d5022e"
CASE = "E:/MGSV Modding/Private-Trials/sc22walk-20261120"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_pinned(path, pin):
    data = path.read_bytes()
    if digest(data) != pin:
        raise ValueError("Unexpected handoff source " + str(path))
    return data


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("The reviewed source section changed: " + old[:90])
    return text.replace(old, new, 1)


def import_helper(name, filename, pin):
    return (f'{name}_source = Path(__file__).resolve().with_name("{filename}")\n'
            f'if hashlib.sha256({name}_source.read_bytes()).hexdigest() != "{pin}":\n'
            f'    raise ValueError("The reviewed {filename} differs")\n'
            f'{name} = runpy.run_path(str({name}_source))\n')


def build_station_reviewer(source, package, receipt):
    body = json.loads(read_pinned(package/"ACTOR-LOCAL-BODY-BINDINGS.PRIVATE.json", receipt["actorLocalBodyBindings"]))
    names = {"initiator": "drill_lead", "receiver": "drill_partner"}
    endpoints = {}
    for role, name in names.items():
        clip = body["after"][name]
        if clip["intervals"] != 304 or clip["firstRoot"][::2] != [0, 0]:
            raise ValueError("Expected both actors to start on their own physical marks")
        endpoints[role] = tuple(clip["lastRoot"])
    source = once(source, "CONTINUOUS_FRAMES = 304", f"LOCAL_END = {endpoints!r}\nCONTINUOUS_FRAMES = 304")
    source = once(source, "    staff_marks = {}\n    local_x, local_y, local_z = RECEIVER_OFFSET",
                  "    staff_marks = {}")
    start = source.index("        c, s = math.cos(heading), math.sin(heading)\n        x, y, z = anchor",
                         source.index("def continuous_evidence("))
    stop = source.index("        if rnd > 1:", start)
    source = source[:start] + "        local_x, local_y, local_z = LOCAL_END[role]\n        x, y, z = anchor\n        c, s = math.cos(heading), math.sin(heading)\n        expected = (x + c * local_x + s * local_z, y + local_y, z - s * local_x + c * local_z)\n        if max(point_error(expected, point(end, \"sourceTerminal\"))) > GEOMETRY_EPSILON:\n            raise ValueError(\"The terminal differs from the packed end of this actor's assigned motion.\")\n" + source[stop:]
    source = once(source, '            actor_anchor = anchor if role == "initiator" else (neutral_x, y, neutral_z)',
                  '            actor_anchor = anchor')
    source = once(source, '        authored_mark = anchor if role == "initiator" else (neutral_x, y, neutral_z)',
                  '        authored_mark = anchor')
    runtime = read_pinned(package/"core/GameDir/mod/nlab/NativeCqcTraining.lua", receipt["controllerSha256"]).decode("utf-8")
    route_line = next(line for line in runtime.splitlines() if line.strip().startswith('punch_counter={{"nlab_c1_punch_'))
    actual_routes = re.findall(r'"(nlab_c1_punch_s[12]_(?:lead|partner)_[0-9]+)"', route_line)
    if len(actual_routes) != 4 or len(set(actual_routes)) != 4:
        raise ValueError("The source route table did not identify all four standing marks")
    routes = {}
    for station in (1, 2):
        lead, other = actual_routes[2*(station-1):2*station]
        if f"_s{station}_lead_" not in lead or f"_s{station}_partner_" not in other:
            raise ValueError("Physical station route order changed")
        routes[station] = {"initiator": lead, "receiver": other}
    source = once(source, "CONTINUOUS_FRAMES = 304", f"WALK_ROUTES = {routes!r}\nCONTINUOUS_FRAMES = 304")
    old_definition = "def continuous_evidence(trial, returns, walked=False):"
    new_definition = "def continuous_evidence(trial, returns, walked=False, station=None):"
    source = once(source, old_definition, "def check_return_requests(previous, current, hold, route):\n    serial = current[\"motionRequests\"] - previous[\"motionRequests\"]\n    walk = hold.get(\"walkedReturn\")\n    if walk is None:\n        if serial != 2:\n            raise ValueError(\"An on-mark swap requires exactly one hold and one new continuous motion.\")\n        return False\n    if not isinstance(walk, dict) or walk.get(\"route\") != route or serial != 3:\n        raise ValueError(\"A walking swap requires its own station route, one action release, one hold and one start.\")\n    times = [previous[\"receivedAt\"], walk.get(\"issued\"), walk.get(\"held\"), hold.get(\"arrivedAt\"), current[\"sentAt\"]]\n    if not all(finite_number(t) for t in times) or times != sorted(times) or walk[\"issued\"] >= walk[\"held\"]:\n        raise ValueError(\"The walking return is outside its actor's end-to-hold time window.\")\n    initial = point(walk, \"from\")\n    arrived = point(walk, \"arrived\")\n    target = point(hold, \"requested\")\n    departure_horizontal, departure_vertical = point_error(initial, point(hold, \"reportedStart\"))\n    arrived_horizontal, arrived_vertical = point_error(arrived, target)\n    if (departure_horizontal > .5 + GEOMETRY_EPSILON or departure_vertical > .25 + GEOMETRY_EPSILON\n            or arrived_horizontal > .005 + GEOMETRY_EPSILON or arrived_vertical > .01 + GEOMETRY_EPSILON):\n        raise ValueError(\"The walking return lacks a matched departure and a measured arrival on its own mark.\")\n    return True\n\n\n" + new_definition)
    source = once(source, "    staff_marks = {}",
                  '    staff_marks = {}\n    walked_corrections = 0\n'
                  '    opening_role = {item["id"]: item["role"] for item in starts if item["round"] == 1}')
    source = once(source, "            if serial != previous_end[\"motionRequests\"] + 2:\n                raise ValueError(\"Role swap issued more than one hold and one continuous start.\")", "            first_role = opening_role[start[\"id\"]]\n            route = WALK_ROUTES[station][first_role]\n            hold = swaps[slot, rnd, start[\"id\"]]\n            if check_return_requests(previous_end, start, hold, route):\n                walked_corrections += 1")
    source = once(source, "verifiedUnchangedControllerRequests=len(starts))",
                  "verifiedUnchangedControllerRequests=len(starts), witnessedReturnRoutes=walked_corrections)")
    source = once(source, "continuous_evidence(trial, returns, walked))",
                  'continuous_evidence(trial, returns, walked, last["station"]))')
    return source


def build_observer(text, receipt, admission, tail, reviewer_pin):
    marker = 'def check_payload(package, lua_root, archive):'
    imports = import_helper("actor_local", "actor_local_trial.py", admission) + import_helper("patrol", "patrol_return.py", tail)
    profile = (f'PACKAGES[{VERSION!r}] = dict(PACKAGES[{PREVIOUS!r}], case=Path({CASE!r}), '
               f'status={receipt["status"]!r}, manifest={receipt["manifestSha256"]!r}, '
               f'controller={receipt["controllerReceipt"]!r}, proof={PROOF!r})\n')
    text = once(text, marker, imports + profile + '\n\n' + marker)
    current = '''    if manifest["version"] == "1.0.0-scene.22":
        current_receipt = actor_local["check_sources"](package, lua_root)
        actor_local["check_archive"](archive)
        return current_receipt
'''
    text = once(text, '    profile = PACKAGES.get(manifest["version"])', current + '    profile = PACKAGES.get(manifest["version"])')
    before, after = text.split("def terminal_reviewer(", 1)
    after = after.replace("'1.0.0-scene.21')", "'1.0.0-scene.21', '1.0.0-scene.22')")
    after = after.replace('"1.0.0-scene.21")', '"1.0.0-scene.21", "1.0.0-scene.22")')
    anchor = '        if any(sha(folder/name) != digest for name,digest in hashes.items()):'
    select_reviewer = ('        punch_name = "Review-Station-Punch.py"\n'
                       '        if package_version == "1.0.0-scene.22" and technique == "punch_counter":\n'
                       '            punch_name = "Review-Actor-Local-Punch.py"\n'
                       f'            hashes[punch_name] = {reviewer_pin!r}\n')
    after = once(after, anchor, select_reviewer + anchor)
    after = once(after, 'folder/"Review-Station-Punch.py",', 'folder/punch_name,')
    role_line = '                    frame = dict(seconds=time.monotonic()-t0,tick=tick,state=a["state"],'
    binding = '''                    if version == "1.0.0-scene.22":
                        return_roster = patrol["bind_roster"](a["participants"], state)
'''
    after = once(after, role_line, binding + role_line)
    marker = '                    if terminal_seen is None:\n'
    branch = '''                    if version == "1.0.0-scene.22":
                        terminal_seen = time.monotonic()
                        result["terminal"] = last

                        def check_return_recorder():
                            ob.guard_owned(owner)
                            if base.free_memory() < 4 * 1024**3 or recorder.video.poll() is not None:
                                raise RuntimeError("The owned recording or memory reserve ended")

                        def record_audience(snapshot):
                            frame = audience_frame(snapshot, epoch, terminal=True)
                            if frame is not None:
                                result["trainingAudience"] = frame

                        record_audience(state)
                        try:
                            if hasattr(review, "capture_original"):
                                result["evidence"] = review(last, epoch, arm_original)
                            else:
                                result["evidence"] = review(last, epoch)
                        finally:
                            result["patrolReturn"] = patrol["film_patrol_return"](
                                epoch=epoch, terminal_time=terminal_seen, observation_deadline=deadline,
                                dispatch_time=t0, terminal_tick=tick, participants=return_roster,
                                snapshot=lambda: base.snapshot(launch), check_recording=check_return_recorder,
                                write_sample=lambda sample: stream.write(json.dumps(sample) + "\\n"),
                                observe_state=record_audience)
                        result["status"] = "GAME_TELEMETRY_VERIFIED_VISUAL_REVIEW_PENDING"
                        break
'''
    return before + "def terminal_reviewer(" + once(after, marker, branch + marker)


def build_launcher(text, project, receipt, helper_pin):
    old_package = next(line for line in text.splitlines() if line.startswith("PACKAGE = "))
    text = once(text, old_package, f"PACKAGE = Path({project.as_posix()!r})")
    text = once(text, '"E:/MGSV Modding/Private-Trials/sc21crowd-20261120"', repr(CASE))
    for key, value in (("CANDIDATE_SHA", receipt["archiveSHA256"]), ("PROOF_SHA", PROOF), ("MANIFEST_SHA",receipt["manifestSha256"])):
        old = next(line for line in text.splitlines() if line.startswith(key + " = "))
        text = once(text, old, f"{key} = {value!r}")
    start = text.index("    report = get(REPORT, PROOF_SHA)", text.index("def load():"))
    stop = text.index("    base = module(", start)
    text = text[:start] + '    actor_local["check_sources"](PACKAGE, PACKAGE / "core/GameDir")\n' + text[stop:]
    text = once(text, "def load():", import_helper("actor_local", "actor_local_trial.py", helper_pin) + "\n\ndef load():")
    text = once(text, 'manifest["version"] == "1.0.0-scene.21"', 'manifest["version"] == "1.0.0-scene.22"')
    return once(text, '"scope": "command-1-training-spectators-and-muster"', '"scope": "command-1-actor-local-training-and-patrol-return"')


def build(previous, package, into):
    package = package.resolve(strict=True)
    if into.exists():
        raise FileExistsError(into)
    old = json.loads(read_pinned(previous / "HANDOFF-VERIFIED.json", PREVIOUS_REPORT))
    report = json.loads(read_pinned(package / "SCENE-TRIAL-VERIFIED.json", PROOF))
    if old["version"] != PREVIOUS or report["version"] != VERSION:
        raise ValueError("Incorrect scene versions")
    sources = Path(__file__).resolve().parent
    helpers = {name: (sources / name).read_bytes() for name in ("actor_local_trial.py", "patrol_return.py")}
    admission = digest(helpers["actor_local_trial.py"])
    leaf = read_pinned(previous/"Review-Station-Punch.py", old["sharedHelpers"]["Review-Station-Punch.py"])
    actor_punch = build_station_reviewer(leaf.decode("utf-8-sig"), package, report).encode("utf-8")
    observer = build_observer(read_pinned(previous/"Observe-Training.py",PREVIOUS_OBSERVER).decode("utf-8-sig"),
                              report, admission, digest(helpers["patrol_return.py"]), digest(actor_punch))
    launcher = build_launcher(read_pinned(previous/"Trial-Training-Crowd.py", PREVIOUS_LAUNCHER).decode("utf-8-sig"),
                              package, report, admission)
    out = dict(helpers)
    out.update({name: read_pinned(previous / name, sha) for name, sha in old["sharedHelpers"].items()})
    out["Review-Actor-Local-Punch.py"] = actor_punch
    out["Observe-Training.py"] = observer.encode("utf-8")
    out["Trial-Actor-Local-Training.py"] = launcher.encode("utf-8")
    for name, data in out.items():
        if name.endswith(".py"):
            compile(data, name, "exec")
    into.parent.mkdir(parents=True, exist_ok=True)
    directory = into.parent / ("handoff-staging-" + uuid4().hex)
    directory.mkdir()
    for name, data in out.items():
        (directory / name).write_bytes(data)
    manifest = {name: digest(data) for name,data in sorted(out.items())}
    (directory/"HANDOFF-SOURCES.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    directory.rename(into)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("previous", "package", "destination"):
        parser.add_argument(field, type=Path)
    opts=parser.parse_args()
    print(json.dumps(build(opts.previous, opts.package, opts.destination), indent=2))
