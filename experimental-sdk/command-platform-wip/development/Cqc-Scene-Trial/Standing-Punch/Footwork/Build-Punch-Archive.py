"""Build and independently reopen a private MGSV archive with the corrected standing-punch pair."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def need(ok, message):
    if not ok:raise ValueError(message)


def physical_manifest(archive, contents):
    root=ET.parse(str(archive)+".xml").getroot()
    entries=root.find("Entries")
    if entries is None:raise ValueError("Missing game archive entry list")
    rows=[]
    for item in entries:
        name=item.attrib["FilePath"].replace(chr(92),"/").lstrip("/")
        rows.append((name,tuple(sorted((k,v) for k,v in item.attrib.items() if k!="FilePath"))))
    need(len(rows)==len(contents)==1989 and len({k for k,v in rows})==1989 and {k for k,v in rows}==set(contents),
         "All 1,989 physical entries have a unique manifest assignment")
    return root.tag,tuple(sorted(root.attrib.items())),rows


def main(parent_receipt, bank_receipt, qa_file, previous_builder, case):
    trials=Path("E:/MGSV Modding/Private-Trials").resolve()
    need(case.parent.resolve()==trials and not case.exists(), "Use an unused private E-drive trial directory")
    reserve=runpy.run_path(str(previous_builder))["check_runtime"]
    admission=reserve(case, True)
    start=time.monotonic()
    total=0
    def sha(p):
        nonlocal total
        h=hashlib.sha256()
        with p.open("rb") as f:
            for chunk in iter(lambda:f.read(2*1024**2),b""):
                total+=len(chunk)
                need(total<12*1024**3 and time.monotonic()-start<900,"Private archive read/time limit")
                h.update(chunk)
        return h.hexdigest()
    def inventory(folder):
        files=[p for p in folder.rglob("*") if p.is_file()]
        need(len(files)==1989 and sum(p.stat().st_size for p in files)<2*1024**3,"Expected unpacked archive size")
        return {p.relative_to(folder).as_posix():(p.stat().st_size,sha(p)) for p in files}
    need(sha(parent_receipt)=="46457faad0854ee62da9fb464c88b117e877849d99d61cdf4eea7fb7d824987c","Accepted scene.10 archive receipt")
    before=json.loads(parent_receipt.read_bytes())
    parent=Path(before["candidate"])
    need(parent.resolve()==(trials/"scfoot10-20261119/pack/00.dat").resolve() and
         sha(parent)==before["candidateSHA256"]=="a0e65cb433aadb7715e819b5ff598cd6ff8231a386d0d57127b1fa85db4b7b8e" and
         before["manifestFlagsPreserved"] and before["allMemberOrdinalsExact"],"Physical scene.10 game archive")
    bank=json.loads(bank_receipt.read_bytes())
    need(bank["status"]=="PRIVATE_PUNCH_SOLDIER_BANK_VERIFIED" and bank["pairedQaSha256"]==sha(qa_file) and
         bank["unchangedMotionBodies"]==1401 and len(bank["retainedGroundedCounter"])==3 and
         bank["allSidecarsAndOffsetsExact"],"Two reviewed standing-punch bodies in the cumulative Soldier2 bank")
    package=Path(bank["fpkPath"])
    need(bank["parentFpkSha256"]==before["inputFpkSha256"] and sha(package)==bank["fpkSha256"] and
         package.stat().st_size==bank["fpkBytes"],"Physical corrected FPK")
    deps=Path(bank["archiveToolManifest"])
    need(sha(deps)==bank["archiveToolManifestSha256"]=="7e912c81c422e85cf7c3ebe1dd6e6854c2060bde00fcfbc4b54a614a70ef1d56","Original tool manifest")
    tools=json.loads(deps.read_bytes())["files"]
    case.mkdir()
    pack=case/"pack";verify=case/"verify";private_tools=case/"tools";temp=case/"temp"
    for d in (pack,verify,private_tools,temp):d.mkdir()
    for row in tools:
        source=Path(row["path"])
        need(sha(source)==row["sha256"],"Archive tool "+source.name)
        shutil.copy2(source,private_tools/source.name)
    gzs=private_tools/"GzsTool.exe"
    need(sha(gzs)=="7c36a2b8bae42cea573dd38aa922c9215f1e19f90f08fa943afb6d49af87d809","Physical GZS binary")
    env=dict(os.environ,TEMP=str(temp),TMP=str(temp))
    def convert(path,label):
        reserve(case)
        began=time.monotonic()
        with (case/(label+".log")).open("xb") as log:
            with subprocess.Popen([str(gzs),str(path)],cwd=path.parent,env=env,stdin=subprocess.DEVNULL,
                       stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW) as child:
                try:
                    while child.poll() is None:
                        need(time.monotonic()-began<300 and time.monotonic()-start<900,"Converter time limit")
                        reserve(case)
                        try:child.wait(timeout=2)
                        except subprocess.TimeoutExpired:pass
                except BaseException:
                    if child.poll() is None:child.terminate()
                    child.wait(timeout=10)
                    raise
                need(child.returncode==0,"Archive conversion "+label)
    dat=pack/"00.dat"
    shutil.copy2(parent,dat)
    need(sha(dat)==before["candidateSHA256"],"Exact private archive copy")
    convert(dat,"01-open-parent")
    members=pack/"00_dat"
    old=inventory(members)
    manifest=physical_manifest(dat,old)
    name="Assets/tpp/pack/soldier/common/Soldier2Common.fpk"
    need(old[name][1]==bank["parentFpkSha256"],"Correct mounted actor bank")
    shutil.copy2(package,members/name)
    convert(Path(str(dat)+".xml"),"02-build-private-copy")
    final_hash=sha(dat)
    fresh=verify/"00.dat"
    shutil.copy2(dat,fresh)
    need(sha(fresh)==final_hash,"Independent physical output copy")
    convert(fresh,"03-reopen-final")
    actual=inventory(verify/"00_dat")
    expected=dict(old);expected[name]=(package.stat().st_size,bank["fpkSha256"])
    need(actual==expected and physical_manifest(fresh,actual)==manifest,"Archive member content, flags, order and assignments")
    need(sha(parent)==before["candidateSHA256"] and sha(package)==bank["fpkSha256"],"Immutable input archives")
    recorded=dict(status="PRIVATE_PUNCH_ARCHIVE_VERIFIED",parentArchive=str(parent),parentSha256=before["candidateSHA256"],
                  candidate=str(dat),candidateSHA256=final_hash,bytes=dat.stat().st_size,inputFpkSha256=bank["fpkSha256"],
                  bankReceiptSha256=sha(bank_receipt),pairedQaSha256=sha(qa_file),membersReopened=1989,
                  unchangedMembers=1988,allMemberOrdinalsExact=True,manifestFlagsPreserved=True,unchangedRouteBank=before["unchangedRouteBank"],
                  retainedGroundedCounter=bank["retainedGroundedCounter"],archiveToolManifest=str(deps),archiveToolManifestSha256=sha(deps),
                  initialResources=admission,readBytes=total,nativeGameRun=False,installed=False)
    (case/"ARCHIVE-BUILD.PRIVATE.json").write_text(json.dumps(recorded,indent=2),encoding="utf8")
    print(final_hash,dat.stat().st_size,"1,988 other archive entries exact")


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))

