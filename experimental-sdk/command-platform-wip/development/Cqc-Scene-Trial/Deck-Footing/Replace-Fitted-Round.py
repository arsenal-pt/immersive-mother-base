"""Replace only the two fixed-length mod-owned GANI bodies and reopen the actual FPK and MTAR."""
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import sys


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique_offset(whole, part):
    index=whole.find(part)
    if index<0 or whole.find(part,index+1)>=0:
        raise ValueError("Expected a unique complete member")
    return index


def main(previous, original, fitted, acceptance, toolset, target):
    prior=json.loads(previous.read_bytes())
    assert digest(previous)=="89ce755f1e722a098c8e9c35b950a8ccd98793eff75a69d3628b61d42d8425a8"
    assert prior["finalEntries"]==1368 and prior["status"]=="FIFTEEN_SCENE_MOTIONS_PLUS_ORIGINAL_THROW"
    proof=json.loads(acceptance.read_bytes())
    assert proof["decodedCandidate"]==digest(fitted/"CONTINUOUS-POSES.PRIVATE.json") and proof["ordinaryGameVerification"] is False
    bank=Path(prior["fpkPath"]); motion=Path(prior["mtarPath"])
    assert digest(bank)==prior["fpkSha256"]=="1e4f9ce925050294e8930dc0297de5e23cb85b1e9781d8e97e6d1b7c9fba071a"
    assert digest(motion)==prior["mtar"]["sha256"]=="cdb9ea88afca7ea38701d185e35ca51f3546efde195df801a6e5c58dabc1aa06"
    pkg=toolset/"Build-Private-Alias-Package.py"
    assert digest(pkg)=="312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b"
    assert digest(toolset/"SOURCES.json")=="10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484"
    spec=importlib.util.spec_from_file_location("bank_tools",pkg)
    tools=importlib.util.module_from_spec(spec);spec.loader.exec_module(tools)
    specs=json.loads((toolset/"SOURCES.json").read_bytes())
    hash_tool=specs["files"]["pathHashUtility"]
    assert tools.sha(hash_tool["path"])==hash_tool["sha256"]
    lookup=tools.hash_utility(Path(hash_tool["path"]))
    old_body=fitted/"FITTED-BODIES.PRIVATE.json"
    checked=json.loads(old_body.read_bytes())
    untampered=bank.read_bytes();old=motion.read_bytes()
    outer=unique_offset(untampered,old)
    header,old_rows=tools.read_mtar(motion)
    assert len(old_rows)==1368
    edited=bytearray(old); names=dict(prior["namedMotions"]); changes={}
    for role,new_hash in (("drill_lead","58fc1a158a721d59d8d5c21ebbcf1bcb5b9983c1369e2957242694c62fa0261e"),
                          ("drill_partner","ce4b793f794a4404e2f7393a6e0482433292c2947cfc7278686045f37c1ea654")):
        logical="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_"+role+".gani"
        src=original/("010040-"+role+".gani.body");dst=fitted/src.name
        key=0xfc50000000000000|lookup(logical[:-5])
        assert checked["roles"][role]["sha256"]==digest(dst)==new_hash and digest(src)==names[logical]==old_rows[key]["ganiSha256"]
        old_bytes,new_bytes=src.read_bytes(),dst.read_bytes()
        assert len(old_bytes)==len(new_bytes)==old_rows[key]["ganiBytes"]==113648
        start=unique_offset(old,old_bytes)
        assert start>=0 and bytes(edited[start:start+len(new_bytes)])==old_bytes
        edited[start:start+len(new_bytes)]=new_bytes
        changes[logical]=dict(key=key,offset=start,bytes=len(new_bytes),old=names[logical],new=new_hash)
        names[logical]=new_hash
    replacement=untampered[:outer]+edited+untampered[outer+len(edited):]
    target.mkdir();tools.resource_sample(start=True)
    for sub in ("f","m","verify"):(target/sub).mkdir()
    fpk=target/"f/s.fpk";mtar=target/"m/m.mtar"
    fpk.write_bytes(replacement);mtar.write_bytes(edited)
    now,rows=tools.read_mtar(mtar);assert now==header and rows.keys()==old_rows.keys()
    expected=dict(old_rows)
    for change in changes.values():
        k=change["key"]; expected[k]={**old_rows[k],"ganiSha256":change["new"]}
    assert rows==expected
    runner=tools.Runner(target);bins=tools.copy_tools(specs,target)
    with (bins["mtar"].parent/"mtar_dictionary.txt").open("ab") as out:
        out.write(b"\n")
        for name in names:tools.safe_virtual(name[:-5]);out.write(name[:-5].encode("ascii")+b"\n")
    fv=target/"verify/s.fpk";shutil.copyfile(fpk,fv);runner.run(bins["gzs"],fv,"01-reopen")
    tree=target/"verify/s_fpk";unpacked=tools.tree_files(tree);old_tree=tools.tree_files(bank.parent.parent/"fv/s_fpk")
    assert len(unpacked)==10 and unpacked=={**old_tree,tools.MOUNT:{"bytes":len(edited),"sha256":digest(mtar)}}
    source=tree/tools.MOUNT
    assert source.read_bytes()==edited
    shutil.copyfile(source,target/"verify/m.mtar");runner.run(bins["mtar"],target/"verify/m.mtar","02-reopen-motions")
    actual=tools.tree_files(target/"verify/m_mtar"); prior_members=tools.tree_files(bank.parent.parent/"mv/m_mtar")
    inv=tools.canonical_inventory(prior_members,lookup)
    for delta in changes.values():
        name=format(delta["key"] & tools.LOW52,"013x")+".gani"
        assert inv[name]=={"bytes":delta["bytes"],"sha256":delta["old"]}
        inv[name]={"bytes":delta["bytes"],"sha256":delta["new"]}
    assert tools.canonical_inventory(actual,lookup)==inv
    assert all(actual[n.lstrip("/")]["sha256"]==v for n,v in names.items())
    assert digest(bank)==prior["fpkSha256"] and digest(motion)==prior["mtar"]["sha256"]
    rec=dict(status="FIFTEEN_SCENE_MOTIONS_TWO_FITTED",parentFile=str(bank),parentSHA256=prior["fpkSha256"],
        fpkPath=str(fpk),fpkSha256=digest(fpk),fpkBytes=len(replacement),mtarPath=str(mtar),
        mtar={"bytes":len(edited),"sha256":digest(mtar)},fixedMtarOffset=outer,priorEntries=1368,finalEntries=1368,
        unchangedMotionBodies=1366, unchangedFpkSidecars=9, allHeadersAndAssociatedFilesExact=True,
        namedMotions=names,newMotions={k:v["new"] for k,v in changes.items()},changes=changes,
        oracleSHA256=digest(old_body),meshAcceptanceSHA256=digest(acceptance),nativeInstalled=False,converters=runner.calls)
    with (target/"FITTED-SCENE-MOTIONS.PRIVATE.json").open("x",encoding="utf8") as out:json.dump(rec,out,indent=2)
    print(rec["status"],rec["fpkSha256"])


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
