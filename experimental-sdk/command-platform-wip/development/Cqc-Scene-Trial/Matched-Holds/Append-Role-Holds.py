"""Append the two checked opening holds to the eleven-motion Soldier2 FPK and reopen each member."""
from pathlib import Path
import hashlib,importlib.util,json,shutil,sys
import xml.etree.ElementTree as ET

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def check(value,message):
    if not value:raise ValueError(message)

def build(previous,comparison,toolset,target):
    prior=json.loads(previous.read_bytes())
    oracle=json.loads(comparison.read_bytes())
    check(sha(previous)=="ca5f41755e77f19e9b1976e12851cf03eeee638c57374fb8217063b328a775ca" and
          prior["status"]=="ELEVEN_SCENE_MOTIONS_PLUS_ORIGINAL_THROW","exact eleven-motion receipt")
    check(sha(comparison)=="d9a92ef2898dd55666aad19269eb625c48f4ee993eeabacd217c64e3ac5ededc" and
          oracle["status"]=="TWO_STATIONARY_OPENING_HOLDS_VERIFIED_OFFLINE","exact pose readback")
    timeline=comparison.with_name("ROLE-HOLD-TIMELINE.PRIVATE.json")
    check(sha(timeline)=="92d58ca63c6ed2a5e3d69da7ee5dcf7bc87979b5475e8bb240a30524ab294d34","exact timeline readback")
    keyframes=json.loads(timeline.read_bytes())["roles"]
    parent_count,frames,body_size=1364,6,2896
    parent_hash="4f7c261bf3dbb2ed880a136cb15209af9784b197a66b1e6ca9ff4a2b0860422c"
    expected={"hold_punch":"92744c610850151fa09912bf9f94884121f431d4f1c131529d0811ec583150f7",
              "hold_recoil":"7422da1bfe9308d5e1e181fa59de8c7fbf14131a6e034d800f74db69ee8e77a8"}
    result_tag="THIRTEEN"
    src=Path(prior["fpkPath"])
    check(prior["finalEntries"]==parent_count and sha(src)==prior["fpkSha256"]==parent_hash,"pinned parent")
    check(set(oracle["roles"])==set(keyframes)==set(expected),"complete independent two-role readbacks")
    additions={}
    for role,body_hash in expected.items():
        row=oracle["roles"][role];body=comparison.parent/f"010040-{role}.gani.body"
        name=f"/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_{role}.gani"
        check(sha(body)==body_hash==row["sha256"]==keyframes[role]["reopenedBodySha256"] and
              row["bytes"]==body_size and row["decodedFrames"]==frames and row["principalBones"]==53 and
              row["allRigBones"]==96 and row["rootTravelMetres"]==row["footAnkleToeTravelMetres"]==0 and
              keyframes[role]["absoluteKeyFramesEverySlot"]==list(range(frames+1)),"role "+role)
        additions[name]=dict(body=body,sha256=body_hash,bytes=row["bytes"])
    pkg=toolset/"Build-Private-Alias-Package.py"
    check(sha(pkg)=="312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b" and
          sha(toolset/"SOURCES.json")=="10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484","packaging source")
    manifest=json.loads((toolset/"SOURCES.json").read_bytes())
    spec=importlib.util.spec_from_file_location("verified_stock_packaging",pkg)
    b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
    h=manifest["files"]["pathHashUtility"];check(b.sha(h["path"])==h["sha256"],"path hashing code")
    path_hash=b.hash_utility(Path(h["path"]))
    retained=prior["namedMotions"]
    throw="/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_cqc_throw_vector_only.gani"
    check(len(retained)==12 and retained[throw]=="7a4559621821ec309cb00eeb5e04aaf86f9c988b97d99d4379fc8c8e4d54b364" and
          set(retained).isdisjoint(additions),"legacy throw and eleven distinct parent bodies")
    names={**retained,**{k:v["sha256"] for k,v in additions.items()}}
    codes={k:0xfc50000000000000|path_hash(k[:-5]) for k in names}
    check(len(names)==len(set(codes.values()))==14,"distinct retained and new names")
    target.mkdir(exist_ok=False);runner=b.Runner(target)
    result=dict(parentFile=str(src),parentSHA256=prior["fpkSha256"],oracleSHA256=sha(comparison),timelineSHA256=sha(timeline),nativeInstalled=False)
    try:
        b.resource_sample(start=True)
        bins=b.copy_tools(manifest,target)
        with (bins["mtar"].parent/"mtar_dictionary.txt").open("ab") as dest:
            dest.write(b"\n")
            for name in names:
                b.safe_virtual(name[:-5]);dest.write(name[:-5].encode("ascii")+b"\n")
        for key in ("f","m","mv","fv"):(target/key).mkdir()
        fpk=target/"f/s.fpk";shutil.copy2(src,fpk);runner.run(bins["gzs"],fpk,"01-open-parent-fpk")
        tree=target/"f/s_fpk";old_fpk=b.tree_files(tree)
        check(len(old_fpk)==10 and old_fpk[b.MOUNT]==prior["mtar"] and
              prior["mtar"]["sha256"]=="ac76d2a6fb49a41b67f8d465c03d9824a6257d46c81bfd0abd79767dd710a8e1",
              "exact mounted parent member")
        mtar=target/"m/m.mtar";shutil.copy2(tree/b.MOUNT,mtar)
        header,old=b.read_mtar(mtar)
        check(len(old)==parent_count and (header["trackCount"],header["segmentCount"])==(18,56),"parent inventory/header")
        check(all(old[codes[k]]["ganiSha256"]==v for k,v in retained.items()),"all named parent bodies")
        new_codes={codes[k] for k in additions}
        low_mask={c&b.LOW52 for c in old}
        check(not (low_mask & {c&b.LOW52 for c in new_codes}),"new logical name collides with stock")
        runner.run(bins["mtar"],mtar,"02-open-parent-motions")
        m=target/"m/m_mtar";original=b.canonical_inventory(b.tree_files(m),path_hash)
        xml=target/"m/m.mtar.xml";doc=ET.parse(xml);ent=doc.getroot().find("Entries")
        check(ent is not None and len(ent)==len(old) and all(e.tag=="Gani" for e in ent),"MTAR manifest rows")
        new_inventory={}
        for name,row in additions.items():
            path=m/name.lstrip("/");check(len(str(path))<248 and not path.exists(),"new output path")
            path.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(row["body"],path)
            ET.SubElement(ent,"Gani",{"FilePath":name[:-5]})
            key=format(codes[name]&b.LOW52,"013x")+".gani"
            new_inventory[key]={"bytes":row["bytes"],"sha256":row["sha256"]}
        ET.register_namespace("xsi","http://www.w3.org/2001/XMLSchema-instance")
        ET.indent(doc.getroot());doc.write(xml,encoding="utf-8",xml_declaration=True)
        runner.run(bins["mtar"],xml,"03-pack-two-new-roles")
        now,rows=b.read_mtar(mtar)
        check(set(rows)==set(old)|new_codes,"rebuilt index")
        check(all(now[k]==v for k,v in header.items() if k not in ("fileCount","commonInfoOffset")),"shared animation controls")
        fields=("tracksSize16","motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16",
                "padding0","padding1","ganiSha256","ganiBytes")
        check(all(all(rows[c][k]==o[k] for k in fields) and bool(rows[c]["eventsOffset"])==bool(o["eventsOffset"])
                  for c,o in old.items()),"retained every motion and sidecar header")
        for name,info in additions.items():
            row=rows[codes[name]]
            check(row["ganiSha256"]==info["sha256"] and row["ganiBytes"]==info["bytes"],"packed role "+name)
            check(all(row[k]==0 for k in ("motionPointOffset16","motionPointSize16","shaderOffset16","shaderSize16","eventsOffset")),"body-only source roles")
        view=target/"mv/m.mtar";shutil.copy2(mtar,view);runner.run(bins["mtar"],view,"04-reopen-all-motions")
        opened=b.tree_files(target/"mv/m_mtar")
        check(not (set(original)&set(new_inventory)) and b.canonical_inventory(opened,path_hash)=={**original,**new_inventory},"all original member and sidecar bytes")
        check(all(opened.get(k.lstrip("/"),{}).get("sha256")==v for k,v in names.items()),"literal game names")
        shutil.copy2(mtar,tree/b.MOUNT);runner.run(bins["gzs"],target/"f/s.fpk.xml","05-pack-soldier-fpk")
        copy=target/"fv/s.fpk";shutil.copy2(fpk,copy);runner.run(bins["gzs"],copy,"06-reopen-new-soldier-fpk")
        member=dict(bytes=mtar.stat().st_size,sha256=sha(mtar))
        check(b.tree_files(target/"fv/s_fpk")=={**old_fpk,b.MOUNT:member},"all unrelated FPK members")
        check(sha(src)==prior["fpkSha256"] and all(sha(v["body"])==v["sha256"] for v in additions.values()),"source originals")
        result.update(status=result_tag+"_SCENE_MOTIONS_PLUS_ORIGINAL_THROW",priorEntries=len(old),finalEntries=len(rows),
                      fpkPath=str(fpk),fpkSha256=sha(fpk),fpkBytes=fpk.stat().st_size,mtarPath=str(mtar),mtar=member,
                      namedMotions=names,newMotions={path: value["sha256"] for path,value in additions.items()},
                      originalThrow=throw,allPreviousMotionsAndSidecarsExact=True,unrelatedFpkMembers=9)
    except Exception as exc:
        result.update(status="HELD",error=str(exc));raise
    finally:
        result["converterCalls"]=runner.calls
        (target/(result_tag+"-SCENE-MOTIONS.PRIVATE.json")).write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    return result
if __name__=="__main__":
    result=build(*(Path(arg) for arg in sys.argv[1:]))
    print(result["status"],result["finalEntries"],result["fpkSha256"])