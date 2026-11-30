"""Append one verified pair of punch bodies to its preceding Soldier2 FPK and reopen every member."""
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
    returning=prior["status"]=="NINE_SCENE_MOTIONS_PLUS_ORIGINAL_THROW"
    follow=prior["status"]=="SEVEN_SCENE_MOTIONS_PLUS_ORIGINAL_THROW"
    if returning:
        parent_count,frames,body_size=1362,96,36320
        parent_hash="beb10cc59f9fcdbf9ff1291a30da9604eb86c81a00c0ddabbedff79f42dc6601"
        expected={"return_stagger":"849b6318eb0ff19970930f69a929b5be2fab3f8a6a70706a63df2a7e42978052",
                  "return_counter":"d10d7cd6f6e799a5e6c689f86699a6688f590e5f0e0a766877340036fd0999c7"}
        check(sha(comparison)=="a12203ca9fb0b65ca63269a3a5b58496ef5c20036f50a0f88fba6f63512f3438" and oracle["status"]=="DECODED_RETURN_CONTROLS_VERIFIED","station return readback")
        result_tag="ELEVEN"
    elif follow:
        parent_count,frames,body_size=1360,147,55296
        parent_hash="4193d78f684052035e85da6ee5f08f4b67888e746860ae80d933dbe849263485"
        expected={"counter":"aa76c1db5e591f0e402f5b5c0a37ee4429088915cb415689b4011cb0f710b836",
                  "stagger":"1995dee0a25451d27d3e82e1a23a36e2883ae521ea1bcdc80e78caf404f67e76"}
        check(sha(comparison)=="900a7a96d96c3c1885743358c6918fe1d798cb7125c4d9e5482e86f2e5b1866a","counter readback")
        result_tag="NINE"
    else:
        check(prior["status"]=="VERIFIED_FIVE_SCENE_MOTIONS_AND_LEGACY_THROW","five motion parent")
        parent_count,frames,body_size=1358,61,23296
        parent_hash="50e625f6d8a004f12b6df9ca487143c583a4147b758573a9ffcf9beb613b8df1"
        expected={"punch":"97160e8106e2fbc9a71e35111f9d38d2111a003552685c1a2ffdf1fb958340cd",
                  "recoil":"f54c1f100dd99cab802e5f9fef5682c26fd9c76680ff20ad27091a5ce4abe701"}
        result_tag="SEVEN"
    src=Path(prior["fpkPath"])
    check(prior["finalEntries"]==parent_count and sha(src)==prior["fpkSha256"]==parent_hash,"pinned parent")
    complete=oracle["passed"] and oracle["primaryBones"]==53 if returning else oracle["emittedPair"] and oracle["observedPrimaryBoneCount"]==53
    check(complete and set(oracle["roles"])==set(expected),"complete independent two-role readback")
    additions={}
    for role,body_hash in expected.items():
        row=oracle["roles"][role];body=comparison.parent/f"010040-{role}.gani.body"
        name=f"/Assets/tpp/motion/SI_game/fani/bodies/nlab/nlab_p51_010040_dd_{role}.gani"
        check(row["ok" if returning else "check"] and sha(body)==body_hash==row["sha256"] and row["bytes"]==body_size and row["frames"]==frames,"role "+role)
        additions[name]=dict(body=body,sha256=body_hash,bytes=row["bytes"])
    pkg=toolset/"Build-Private-Alias-Package.py"
    check(sha(pkg)=="312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b" and
          sha(toolset/"SOURCES.json")=="10fca8027c25e8d1769cfc01c93a95261221f394cf1231011c89d6f1c8b50484","packaging source")
    manifest=json.loads((toolset/"SOURCES.json").read_bytes())
    spec=importlib.util.spec_from_file_location("verified_stock_packaging",pkg)
    b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
    h=manifest["files"]["pathHashUtility"];check(b.sha(h["path"])==h["sha256"],"path hashing code")
    path_hash=b.hash_utility(Path(h["path"]))
    retained=prior["namedMotions"] if (follow or returning) else {k:v["sha256"] for k,v in prior["reopenedByName"].items()}
    names={**retained,**{k:v["sha256"] for k,v in additions.items()}}
    codes={k:0xfc50000000000000|path_hash(k[:-5]) for k in names}
    check(len(names)==len(set(codes.values()))==({"ELEVEN":12,"NINE":10,"SEVEN":8}[result_tag]),"distinct retained and new names")
    target.mkdir(exist_ok=False);runner=b.Runner(target)
    result=dict(parentFile=str(src),parentSHA256=prior["fpkSha256"],oracleSHA256=sha(comparison),nativeInstalled=False)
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
        check(len(old_fpk)==10 and old_fpk[b.MOUNT]==prior["mtar"],"exact mounted parent member")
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
                      namedMotions=names,allPreviousMotionsAndSidecarsExact=True,unrelatedFpkMembers=9)
    except Exception as exc:
        result.update(status="HELD",error=str(exc));raise
    finally:
        result["converterCalls"]=runner.calls
        (target/(result_tag+"-SCENE-MOTIONS.PRIVATE.json")).write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    return result
if __name__=="__main__":
    result=build(*(Path(arg) for arg in sys.argv[1:]))
    print(result["status"],result["finalEntries"],result["fpkSha256"])
