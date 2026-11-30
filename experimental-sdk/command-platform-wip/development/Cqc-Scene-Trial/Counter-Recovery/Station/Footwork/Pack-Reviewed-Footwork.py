"""Replace three same-size DD motion bodies by their exact MTAR entries and reopen the private Soldier2 package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def need(condition,reason):
    if not condition:raise ValueError(reason)


def main(parent,toolset,dependencies,qa_file,out):
    qa=json.loads(qa_file.read_bytes())
    need(qa["status"]=="QUALIFIED_PRIVATE_FOOTWORK" and len(qa["changedActions"])==3,"Reviewed physical corrections")
    need(sha(parent)=="22f98ddd51dec7e7c5a18e1fa2986ddf985f3100b9e610916f77aee96c2e4067","Accepted scene.9 Soldier2 package")
    entry=json.loads(parent.read_bytes())
    old_fpk=Path(entry["fpkPath"])
    need(entry["finalEntries"]==1403 and sha(old_fpk)==entry["fpkSha256"],"Exact 1,403-entry parent")
    reader=toolset/"Build-Private-Alias-Package.py"
    need(sha(reader)=="312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b","Existing physical MTAR reader")
    lib=runpy.run_path(str(reader))
    need(sha(toolset/"SOURCES.json")=="10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484","Pinned MGSV tools")
    d=json.loads((toolset/"SOURCES.json").read_bytes())["files"]["pathHashUtility"]
    need(sha(Path(d["path"]))==d["sha256"],"Pinned MGSV motion-name hash")
    code=lib["hash_utility"](Path(d["path"]))
    mount=lib["MOUNT"]
    before_dir=parent.parent/"fv/s_fpk"
    mtar=(before_dir/mount).read_bytes()
    need(hashlib.sha256(mtar).hexdigest()==entry["mtar"]["sha256"],"Previously reopened Soldier_common MTAR")
    archive=old_fpk.read_bytes()
    offset=archive.find(mtar)
    need(offset>=0 and archive.find(mtar,offset+1)<0,"Unique physical MTAR member in the FPK")
    header,rows=lib["parse_mtar_bytes"](mtar)
    mutable=bytearray(mtar)
    changed={}
    for action,case in qa["changedActions"].items():
        name="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_"+action+".gani"
        key=0xfc50000000000000|code(name[:-5])
        row=rows[key]
        need(entry["newMotions"][name]==row["ganiSha256"]==case["oldBodySha256"],"Correct ordinary soldier motion "+name)
        blob=Path(case["bodyPath"]).read_bytes()
        need(len(blob)==row["ganiBytes"] and hashlib.sha256(blob).hexdigest()==case["newBodySha256"],"Corrected physical body "+name)
        lo=row["tracksOffset"]; hi=lo+len(blob)
        mutable[lo:hi]=blob
        changed[key]=dict(name=name,lo=lo,hi=hi,before=row["ganiSha256"],after=case["newBodySha256"])
    end=0
    for z in sorted(changed.values(),key=lambda item:item["lo"]):
        need(z["lo"]>=end and mutable[end:z["lo"]]==mtar[end:z["lo"]],"Every intervening bank byte is identical")
        end=z["hi"]
    need(mutable[end:]==mtar[end:],"Last sidecars and common info")
    new_header,new_rows=lib["parse_mtar_bytes"](mutable)
    need(header==new_header and len(rows)==len(new_rows)==1403 and rows.keys()==new_rows.keys(),"Original MTAR directory")
    for key,old in rows.items():
        expected=dict(old)
        if key in changed:expected["ganiSha256"]=changed[key]["after"]
        need(expected==new_rows[key],"Member or sidecar changed at "+hex(key))
    out.mkdir();temp=out/"temp";temp.mkdir();tools=out/"tools";tools.mkdir()
    material=archive[:offset]+mutable+archive[offset+len(mtar):]
    package=out/"s.fpk";package.write_bytes(material)
    pins=json.loads(dependencies.read_bytes())
    for pinned in pins["files"]:
        source=Path(pinned["path"])
        need(sha(source)==pinned["sha256"],"Archive tool dependency "+source.name)
        shutil.copy2(source,tools/source.name)
    exe=tools/"GzsTool.exe"
    need(sha(exe)=="7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809","Verified archive converter")
    with (out/"reopen.log").open("xb") as log:
        proc=subprocess.run([str(exe),str(package)],cwd=out,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                   env=dict(os.environ,TEMP=str(temp),TMP=str(temp)),timeout=150,creationflags=subprocess.CREATE_NO_WINDOW)
    need(proc.returncode==0,"Reopen corrected FPK")
    expected=lib["tree_files"](before_dir)
    got=lib["tree_files"](out/"s_fpk")
    new_bank_hash=hashlib.sha256(mutable).hexdigest()
    need(len(expected)==len(got)==10 and (out/"s_fpk"/mount).read_bytes()==mutable and
         all(got[k]==z for k,z in expected.items() if k!=mount),"All ten physical Soldier2 members")
    written=package.read_bytes()
    need(written[:offset]==archive[:offset] and written[offset+len(mtar):]==archive[offset+len(mtar):] and
         sha(old_fpk)==entry["fpkSha256"],"Immutable parent and unrelated package bytes")
    report=dict(status="PRIVATE_FOOTWORK_SOLDIER_BANK_VERIFIED",parentFpkSha256=entry["fpkSha256"],
                fpkPath=str(package),fpkBytes=package.stat().st_size,fpkSha256=sha(package),mount=mount,
                mtarSha256=new_bank_hash,verifiedEntries=1403,unchangedMotionBodies=1400,
                unchangedOtherFpkMembers=9,allSidecarsAndOffsetsExact=True,changed=list(changed.values()),
                groundQaSha256=sha(qa_file),installed=False,nativeGameplay=False)
    (out/"FOOTWORK-BANK.PRIVATE.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report["fpkSha256"],report["verifiedEntries"],report["unchangedMotionBodies"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("parent","toolset","dependencies","qa_file","out"):p.add_argument(name,type=Path)
    main(**{key:value.resolve() for key,value in vars(p.parse_args()).items()})
