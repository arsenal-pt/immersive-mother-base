"""Run the four-soldier partner-facing regression against a private package's actual Lua modules."""
import argparse
import json
from pathlib import Path
import sys

def run(package, override, lua_libs):
    sys.path.insert(0, str(lua_libs))
    from lupa.lua51 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    base = package / "core/GameDir/mod/nlab"

    def read_module(name):
        if Path(name).name != name or not name.endswith(".lua"):
            raise ValueError(name)
        source = override / name if override and (override / name).is_file() else base / name
        return source.read_text(encoding="utf-8-sig")

    lua.globals().read_module = read_module
    suite = Path(__file__).with_name("Test-Cqc-Facing.lua")
    result = lua.execute(suite.read_text(encoding="utf-8"))
    planner = lua.execute(read_module("CqcTrainingPlan.lua"))
    heading = planner["StanceHeading"]
    point = lambda x, y, z: lua.table_from(dict(x=x, y=y, z=z))
    origin = point(0,0,0)
    import math
    for dx,dz,correct in [(0,1,0),(1,0,math.pi/2),(0,-1,math.pi),(-1,0,-math.pi/2),
                           (-3,4,math.atan2(-3,4))]:
        assert math.isclose(heading(origin,point(dx,7,dz)),correct,abs_tol=1e-10)
    for bad in [point(0,5,0),point(math.nan,0,1),point(4,0,math.inf)]:
        assert not lua.eval("function(fn,a,b) return (pcall(fn,a,b)) end")(heading,origin,bad)
    fields = ("round", "station", "actor", "role", "heading")
    rows = [{k: result["coverage"][i][k] for k in fields}
            for i in range(1,len(result["coverage"])+1)]
    return {"lua":lua.eval("_VERSION"), "rounds":result["rounds"], "cycles":result["cycles"],
            "reciprocalDirectionChecks":result["directions"], "geometryChecks":8,
            "coverage":rows, "nativeGameplay":False}

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package",type=Path)
    parser.add_argument("--lua-libs",type=Path,required=True)
    parser.add_argument("--override",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    result=run(args.package,args.override,args.lua_libs)
    data=json.dumps(result,indent=2)+"\n"
    if args.output:
        args.output.write_text(data,encoding="utf-8")
    print(data)
