"""Append the four closed R2 rounds and their four setup holds, then reopen MTAR/FPK.
Never reads or writes a DAT, installed game, controller, canonical file or Git.
"""
from pathlib import Path
import importlib.util
import hashlib
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
PRIVATE=HERE.parent
WORK=HERE/"b"
TOOLSET=PRIVATE/"motherbase-training-repair-20261026/neutral-alias-r2/private-package-sc2-source"
PARENT_FPK="76365c46234e48d1bff5d747839fd5cc471a642a3af421e004213056679b1d4f"
PARENT_MTAR="692e6873d922558e3b4cef6189d05f57136d6c471cc4bd4d36b35bea1ae83594"
R2_SHA="17eb172c92c52ad6241aa1163629a0feb1c9343bdba23371c503c42d9b4517d8"
R2_ACK="7dfe964f69f956250261b304e792fecd4216d6e04fdfa760cbcc23d360351465"
HOLD_RAW_SHA="e9462f539077226c15dc399f110961191187eec373e975d5ee5c4b5f4a0c7b79"
CONTRACT_SHA="da82094693344cb4a75549049f9196ce5b7a21d617f8cedcecc4e2df0d8abf88"

def check(value,message):
    if not value:
        raise ValueError(message)
def digest(body):
    return hashlib.sha256(body).hexdigest()
def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()
def bounded(path,cap):
    path=Path(path)
    check(path.is_file() and not path.is_symlink() and path.stat().st_size<=cap,"Named file bound: "+str(path))
    return path.read_bytes()
def load(path,pin):
    body=bounded(path,1024*1024)
    check(digest(body)==pin,"Receipt identity: "+str(path))
    return json.loads(body)
def info(path):
    path=Path(path)
    return dict(path=str(path),bytes=path.stat().st_size,sha256=file_hash(path))
def write_json(path,value):
    with Path(path).open("x",encoding="utf-8",newline="\n") as stream:
        stream.write(json.dumps(value,indent=2)+"\n")
def main():
    check(not WORK.exists(),"Fresh physical bank stage required")
    WORK.mkdir()
    result=dict(status="HELD_BEFORE_CONVERTERS",candidateFPK=None,parentFpkSha256=PARENT_FPK,
                parentMtarSha256=PARENT_MTAR,sourceEntries=1403,expectedEntries=1411,
                physicalDatReadOrWritten=False,gameProcessAccess=False,installed=False,
                canonicalOrGitEdits=False,independentlyDecodedHolds=False)
    runner=None
    try:
        r2_path=PRIVATE/"imb-010060-arm-reset-r2-20261119/R2-CLOSED.PRIVATE.json"
        ack_path=r2_path.with_name("R2-WRITER-ACK.PRIVATE.json")
        r2=load(r2_path,R2_SHA)
        load(ack_path,R2_ACK)
        raw_path=HERE/"holds-r1/ARM-SETUP-HOLDS-RAW.PRIVATE.json"
        holds=load(raw_path,HOLD_RAW_SHA)
        contract=load(HERE/"ARM-BANK-REGISTRATION-CONTRACT.PRIVATE.json",CONTRACT_SHA)
        parent_path=PRIVATE/"imb-toe-integration-20261119/bank-scene15/TOE-BANK.PRIVATE.json"
        parent=load(parent_path,"85cc62d9730a2c0b8f3b2c7d0850064a42fc45a056be5c31f01bad8d77320a2e")
        check(parent["fpkSha256"]==PARENT_FPK and parent["mtarSha256"]==PARENT_MTAR and
              parent["verifiedEntries"]==1403,"Current scene.16 bank parent")
        source=Path(parent["fpkPath"])
        check(source.is_file() and source.stat().st_size==22043232 and file_hash(source)==PARENT_FPK,
              "Fresh current parent FPK admission")
        check(r2["status"].startswith("CLOSED") and r2["roundIntervals"]==290 and len(r2["bodyFiles"])==4,
              "Closed full-round source contract")
        check(len(holds["rows"])==4 and holds["originalFullBodiesUnchanged"] and
              all(r["packedFirstKeyEverySlotExact"] and r["allForwardFrameDeltasOne"] for r in holds["rows"]),
              "Exact setup hold source keys")
        additions={}
        for row in holds["rows"]:
            name=row["name"]
            full=next(item for item in r2["bodyFiles"] if item["name"]==name)
            check(row["sourceFull"]["sha256"]==full["sha256"] and
                  row["sourceFull"]["path"]==full["path"],"Hold/full source association")
            for kind,path,pin,size,frames in (
                ("fullRound",full["path"],full["sha256"],108448,290),
                ("setupHold",row["hold"]["path"],row["hold"]["sha256"],2896,6)):
                alias=row["fullAlias"] if kind=="fullRound" else row["holdAlias"]
                reserved=next(item for item in contract["reserved"] if item["path"]==alias)
                body=bounded(path,1024*1024)
                check(len(body)==size and digest(body)==pin and int.from_bytes(body[:4],"little")==frames,
                      "Actual body admission: "+name+"/"+kind)
                additions[alias]=dict(body=Path(path),sha256=pin,bytes=size,frames=frames,kind=kind,
                                      name=name,round=row["round"],physicalFrame=row["physicalFrame"],
                                      reservedKey=reserved["key"])
        check(len(additions)==8,"Exactly four full rounds and four setup holds")
        code_path=TOOLSET/"Build-Private-Alias-Package.py"
        sources_path=TOOLSET/"SOURCES.json"
        check(file_hash(code_path)=="312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b" and
              file_hash(sources_path)=="10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484",
              "Accepted parser/converter source")
        spec=importlib.util.spec_from_file_location("current_arm_bank_pipeline",code_path)
        b=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(b)
        manifest=json.loads(sources_path.read_bytes())
        hash_spec=manifest["files"]["pathHashUtility"]
        check(file_hash(hash_spec["path"])==hash_spec["sha256"],"Accepted name hash source")
        path_hash=b.hash_utility(Path(hash_spec["path"]))
        codes={name:0xfc50000000000000|path_hash(name[:-5]) for name in additions}
        check(len(set(codes.values()))==8 and
              all(hex(codes[name])==row["reservedKey"] for name,row in additions.items()),
              "Exact eight checked registrations")
        for name in additions:
            b.safe_virtual(name[:-5])
            check(len(str(WORK/"m/m_mtar"/name.lstrip("/")))<248,"Safe converter output path")
        (WORK/"temp").mkdir()
        os.environ["TEMP"]=str(WORK/"temp")
        os.environ["TMP"]=str(WORK/"temp")
        os.environ["DOTNET_PROCESSOR_COUNT"]="2"
        # Retain the reviewed start/live RAM, disk, six-call, 90s/600s and 512MiB limits.
        result["initialResources"]=b.resource_sample(start=True)
        runner=b.Runner(WORK)
        bins=b.copy_tools(manifest,WORK)
        named={item["name"] for item in contract["currentLiteralRegisteredMotions"]}
        named.update(parent["retainedPriorMotions"])
        named.update(contract["legacyArmOneShots"])
        named.update(additions)
        dictionary=bins["mtar"].parent/"mtar_dictionary.txt"
        with dictionary.open("ab") as stream:
            stream.write(b"\n")
            for name in sorted(named):
                b.safe_virtual(name[:-5])
                stream.write(name[:-5].encode("ascii")+b"\n")
        for folder in ("f","m","mv","fv"):
            (WORK/folder).mkdir()
        fpk=WORK/"f/s.fpk"
        shutil.copy2(source,fpk)
        runner.run(bins["gzs"],fpk,"01-open-current-soldier-fpk")
        tree=WORK/"f/s_fpk"
        old_fpk=b.tree_files(tree)
        check(len(old_fpk)==10 and old_fpk[b.MOUNT]==dict(bytes=18972240,sha256=PARENT_MTAR),
              "Physical mounted source member and other nine members")
        source_xml=WORK/"f/s.fpk.xml"
        source_xml_bytes=source_xml.read_bytes()
        mtar=WORK/"m/m.mtar"
        shutil.copy2(tree/b.MOUNT,mtar)
        header,old=b.read_mtar(mtar)
        check(len(old)==1403 and (header["trackCount"],header["segmentCount"])==(18,56),"Physical source table/layout")
        new_codes=set(codes.values())
        check(not ({key&b.LOW52 for key in old}&{key&b.LOW52 for key in new_codes}),"New source collision")
        for name,previous in contract["legacyArmOneShots"].items():
            check(old[int(previous["key"],16)]["ganiSha256"]==previous["row"]["ganiSha256"],"Legacy one-shot input")
        for name,pin in parent["retainedPriorMotions"].items():
            check(old[0xfc50000000000000|path_hash(name[:-5])]["ganiSha256"]==pin,"Prior drill input")
        runner.run(bins["mtar"],mtar,"02-open-all-current-motions")
        folder=WORK/"m/m_mtar"
        original=b.canonical_inventory(b.tree_files(folder),path_hash)
        xml=WORK/"m/m.mtar.xml"
        document=ET.parse(xml)
        entries=document.getroot().find("Entries")
        check(entries is not None and len(entries)==1403 and all(e.tag=="Gani" for e in entries),
              "Current MTAR manifest shape")
        new_inventory={}
        for name,row in additions.items():
            target=folder/name.lstrip("/")
            check(not target.exists() and len(str(target))<248,"Fresh named motion file")
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(row["body"],target)
            ET.SubElement(entries,"Gani",{"FilePath":name[:-5]})
            new_inventory[format(codes[name]&b.LOW52,"013x")+".gani"]=dict(bytes=row["bytes"],sha256=row["sha256"])
        ET.register_namespace("xsi","http://www.w3.org/2001/XMLSchema-instance")
        ET.indent(document.getroot())
        document.write(xml,encoding="utf-8",xml_declaration=True)
        runner.run(bins["mtar"],xml,"03-pack-eight-arm-motions")
        after_header,after=b.read_mtar(mtar)
        check(len(after)==1411 and set(after)==set(old)|new_codes,"Exactly eight appended registrations")
        check(all(after_header[k]==v for k,v in header.items() if k not in ("fileCount","commonInfoOffset")),
              "Shared animation controls changed")
        fields=("tracksSize16","motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16",
                "padding0","padding1","ganiSha256","ganiBytes")
        check(all(all(after[key][field]==row[field] for field in fields) and
                  bool(after[key]["eventsOffset"])==bool(row["eventsOffset"]) for key,row in old.items()),
              "An original motion or sidecar header changed")
        for name,row in additions.items():
            physical=after[codes[name]]
            check(physical["ganiSha256"]==row["sha256"] and physical["ganiBytes"]==row["bytes"],
                  "Actual new body in bank: "+name)
            check(all(physical[field]==0 for field in
                      ("motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16","eventsOffset")),
                  "Body-only source acquired an unsupported sidecar")
        reopened_mtar=WORK/"mv/m.mtar"
        shutil.copy2(mtar,reopened_mtar)
        runner.run(bins["mtar"],reopened_mtar,"04-reopen-all-1411-motions")
        opened=b.tree_files(WORK/"mv/m_mtar")
        check(not (set(original)&set(new_inventory)) and
              b.canonical_inventory(opened,path_hash)=={**original,**new_inventory},
              "Lossless original payload/sidecar inventory or eight new payloads")
        for name,row in additions.items():
            check(opened.get(name.lstrip("/"),{}).get("sha256")==row["sha256"],
                  "Literal game-visible name did not reopen: "+name)
        shutil.copy2(mtar,tree/b.MOUNT)
        runner.run(bins["gzs"],source_xml,"05-pack-arm-soldier-fpk")
        package_copy=WORK/"fv/s.fpk"
        shutil.copy2(fpk,package_copy)
        runner.run(bins["gzs"],package_copy,"06-reopen-arm-soldier-fpk")
        mtar_info=dict(bytes=mtar.stat().st_size,sha256=file_hash(mtar))
        check(b.tree_files(WORK/"fv/s_fpk")=={**old_fpk,b.MOUNT:mtar_info},
              "An unrelated FPK member changed")
        check((WORK/"fv/s.fpk.xml").read_bytes()==source_xml_bytes,"FPK member identity/order/references changed")
        check(file_hash(source)==PARENT_FPK and
              all(file_hash(row["body"])==row["sha256"] for row in additions.values()),"Immutable input changed")
        registered=[]
        for name,row in additions.items():
            registered.append({**{key:value for key,value in row.items() if key!="body"},
                               "path":name,"key":hex(codes[name]),"registeredInCandidate":True,
                               "actualEntry":after[codes[name]],"actualReopenedBody":
                               info(WORK/"mv/m_mtar"/name.lstrip("/"))})
        result.update(status="PHYSICAL_BANK_REOPENED_INDEPENDENT_HOLD_ACCEPTANCE_PENDING",
                      candidateFPK=info(fpk),candidateMtar=info(mtar),physicalReopenedFPK=info(package_copy),
                      sourceFPK=info(source),sourceMtar=parent["reopenedMtar"],
                      finalEntries=len(after),appendedCount=8,appendedNames=registered,
                      allOriginal1403MotionsAndSidecarsByteExact=True,
                      originalRegistrationKeysExact=True,
                      originalMtarTableOrderExact=list(after)[:1403]==list(old),
                      sharedControlsExceptCountAndRelocationExact=True,
                      otherFpkMembersExact=True,otherFpkMembers=9,fpkMemberOrderAndReferencesExact=True,
                      physicalMtarReopened=True,physicalFpkReopened=True,
                      legacyArmOneShotsRetained=True,standingPunchKickGroundedRetained=True,
                      sourceBodyPacket=info(r2_path),sourceBodyWriterACK=info(ack_path),
                      setupRawProof=info(raw_path),fullBodyFrames=290,setupHoldFrames=6,
                      setupHoldsOnlyAtFirstArrivalOrRealWalkedRecovery=True,
                      sourceScope="Private scene.16/15 Soldier2 FPK and closed R2 bodies; no physical DAT read.",
                      resourcePolicy="Original six converters,90s each,600s stage,512MiB work,6/4GiB RAM,11/10GiB C reserve retained.")
    except BaseException as error:
        result.update(status="HELD_FAILED_NO_RETRY",error=str(error))
        raise
    finally:
        result["converterCalls"]=runner.calls if runner else []
        result["minimumRamBytes"]=runner.minimum_ram if runner else None
        result["minimumDiskBytes"]=runner.minimum_disk if runner else None
        result["bankWorkerClosed"]=True
        path=WORK/"ARM-BANK-BUILD.PRIVATE.json"
        write_json(path,result)
        print(json.dumps(dict(receipt=info(path),status=result["status"],
                             candidateFPK=result.get("candidateFPK"),sourceEntries=1403,
                             finalEntries=result.get("finalEntries"),appendedCount=result.get("appendedCount")),indent=2),flush=True)

if __name__=="__main__":
    main()
