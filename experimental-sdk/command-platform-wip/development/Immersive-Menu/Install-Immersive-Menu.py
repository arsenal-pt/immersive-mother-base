"""Install the local Immersive Mother Base menu and, optionally, its scene.25 movement update."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import uuid

MENU = "mod/modules/ImbActivities.lua"
LAUNCHER = "mod/imb-planner/Open-FloorPlanner.ps1"
CONFIG = "mod/imb-planner/planner.json"
OLD_MENUS = {
    "2fbdc9baf03898e472c3ffad9262208cf8479bcf760183d747e1319a5e71cdb6",
    "e7d807a18f87d4f8bbcfd87e54a655abce51df1649fd5ba61987ad9c35845595",
}

def checksum(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    return checksum(path.read_bytes())

def original(path):
    if path.is_symlink():
        raise ValueError("Refusing a linked destination: " + str(path))
    return path.read_bytes() if path.exists() else None

def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("imb-" + uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("xb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

@contextmanager
def installer_lock(root):
    import msvcrt
    root.mkdir(parents=True, exist_ok=True)
    with (root / "installer.lock").open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

def previous_bytes(backups, rel, wanted):
    for directory in sorted(backups.iterdir(), reverse=True):
        candidate = directory / rel
        if candidate.is_file() and digest(candidate) == wanted:
            return candidate.read_bytes()
    raise ValueError("Original backup missing for " + rel)

def movement_changes(game, source, backups, remove):
    manifest = json.loads((source / "Drill-Movement.json").read_bytes())
    expected = {"mod/modules/NpcSoldiers.lua", "mod/nlab/CqcDrillSession.lua", "mod/nlab/NativeCqcTraining.lua", "mod/nlab/CqcRosterPolicy.lua"}
    if set(manifest) != expected:
        raise ValueError("Unrecognised movement package")
    changes = {}
    line_endings = {}
    with tempfile.TemporaryDirectory(prefix="imb-drills-") as temp:
        stage = Path(temp).resolve()
        if stage.parent != Path(tempfile.gettempdir()).resolve():
            raise ValueError("Unexpected staging directory")
        for rel,pin in manifest.items():
            current = original(game / rel)
            if current is None or checksum(current) not in (pin["before"], pin["after"]):
                raise ValueError("Movement update requires the matching scene.25 file: " + rel)
            if checksum(current) == pin["before"]:
                clean = current
            else:
                clean = previous_bytes(backups, rel, pin["before"])
            path = stage / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            line_endings[rel] = b"\r\n" if clean.count(b"\r\n")>clean.count(b"\n")/2 else b"\n"
            path.write_bytes(clean.replace(b"\r\n",b"\n"))
            changes[rel] = clean
        if not remove:
            subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "apply.whitespace=nowarn", "apply", "--no-index",
                            str((source / "Drill-Movement.patch").resolve())], cwd=stage, check=True)
            for rel,pin in manifest.items():
                after = (stage / rel).read_bytes().replace(b"\r\n",b"\n").replace(b"\n",line_endings[rel])
                if checksum(after) != pin["after"]:
                    raise ValueError("Staged movement file differed: " + rel)
                changes[rel] = after
    return changes

def change(game, source, action, planner=None, power_shell=None, movement=False):
    if action not in ("install", "remove"):
        raise ValueError(action)
    game,source = game.resolve(),source.resolve()
    for name in ("InfMenuDefs.lua","NpcLife.lua","NpcTraining.lua"):
        if not (game / "mod/modules" / name).is_file():
            raise ValueError("Missing required module: " + name)
    backups = game / "mod/imb-menu-backups"
    with installer_lock(backups):
        remove = action == "remove"
        menu = source.read_bytes()
        live = original(game / MENU)
        if live is not None and checksum(live) not in OLD_MENUS | {checksum(menu)}:
            raise ValueError("The installed menu has unrecognised edits")
        changes = {MENU: None if remove else menu}
        helper = source.with_name("Open-FloorPlanner.ps1")
        if helper.exists():
            local = original(game / LAUNCHER)
            if local is not None and local != helper.read_bytes():
                raise ValueError("The local planner helper has unrecognised edits")
            changes[LAUNCHER] = None if remove else helper.read_bytes()
        if planner and not remove:
            planner = planner.resolve(strict=True)
            shell_path = power_shell or shutil.which("pwsh.exe")
            if planner.name.lower()!="start-workspace.ps1" or not shell_path:
                raise ValueError("Register the workspace Start-Workspace.ps1 and PowerShell 7")
            shell = Path(shell_path).resolve(strict=True)
            if shell.name.lower()!="pwsh.exe":
                raise ValueError("Expected pwsh.exe")
            config = {"launcher":str(planner), "sha256":digest(planner), "powerShell":str(shell)}
            changes[CONFIG] = (json.dumps(config, indent=2)+"\n").encode()
        if movement:
            changes.update(movement_changes(game, source.parent, backups, remove))
        before = {rel: original(game / rel) for rel in changes}
        changed = [rel for rel,data in changes.items() if before[rel] != data]
        if not changed:
            return "Already " + ("removed" if remove else "installed")
        backup = backups / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:8])
        backup.mkdir()
        for rel in changed:
            if before[rel] is not None:
                saved = backup / rel
                saved.parent.mkdir(parents=True,exist_ok=True)
                saved.write_bytes(before[rel])
                if saved.read_bytes()!=before[rel]: raise OSError("Backup failed: " + rel)
        receipt={rel:{"before":checksum(before[rel]) if before[rel] is not None else None,
                      "after":checksum(changes[rel]) if changes[rel] is not None else None}
                 for rel in changed}
        (backup/"transaction.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        done=[]
        try:
            for rel in changed:
                path=game/rel
                if original(path)!=before[rel]:
                    raise OSError("Destination changed during install: "+rel)
                if changes[rel] is None:
                    path.unlink()
                else:
                    replace(path,changes[rel])
                done.append(rel)
                if original(path)!=changes[rel]:
                    raise OSError("Verification failed: "+rel)
        except BaseException:
            for rel in reversed(done):
                path=game/rel
                if original(path)==changes[rel]:
                    if before[rel] is None: path.unlink()
                    else: replace(path,before[rel])
            raise
        return "Verified " + str(len(done)) + " file changes. Backup: " + str(backup)

def rollback(game, backup):
    game=game.resolve()
    backups=game/"mod/imb-menu-backups"
    backup=backup.resolve(strict=True)
    if backup.parent!=backups.resolve(strict=True):
        raise ValueError("Choose one transaction in this game's imb-menu-backups folder")
    allowed={MENU,LAUNCHER,CONFIG,"mod/nlab/NativeCqcTraining.lua","mod/nlab/CqcDrillSession.lua",
             "mod/modules/NpcSoldiers.lua","mod/nlab/CqcRosterPolicy.lua"}
    with installer_lock(backups):
        receipt=json.loads((backup/"transaction.json").read_bytes())
        if not receipt or not set(receipt)<=allowed:
            raise ValueError("Unknown backup destinations")
        restored={}
        for rel,pin in receipt.items():
            current=original(game/rel)
            actual=checksum(current) if current is not None else None
            if actual not in (pin["before"],pin["after"]):
                raise ValueError("Destination changed since this transaction: "+rel)
            data=original(backup/rel)
            if (checksum(data) if data is not None else None)!=pin["before"]:
                raise ValueError("Backup checksum mismatch: "+rel)
            restored[rel]=(current,data)
        for rel,(current,data) in restored.items():
            path=game/rel
            if current==data: continue
            if original(path)!=current: raise OSError("Destination changed: "+rel)
            if data is None: path.unlink()
            else: replace(path,data)
            if original(path)!=data: raise OSError("Restore verification failed: "+rel)
    return "Restored " + str(backup)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("install","remove","rollback"))
    parser.add_argument("game",type=Path,help="Directory containing mgsvtpp.exe")
    parser.add_argument("--planner",type=Path,help="Existing local planner's Start-Workspace.ps1")
    parser.add_argument("--planner-shell",type=Path,help="PowerShell 7 executable used by the registered workspace")
    parser.add_argument("--with-movement",action="store_true",help="Apply or restore the scene.25 movement update")
    parser.add_argument("--backup",type=Path,help="Exact transaction directory printed by install")
    args=parser.parse_args()
    if args.action=="rollback":
        if not args.backup: parser.error("rollback requires --backup")
        print(rollback(args.game,args.backup))
        raise SystemExit(0)
    print(change(args.game,Path(__file__).with_name("ImbActivities.lua"),args.action,
                 args.planner,args.planner_shell,args.with_movement))
