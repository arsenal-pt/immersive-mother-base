"""Exercise the actual installer against private copies of the three owned scene.25 sources."""
import argparse
from pathlib import Path
import hashlib
import json
import runpy
import tempfile

def run(work, game, launcher, shell, previous_menu):
    assert hashlib.sha256(previous_menu.read_bytes()).hexdigest()=="e7d807a18f87d4f8bbcfd87e54a655abce51df1649fd5ba61987ad9c35845595"
    change=runpy.run_path(str(work/"Install-Immersive-Menu.py"))["change"]
    manifest=json.loads((work/"Drill-Movement.json").read_bytes())
    menu=work/"ImbActivities.lua"
    with tempfile.TemporaryDirectory(dir=work) as folder:
        root=Path(folder).resolve()
        assert root.parent==work.resolve()
        for rel in list(manifest)+["mod/modules/ImbActivities.lua","mod/modules/InfMenuDefs.lua",
                                  "mod/modules/NpcLife.lua","mod/modules/NpcTraining.lua"]:
            path=root/rel;path.parent.mkdir(parents=True,exist_ok=True)
            if rel in manifest:
                source=game/rel
                raw=source.read_bytes()
                assert hashlib.sha256(raw).hexdigest()==manifest[rel]["before"]
            elif rel.endswith("ImbActivities.lua"):
                raw=previous_menu.read_bytes()
            else:
                raw=b"-- fixture dependency\n"
            path.write_bytes(raw)
        original={rel:(root/rel).read_bytes() for rel in manifest}
        installed=change(root,menu,"install",launcher,shell,True)
        assert all(hashlib.sha256((root/rel).read_bytes()).hexdigest()==pin["after"] for rel,pin in manifest.items())
        assert (root/"mod/modules/ImbActivities.lua").read_bytes()==menu.read_bytes()
        config=json.loads((root/"mod/imb-planner/planner.json").read_bytes())
        assert Path(config["launcher"])==launcher and Path(config["powerShell"])==shell
        assert change(root,menu,"install",launcher,shell,True)=="Already installed"
        transaction=next((root/"mod/imb-menu-backups").glob("*/transaction.json")).parent
        rollback=runpy.run_path(str(work/"Install-Immersive-Menu.py"))["rollback"]
        rollback(root,transaction);rollback(root,transaction)
        assert (root/"mod/modules/ImbActivities.lua").read_bytes()==previous_menu.read_bytes()
        assert not (root/"mod/imb-planner/planner.json").exists() and not (root/"mod/imb-planner/Open-FloorPlanner.ps1").exists()
        assert all((root/rel).read_bytes()==raw for rel,raw in original.items())
        change(root,menu,"install",launcher,shell,True)
        rel="mod/modules/NpcSoldiers.lua";installed_provider=(root/rel).read_bytes()
        (root/rel).write_bytes(b"-- independent edit\n")
        try:
            change(root,menu,"remove",movement=True)
        except ValueError:
            pass
        else:
            raise AssertionError("removed another author's edits")
        assert (root/rel).read_bytes()==b"-- independent edit\n" and (root/"mod/modules/ImbActivities.lua").is_file()
        (root/rel).write_bytes(installed_provider)
        change(root,menu,"remove",movement=True)
        assert all((root/rel).read_bytes()==raw for rel,raw in original.items())
        assert not (root/"mod/modules/ImbActivities.lua").exists()
        assert not (root/"mod/imb-planner/Open-FloorPlanner.ps1").exists()
        return {"rollback":True,"install":True,"repeat":True,"foreignEditPreserved":True,"restoredMovementFiles":len(original)}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("game","launcher","shell"): parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument("--previous-menu",required=True,type=Path,help="Saved startup-fixed scene.25 menu before upgrading")
    args=parser.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parent,args.game,args.launcher,args.shell,args.previous_menu)))
