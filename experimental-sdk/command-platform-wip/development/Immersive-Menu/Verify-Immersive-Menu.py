"""Verify the add-on with the installed Infinite Heaven menu code under Lua 5.1."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

BOOT = '''function noop() end
InfCore={Log=noop,LogFlow=noop,PrintInspect=noop,paths={mod=modRoot}}
function InfCore.GetStringRef(ref)
  local module,key=ref:match("^([%w_]+)%.([%w_]+)$")
  return _G[module] and _G[module][key],key,module
end
InfUtil={ClearTable=function(t) for k in pairs(t)do t[k]=nil end end}
Tpp={IsTypeTable=function(v)return type(v)=="table"end,IsTypeFunc=function(v)return type(v)=="function"end}
Ivars={};ivars={enableIHExt=0,cameraMode=0};IvarProc={IsIvar=function()return false end}
InfMain={};InfButton={};GameObject={NULL_ID=65535,GetGameObjectId=noop,SendCommand=noop}
InfLangProc={LangString=function(k)return k end};InfLang={eng={},help={eng={}}}
InfMenu={menuOn=false,MenuOff=function()InfMenu.menuOn=false end};InfModules={};IHH={}
-- MGSV's stock Lua line iterator called the native CRT line reader during IH startup.
-- Exercise the whole-file path already used by NpcLife to read its command file.
local standardOpen=io.open
capabilityReads=0
capabilityCloses=0
io.open=function(path,mode)
  local file,err=standardOpen(path,mode)
  if not file or path~=modRoot.."modules/NpcLife.lua" then return file,err end
  return {
    lines=function()error("Native startup regression: NpcLife capability input used a line iterator")end,
    read=function(_,format)
      assert(format=="*a","Capability input requires a whole-file read")
      capabilityReads=capabilityReads+1
      return file:read(format)
    end,
    close=function()
      capabilityCloses=capabilityCloses+1
      return file:close()
    end,
  }
end
function register(name,source)
  local module=assert(loadstring(source,"@"..name..".lua"))()
  module.name=name;_G[name]=module;table.insert(InfModules,module)
end'''
BUILTINS = ("InfMenuDefs", "InfMenuCommands", "InfMBStaff")
CORE = ("NpcTraining", "NpcLife")
OPTIONAL = ("NpcStaffControl", "NlabActionRecorder")

def interpreter(libraries, platform, game, addon, optional=True):
    sys.path.insert(0, str(libraries))
    from lupa.lua51 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().modRoot = platform.as_posix() + "/"
    lua.execute(BOOT)
    sources = {}

    def text(path):
        data = path.read_bytes()
        sources[str(path)] = hashlib.sha256(data).hexdigest()
        return data.decode("utf-8-sig")

    for names, folder in ((BUILTINS, game/"modules"), (CORE, platform/"modules"),
                          (OPTIONAL if optional else (), game/"modules"), (("ImbActivities",), addon.parent)):
        for name in names:
            lua.globals().register(name, text(folder / (name+".lua")))
    original = text(game/"modules/InfMenu.lua")
    start = original.index("function this.GetOptionFromRef(optionRef)")
    end = original.index("\nend", start) + 4
    lua.execute("local this=InfMenu\n" + original[start:end], name="@InfMenu.GetOptionFromRef")
    lua.execute("""
      register("OtherAddon",[[return {registerMenus={"otherMenu"}, otherMenu={
        parentRefs={"InfMenuDefs.inMissionMenu"},options={}}}]])
      table.insert(NpcLife.npcLifeMenu.parentRefs,"OtherAddon.otherMenu")
      InfMenuDefs.PostAllModulesLoad()
      assert(capabilityReads==1 and capabilityCloses==1,"Expected one closed whole-file capability read")
    """)
    return lua, sources

def exercise(libraries, platform, game, addon, optional, expected_gun):
    lua, sources = interpreter(libraries, platform, game, addon, optional)
    lua.globals().expectedGun = int(expected_gun)
    lua.globals().expectedOptional = int(optional)
    cases = lua.execute((addon.parent/"Exercise-Immersive-Menu.lua").read_text(encoding="utf-8"), name="@Menu-exercise")
    return {"checks": list(cases.values()), "sha256": sources}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("libraries","game","candidate","output"):
        parser.add_argument("--"+arg, type=Path, required=True)
    parser.add_argument("--scene23", type=Path, help="Archived scene.23 mod directory when the game has been upgraded")
    args = parser.parse_args()
    addon = Path(__file__).resolve().with_name("ImbActivities.lua")
    results = {}
    for label, platform, gun in (("scene23", args.scene23 or args.game, False), ("scene25", args.candidate, True)):
        for optional in (True, False):
            key = label + ("_with_tools" if optional else "_core_only")
            results[key] = exercise(args.libraries, platform, args.game, addon, optional, gun)
    data = {"nativeGameplay": False, "results": results, "menuSHA256": hashlib.sha256(addon.read_bytes()).hexdigest()}
    args.output.write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")
    print({key:len(result["checks"]) for key,result in results.items()})

if __name__ == "__main__":
    main()
