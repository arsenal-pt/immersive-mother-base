"""Append the tested step and contact motions to the cumulative private Soldier2 archive."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def require(value,reason):
    if not value:raise ValueError(reason)


def main(previous,work,toolset,target):
    require(digest(previous)=="76ca4031ead815f3186e8f23ea33ae2b9bcb4f0da0df990b2f38e8fe34dd81ee","Prior private counter archive proof")
    prior=json.loads(previous.read_bytes())
    source=Path(prior["fpkPath"])
    require(prior["status"]=="VERIFIED_PRIVATE_COUNTER_BODY_BANK" and prior["finalEntries"]==1382,"Parent counter bank")
    require(prior["fpkSha256"]==digest(source)=="b5c52152d9dc9e1546ae81d73fade4470b37bcb50b3158bb309dfa9aa94dd4ce","Parent physical FPK")
    qualification=json.loads((work/"CONTACT-CANDIDATE.PRIVATE.json").read_bytes())
    require(qualification["archiveMode"]=="PRIVATE_MOTION_TEST" and qualification["nativeGameplay"] is False,"Scope of selected copies")
    check=work/"FORWARD-CONTACT-READBACK.PRIVATE.json"
    require(digest(check)==qualification["bodyReadbackSha"],"Changed solver receipt")
    proof=json.loads(check.read_bytes())
    labels=("counter","fall","recover_a","recover_b","step_counter","step_risen")
    require(set(proof["outputs"])==set(labels) and len(proof["joins"])==6,"Complete six-action body set")
    aliases={}
    for suffix in labels:
        row=proof["outputs"][suffix]
        file=work/("dd-contact-"+suffix+".gani.body")
        require(row["bodySha"]==digest(file) and row["bytes"]==file.stat().st_size,"Reviewed body "+suffix)
        require(row["sourceTimes"][0]==0 and row["sourceTimes"][-1]==row["sourceIntervals"]
                and all(b>a for a,b in zip(row["sourceTimes"],row["sourceTimes"][1:])),"Forward-only source sequence")
        key="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_ddground_"+suffix+".gani"
        aliases[key]=dict(path=file,size=file.stat().st_size,sha256=row["bodySha"])
    helper=toolset/"Build-Private-Alias-Package.py"
    require(digest(helper)=="312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b" and
            digest(toolset/"SOURCES.json")=="10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484","Existing MGSV packing tools")
    spec=importlib.util.spec_from_file_location("counter_private_pack",helper)
    lib=importlib.util.module_from_spec(spec);spec.loader.exec_module(lib)
    manifest=json.loads((toolset/"SOURCES.json").read_bytes())
    h=manifest["files"]["pathHashUtility"]
    require(lib.sha(h["path"])==h["sha256"],"Path hash utility")
    path_hash=lib.hash_utility(Path(h["path"]))
    names={**prior["namedMotions"],**{k:x["sha256"] for k,x in aliases.items()}}
    require(len(names)==len(prior["namedMotions"])+len(labels),"Unique new motion aliases")
    codes={n:0xfc50000000000000|path_hash(n[:-5]) for n in names}
    require(len(codes)==len(set(codes.values())),"Unique resolved codes")
    target.mkdir()
    runner=lib.Runner(target)
    receipt=dict(parent=str(source),parentHash=prior["fpkSha256"],nativeInstalled=False,actionDispatched=False,
                 realPropEventsIncluded=False,bulkLibraryPublication=False)
    try:
        lib.resource_sample(start=True)
        bins=lib.copy_tools(manifest,target)
        with (bins["mtar"].parent/"mtar_dictionary.txt").open("ab") as stream:
            stream.write(b"\n")
            for name in names:
                lib.safe_virtual(name[:-5]);stream.write(name[:-5].encode("ascii")+b"\n")
        for k in ["f","m","mv","fv"]:(target/k).mkdir()
        fpk=target/"f/s.fpk"; shutil.copy2(source,fpk)
        runner.run(bins["gzs"],fpk,"01-open-parent-soldier-fpk")
        tree=target/"f/s_fpk"; before_fpk=lib.tree_files(tree)
        require(len(before_fpk)==10 and before_fpk[lib.MOUNT]==prior["mtar"],"Mounted parent archive")
        mtar=target/"m/m.mtar";shutil.copy2(tree/lib.MOUNT,mtar)
        hdr,old=lib.read_mtar(mtar); new_codes={codes[n] for n in aliases}
        require(len(old)==1382 and (hdr["trackCount"],hdr["segmentCount"])==(18,56),"Original Soldier2 structure")
        require({c&lib.LOW52 for c in old}.isdisjoint(c&lib.LOW52 for c in new_codes),"Stock name conflict")
        require(all(old[codes[n]]["ganiSha256"]==v for n,v in prior["namedMotions"].items()),"Retained names")
        runner.run(bins["mtar"],mtar,"02-open-original-motions")
        root=target/"m/m_mtar";original=lib.canonical_inventory(lib.tree_files(root),path_hash)
        xml=target/"m/m.mtar.xml";doc=ET.parse(xml);entries=doc.getroot().find("Entries")
        require(entries is not None and len(entries)==len(old),"Parent motion table")
        additions={}
        for name,row in aliases.items():
            path=root/name[1:]; require(len(str(path))<248 and not path.exists(),"Staging path")
            path.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(row["path"],path)
            ET.SubElement(entries,"Gani",{"FilePath":name[:-5]})
            additions[format(codes[name]&lib.LOW52,"013x")+".gani"]={"bytes":row["size"],"sha256":row["sha256"]}
        ET.register_namespace("xsi","http://www.w3.org/2001/XMLSchema-instance")
        ET.indent(doc.getroot());doc.write(xml,encoding="utf-8",xml_declaration=True)
        runner.run(bins["mtar"],xml,"03-append-grounded-counter-footwork")
        new_hdr,rows=lib.read_mtar(mtar)
        require(set(rows)==set(old)|new_codes,"Rebuilt table including six additions")
        require(all(new_hdr[k]==v for k,v in hdr.items() if k not in ("fileCount","commonInfoOffset")),"Shared body layout")
        fields=["tracksSize16","motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16",
                "padding0","padding1","ganiSha256","ganiBytes"]
        require(all(all(rows[c][k]==v[k] for k in fields) and bool(rows[c]["eventsOffset"])==bool(v["eventsOffset"])
                    for c,v in old.items()),"Original motion records")
        for name,row in aliases.items():
            found=rows[codes[name]]
            require(found["ganiSha256"]==row["sha256"] and found["ganiBytes"]==row["size"],name)
            require(all(found[k]==0 for k in ["eventsOffset","motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16"]),"Body-only additions")
        view=target/"mv/m.mtar";shutil.copy2(mtar,view)
        runner.run(bins["mtar"],view,"04-read-back-every-motion")
        opened=lib.tree_files(target/"mv/m_mtar")
        require(lib.canonical_inventory(opened,path_hash)=={**original,**additions},"All previous bodies and sidecar bytes")
        require(all(opened.get(n[1:],{}).get("sha256")==v for n,v in names.items()),"Each actual named body")
        shutil.copy2(mtar,tree/lib.MOUNT);runner.run(bins["gzs"],target/"f/s.fpk.xml","05-assemble-soldier-fpk")
        test=target/"fv/s.fpk";shutil.copy2(fpk,test);runner.run(bins["gzs"],test,"06-reopen-soldier-fpk")
        member=dict(bytes=mtar.stat().st_size,sha256=digest(mtar))
        require(lib.tree_files(target/"fv/s_fpk")=={**before_fpk,lib.MOUNT:member},"Nine other FPK members")
        require(digest(source)==prior["fpkSha256"] and all(digest(v["path"])==v["sha256"] for v in aliases.values()),"Immutable inputs")
        receipt.update(status="VERIFIED_PRIVATE_COUNTER_CONTACT_BANK",priorEntries=len(old),finalEntries=len(rows),
                       mtar=member,fpkPath=str(fpk),fpkBytes=fpk.stat().st_size,fpkSha256=digest(fpk),
                       namedMotions=names,newMotions={k:v["sha256"] for k,v in aliases.items()},
                       previousMembersAndSidecarsExact=True,unrelatedFpkMembers=9)
    except Exception as exc:
        receipt.update(status="HELD",reason=str(exc));raise
    finally:
        receipt["converterCalls"]=runner.calls
        with (target/"CONTACT-BANK.PRIVATE.json").open("x",encoding="utf8") as stream:json.dump(receipt,stream,indent=2)
    print(receipt["status"],receipt["finalEntries"],receipt["fpkSha256"])


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))

