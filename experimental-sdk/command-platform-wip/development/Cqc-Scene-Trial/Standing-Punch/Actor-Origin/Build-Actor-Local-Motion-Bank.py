"""Replace one authored fixed-size motion in a private copy and reopen its two actual containers."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, digest):
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError(f"Input changed: {path.name}")
    return data


def one_range(parent, member):
    start = parent.find(member)
    if start < 0 or parent.find(member, start+1) >= 0:
        raise ValueError("Cannot identify a unique fixed-size physical member")
    return start


def main(evidence, output, candidate, candidate_sha):
    source_dir = evidence / "motherbase-training-repair-20261026/neutral-alias-r2/private-package-sc2-source"
    module_path = source_dir / "Build-Private-Alias-Package.py"
    read(module_path, "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b")
    tools = json.loads(read(source_dir/"SOURCES.json","10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484"))
    spec = importlib.util.spec_from_file_location("stock_motion_bank", module_path)
    bank = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bank)
    bank.WORK = output
    parent_case = evidence / "imbarms17/b"
    parent_fpk = read(parent_case/"fv/s.fpk","e7bfd534818efda5476ec55e254069d7cb1e2c9cac0e2f66099878fae4534f8d")
    parent_mtar = read(parent_case/"fv/s_fpk"/bank.MOUNT,"56361e13d1419ae502d7654f9bb14e7db6062c91dcc37adeca289b9f40068746")
    seam_path = evidence/"imb-punch-command-seams-20261119/PUNCH-COMMAND-SEAMS.PRIVATE.json"
    physical = json.loads(seam_path.read_bytes())["physicalBodies"]
    if set(physical) != {"drill_lead","drill_partner","hold_punch","hold_recoil"}:
        raise ValueError("Unexpected standing-drill registrations")
    old = read(Path(physical["drill_partner"]["path"]),"18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4")
    body = read(candidate,candidate_sha)
    if len(body)!=len(old) or body==old:
        raise ValueError("Expected a new fixed-size body")
    header, entries = bank.parse_mtar_bytes(parent_mtar)
    rows = [row for row in entries.values() if row["ganiSha256"]==sha(old)]
    if len(entries)!=1411 or len(rows)!=1:
        raise ValueError("Cannot identify the registered receiver")
    row = rows[0]
    offset = row["tracksOffset"]
    if row["ganiBytes"]!=len(old) or parent_mtar[offset:offset+len(old)]!=old:
        raise ValueError("The motion table and the physical receiver disagree")
    new_mtar = parent_mtar[:offset]+body+parent_mtar[offset+len(old):]
    parsed, updated = bank.parse_mtar_bytes(new_mtar)
    expected = dict(entries)
    expected[row["path"]] = dict(row,ganiSha256=candidate_sha)
    if header!=parsed or list(entries)!=list(updated) or expected!=updated:
        raise ValueError("An unrelated track or registration changed")
    mount = one_range(parent_fpk,parent_mtar)
    new_fpk = parent_fpk[:mount]+new_mtar+parent_fpk[mount+len(parent_mtar):]
    absolute = mount+offset
    if new_fpk[:absolute]!=parent_fpk[:absolute] or new_fpk[absolute+len(old):]!=parent_fpk[absolute+len(old):]:
        raise ValueError("Unexpected bytes changed outside the standing receiver")
    if output.exists():
        raise FileExistsError(output)
    bank.resource_sample(start=True)
    output.mkdir(parents=True)
    (output/"f").mkdir()
    (output/"m").mkdir()
    executables=bank.copy_tools(tools,output)
    dictionary=read(parent_case/"tools/mtar/mtar_dictionary.txt","ed4bc1b1fdff1e5d9c6e53d1bac5c98570fa70238d68669dd4165cfcd6a2d061")
    (executables["mtar"].parent/"mtar_dictionary.txt").write_bytes(dictionary)
    fpk=output/"f/s.fpk"
    fpk.write_bytes(new_fpk)
    runner=bank.Runner(output)
    runner.run(executables["gzs"],fpk,"01-reopen-actor-local-fpk")
    original_tree=parent_case/"fv/s_fpk"
    unpacked=output/"f/s_fpk"
    before_names={p.relative_to(original_tree).as_posix() for p in original_tree.rglob("*") if p.is_file()}
    after_names={p.relative_to(unpacked).as_posix() for p in unpacked.rglob("*") if p.is_file()}
    if len(after_names)!=10 or after_names!=before_names:
        raise ValueError("An FPK member changed")
    for name in after_names:
        expected_bytes = new_mtar if name==bank.MOUNT else (original_tree/name).read_bytes()
        if (unpacked/name).read_bytes()!=expected_bytes:
            raise ValueError("Unexpected FPK member contents: "+name)
    mtar=output/"m/t.mtar"
    shutil.copyfile(unpacked/bank.MOUNT,mtar)
    runner.run(executables["mtar"],mtar,"02-reopen-actor-local-mtar")
    verified={}
    for role,item in physical.items():
        original=Path(item["path"])
        relative=original.relative_to(parent_case/"mv/m_mtar")
        extracted=output/"m/t_mtar"/relative
        before=read(original,item["sha256"])
        after=read(extracted,candidate_sha if role=="drill_partner" else item["sha256"])
        if (role=="drill_partner" and after!=body) or (role!="drill_partner" and before!=after):
            raise ValueError("Reopened an unexpected body: "+role)
        verified[role]={"virtualPath":"/"+relative.as_posix(),
                        "beforePath":str(original),"afterPath":str(extracted),
                        "beforeSha":sha(before),"afterSha":sha(after),"intervals":item["frames"]}
    report={"physicallyReopened":True,"sourceFPK":sha(parent_fpk),"sourceMTAR":sha(parent_mtar),
            "candidateFPK":{"path":str(fpk),"sha256":sha(new_fpk),"bytes":len(new_fpk)},
            "candidateMTAR":{"path":str(mtar),"sha256":sha(new_mtar),"bytes":len(new_mtar)},
            "registeredMotions":len(entries),"unchangedMotions":len(entries)-1,
            "originalRegistrationOrderAndOffsetsPreserved":True,"physicalFpkMembers":len(after_names),
            "changedFpkRange":[absolute,absolute+len(old)],"physicalRoles":verified,
            "converterCalls":runner.calls,"baseSeamReadback":sha(seam_path.read_bytes()),
            "installed":False,"nativeGameplay":False}
    with (output/"BANK-REOPENED.PRIVATE.json").open("x",encoding="utf-8")as out:
        json.dump(report,out,indent=2);out.write("\n")
    print("Reopened 10 FPK members and 1,411 motions with one receiver change",sha(new_fpk))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence",type=Path);parser.add_argument("output",type=Path)
    parser.add_argument("candidate",type=Path);parser.add_argument("candidate_sha256")
    args=parser.parse_args()
    sys.dont_write_bytecode=True
    main(args.evidence,args.output,args.candidate,args.candidate_sha256)
