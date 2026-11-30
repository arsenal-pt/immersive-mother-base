"""Update the existing loopback planner while preserving its working draft and its previous sources."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time
import urllib.request
import uuid


URL = "http://127.0.0.1:8786/"
BASE_SOURCES = {"source/floor-planner.html": "fbc4083bce940ba22ed29dce2fa32104f80b1958174c1a238db4f481dddddef7",
                "source/floor-planner.js": "03f396a214afd70bb7734297f2f46e916cf95be0e2ec63e4d2659aff95fdc24b",
                "source/planner_server.py": "2e2f291cd8799afda5ff191cd1771bf150cc844c86c5a3959ae31a73dd314233"}
OVERLAY = "source/gun-counter-stations.json"
AUTHOR = "Build-Counter-Station-References.py"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def get(route):
    with urllib.request.urlopen(URL + route, timeout=6) as response:
        return response.read()


def atomic(path, data):
    temporary = path.with_name(path.name + "-" + uuid.uuid4().hex + ".new")
    with temporary.open("xb") as stream:
        stream.write(data)
    os.replace(temporary, path)


def launch(packet, journal):
    start = packet / "Start-Workspace.ps1"
    previous = (packet / "CURRENT-RUN.txt").read_bytes()
    tag = uuid.uuid4().hex
    with (journal / (tag + "-startup.json")).open("xb") as out, (journal / (tag + "-startup.log")).open("xb") as err:
        # The server can outlive the PowerShell launcher. Its inherited handles must be local files.
        child = subprocess.Popen(["pwsh", "-NoProfile", "-File", str(start)], cwd=packet, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + 50
        while time.monotonic() < deadline:
            pointer = (packet / "CURRENT-RUN.txt").read_bytes()
            if pointer != previous:
                current = Path(pointer.decode("utf-8-sig").strip())
                if current.parent != packet / "runtime":
                    raise ValueError("The new planner run points outside the existing service")
                if (current / "READY.json").is_file() and not (current / "CLOSED.json").exists():
                    owner = json.loads((current / "LAUNCH.json").read_bytes())
                    if Path(owner["runRoot"]) != current or owner["port"] != 8786:
                        raise ValueError("The planner restarted with a different configuration")
                    return current
            if child.poll() not in (None, 0):
                raise RuntimeError("Planner launcher failed. See " + str(journal / (tag + "-startup.log")))
            time.sleep(.2)
    raise TimeoutError("The existing planner launcher did not publish a ready run")


def deploy(packet, work, qa_file, draft):
    verified = json.loads(qa_file.read_bytes())
    if not (verified["marks"] == 12 and verified["routeWalks"] == verified["roundTwoMarks"] == 4
            and verified["rigidEditMarks"] == 6 and verified["undoRedoReload"] and verified["otherDrillsVerified"] == 2):
        raise ValueError("The editor checks are incomplete")
    preview = qa_file.parent / "source"
    paths = [*BASE_SOURCES, OVERLAY, AUTHOR]
    manifest_path = packet / "SOURCE-ALLOWLIST.json"
    before = {key: (packet / key).read_bytes() if (packet / key).is_file() else None for key in paths}
    after = {key: (work / key).read_bytes() for key in paths}
    for name, digest in BASE_SOURCES.items():
        if before[name] is None or sha(before[name]) != digest:
            raise ValueError("Planner source changed since staging " + name)
    if before[OVERLAY] is not None or before[AUTHOR] is not None:
        raise ValueError("A counter overlay already exists")
    for name in [*BASE_SOURCES, OVERLAY]:
        if after[name] != (preview / Path(name).name).read_bytes():
            raise ValueError("The proposed source differs from the tested UI " + name)
    if get("") != before["source/floor-planner.html"] or get("floor-planner.js") != before["source/floor-planner.js"]:
        raise ValueError("The browser is using a different planner")
    baseline = json.loads(get("planner-references"))
    old_manifest = manifest_path.read_bytes()
    manifest = json.loads(old_manifest)
    items = {row["path"]: row for row in manifest["files"]}
    for name, entry in items.items():
        content = (packet / name).read_bytes()
        if len(content) != entry["bytes"] or sha(content) != entry["sha256"]:
            raise ValueError("Planner source differs before restart " + name)
    for name, data in after.items():
        if name not in items:
            items[name] = {"path": name}
            manifest["files"].append(items[name])
        items[name].update(bytes=len(data), sha256=sha(data))
    manifest_name = manifest_path.name
    before[manifest_name] = old_manifest
    after[manifest_name] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    journal = work / ("deployment-" + uuid.uuid4().hex)
    journal.mkdir()
    for name, contents in before.items():
        if contents is not None:
            backup = journal / "previous" / name
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(contents)
    old = Path((packet / "CURRENT-RUN.txt").read_text().strip())
    old_owner = json.loads((old / "LAUNCH.json").read_bytes())
    if Path(old_owner["stateRoot"]) != draft.parent or old.parent != packet / "runtime":
        raise ValueError("The planner is using a different draft")
    stop = runpy.run_path(str(packet.parent / "imb-standing-punch-planner-20261120/Apply-Standing-Planner.py"))["stop"]
    stop(old)
    saved_draft = draft.read_bytes()
    new = None
    changed = []
    try:
        for name, data in after.items():
            target = packet / name
            current = target.read_bytes() if target.is_file() else None
            if current != before[name]:
                raise ValueError("A source changed during the planner update " + name)
            atomic(target, data)
            changed.append(name)
        new = launch(packet, journal)
        body = json.loads(get("planner-references"))
        additions = [row for row in body["features"] if row.get("trainingDrill") == "gun-counter"]
        previous_features = [row for row in body["features"] if row.get("trainingDrill") != "gun-counter"]
        if (previous_features != baseline["features"] or len(additions) != 12 or len(body["walkIns"]) != len(baseline["walkIns"]) + 4
                or get("") != after["source/floor-planner.html"] or get("floor-planner.js") != after["source/floor-planner.js"]):
            raise RuntimeError("The serving planner did not expose the tested references")
        current_draft = json.loads(get("planner-draft"))
        result = {"url": URL + "#gun-counter", "oldRun": str(old), "newRun": str(new), "beforeFeatures": len(previous_features),
                  "counterMarks": len(additions), "counterWalkIns": 4, "beforeDraftSha256": sha(saved_draft),
                  "afterDraftSha256": sha(draft.read_bytes()), "draftRevision": current_draft["revision"],
                  "qa": str(qa_file), "fileHashes": {k: sha(v) for k, v in after.items()},
                  "previousSources": str(journal / "previous"), "installedInGame": False,
                  "atUtc": datetime.now(timezone.utc).isoformat()}
        (journal / "DEPLOYED.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
    except Exception:
        # Restore only files written by this invocation. A separately started owner keeps control.
        current = Path((packet / "CURRENT-RUN.txt").read_text().strip())
        if new and current == new:
            stop(new)
        elif current != old:
            raise RuntimeError("A later planner owner appeared. Prior sources are in " + str(journal))
        for name in reversed(changed):
            target = packet / name
            if target.read_bytes() != after[name]:
                raise RuntimeError("A concurrently edited source is preserved at " + str(target))
            if before[name] is None:
                target.unlink()
            else:
                atomic(target, before[name])
        launch(packet, journal)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "work", "qa_file", "draft"):
        parser.add_argument(name, type=Path)
    deploy(**vars(parser.parse_args()))
