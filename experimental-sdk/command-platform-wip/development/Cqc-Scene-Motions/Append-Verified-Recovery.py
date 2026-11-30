"""Append one verified recovery to the private four-motion Soldier2 package."""
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import struct
import sys
import xml.etree.ElementTree as ET

def need(condition, description):
    if not condition:
        raise ValueError(description)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    return sha(path.read_bytes())

def build(job, target):
    config = json.loads(job.read_bytes())
    prior_archive = Path(config["inputFpk"])
    recovery = Path(config["recovery"])
    source = Path(config["canarySources"])
    provenance = Path(config["recoveryReceipt"])
    verified = json.loads(provenance.read_bytes())
    need(verified["emittedRecovery"] and verified["fallTerminalToFirstRecovery"] == {"channels":56,"joinRotation":0,"joinVector":0}, "packed join proof")
    info = verified["roles"]["recovery"]
    need(info["frames"] == 662 and info["bytes"] == 246768 and file_sha(recovery) == info["sha256"] == "646d2e7954690fa86cb4626b108c616e1ec8155199494db28fea38e311c15571", "pinned recovery payload")
    need(file_sha(prior_archive) == config["inputFpkSha256"], "four-motion FPK changed")
    need(file_sha(source/"Build-Private-Alias-Package.py") == "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b", "pinned packaging tool")
    manifest_bytes = (source/"SOURCES.json").read_bytes()
    need(sha(manifest_bytes) == "10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484", "pinned packaging manifest")
    manifest = json.loads(manifest_bytes)
    spec = importlib.util.spec_from_file_location("stock_package_tools", source/"Build-Private-Alias-Package.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    hash_tool = manifest["files"]["pathHashUtility"]
    need(b.sha(hash_tool["path"]) == hash_tool["sha256"], "path hashing implementation")
    hash_path = b.hash_utility(Path(hash_tool["path"]))
    new_path = "/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_rise.gani"
    old_names = config["retainedNamedBodies"]
    names = dict(old_names)
    names[new_path] = info["sha256"]
    need(len(old_names) == 5 and len(names) == 6, "old throw, four imported roles and one recovery")
    codes = {name:0xfc50000000000000 | hash_path(name[:-5]) for name in names}
    need(len(set(codes.values())) == len(codes), "distinct motion names")
    target.mkdir(exist_ok=False)
    runner = b.Runner(target)
    result = dict(inputFpk=str(prior_archive),inputFpkSha256=config["inputFpkSha256"],inputMtarSha256=config["inputMtarSha256"],
                  recoveryReceiptSha256=file_sha(provenance),nativeInstalled=False)
    try:
        b.resource_sample(start=True)
        bins = b.copy_tools(manifest,target)
        dictionary = bins["mtar"].parent/"mtar_dictionary.txt"
        with dictionary.open("ab") as wr:
            wr.write(b"\n")
            for name in names:
                b.safe_virtual(name[:-5])
                wr.write(name[:-5].encode("ascii")+b"\n")
        for folder in ["f","m","mv","fv"]:
            (target/folder).mkdir()
        fpk = target/"f/s.fpk"
        shutil.copy2(prior_archive,fpk)
        runner.run(bins["gzs"],fpk,"01-open-previous-fpk")
        tree = target/"f/s_fpk"
        modules = b.tree_files(tree)
        need(len(modules)==10 and modules[b.MOUNT]["sha256"] == config["inputMtarSha256"], "mounted four-motion MTAR")
        mtar = target/"m/m.mtar"
        shutil.copy2(tree/b.MOUNT,mtar)
        head, rows = b.read_mtar(mtar)
        need(len(rows)==1357 and (head["trackCount"],head["segmentCount"])==(18,56), "original motion inventory")
        for name, expected in old_names.items():
            need(rows[codes[name]]["ganiSha256"]==expected, "original named body " + name)
        new_code = codes[new_path]
        need(all((code & b.LOW52)!=(new_code & b.LOW52) for code in rows), "new recovery name collision")
        runner.run(bins["mtar"],mtar,"02-open-prior-motion-members")
        motion_tree = target/"m/m_mtar"
        prior_payloads = b.canonical_inventory(b.tree_files(motion_tree),hash_path)
        new_file = motion_tree/new_path.lstrip("/")
        need(len(str(new_file))<248 and not new_file.exists(), "fresh named output")
        new_file.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(recovery,new_file)
        xml_path = target/"m/m.mtar.xml"
        doc = ET.parse(xml_path)
        entries = doc.getroot().find("Entries")
        need(entries is not None and len(entries)==len(rows) and all(e.tag=="Gani" for e in entries), "manifest entries")
        ET.SubElement(entries,"Gani",{"FilePath":new_path[:-5]})
        ET.register_namespace("xsi","http://www.w3.org/2001/XMLSchema-instance")
        ET.indent(doc.getroot())
        doc.write(xml_path,encoding="utf-8",xml_declaration=True)
        runner.run(bins["mtar"],xml_path,"03-pack-extended-member")
        new_head,new_rows=b.read_mtar(mtar)
        need(set(new_rows)==set(rows)|{new_code}, "single additional motion")
        for key in head:
            if key not in ("fileCount","commonInfoOffset"):
                need(head[key]==new_head[key], "shared header "+key)
        old_fields=("tracksSize16","motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16","padding0","padding1","ganiSha256","ganiBytes")
        for code,old in rows.items():
            n = new_rows[code]
            need(all(n[k]==old[k] for k in old_fields) and bool(n["eventsOffset"])==bool(old["eventsOffset"]), "old motion or sidecar header changed")
        rec = new_rows[new_code]
        need(rec["ganiSha256"]==info["sha256"] and rec["ganiBytes"]==info["bytes"],"recovery body in rebuilt MTAR")
        need(all(rec[k]==0 for k in ("motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16","eventsOffset")),"new recovery sidecar descriptors")
        view=target/"mv/m.mtar"
        shutil.copy2(mtar,view)
        runner.run(bins["mtar"],view,"04-verify-all-motion-payloads")
        reopened=b.tree_files(target/"mv/m_mtar")
        canonical=b.canonical_inventory(reopened,hash_path)
        key=format(new_code & b.LOW52,"013x")+".gani"
        need(key not in prior_payloads,"distinct canonical member")
        need(canonical=={**prior_payloads,key:{"bytes":info["bytes"],"sha256":info["sha256"]}},"all original assets and sidecars")
        for fullname,expected in names.items():
            need(reopened.get(fullname.lstrip("/"),{}).get("sha256")==expected, "named motion reopen: "+fullname)
        shutil.copy2(mtar,tree/b.MOUNT)
        runner.run(bins["gzs"],target/"f/s.fpk.xml","05-pack-five-motion-fpk")
        final=target/"fv/s.fpk"
        shutil.copy2(fpk,final)
        runner.run(bins["gzs"],final,"06-reopen-final-fpk")
        mtar_info={"bytes":mtar.stat().st_size,"sha256":file_sha(mtar)}
        need(b.tree_files(target/"fv/s_fpk")=={**modules,b.MOUNT:mtar_info},"all other FPK members")
        need(file_sha(prior_archive)==config["inputFpkSha256"] and file_sha(recovery)==info["sha256"],"input immutability")
        result.update(status="VERIFIED_FIVE_SCENE_MOTIONS_AND_LEGACY_THROW",fpkPath=str(fpk),fpkSha256=file_sha(fpk),fpkBytes=fpk.stat().st_size,
                      mtarPath=str(mtar),mtar=mtar_info,priorEntries=len(rows),finalEntries=len(new_rows),unrelatedFpkMembers=9,
                      reopenedByName={name:{"key":hex(codes[name]),"sha256":value} for name,value in names.items()},
                      priorBodyAndSidecarInventoryExact=True,sourceBodiesOnly=True)
    except Exception as exc:
        result.update(status="HELD",errorType=type(exc).__name__,error=str(exc))
        raise
    finally:
        result["converterCalls"]=runner.calls
        (target/"FIVE-MOTION-PACKAGE.PRIVATE.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    return result

if __name__=="__main__":
    output=build(Path(sys.argv[1]),Path(sys.argv[2]))
    print(output["status"],output["finalEntries"],output["fpkSha256"],output["mtar"]["sha256"])
