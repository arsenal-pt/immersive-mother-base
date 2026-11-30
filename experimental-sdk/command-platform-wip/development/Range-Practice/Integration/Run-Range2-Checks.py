"""Verify the actual private loader, Lua syntax, normal IH hooks and inert overlay."""
from pathlib import Path
from types import ModuleType
import hashlib
import json
import sys
sys.path.insert(0, "G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/python-libs")
from lupa.lua51 import LuaRuntime

CASE = Path(__file__).resolve().parent
N = CASE.parent
OUT = CASE / "range.2"
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def plain(value):
    if hasattr(value, "items"):
        data = {key: plain(item) for key, item in value.items()}
        if data and set(data) == set(range(1, len(data) + 1)):
            return [data[i] for i in range(1, len(data) + 1)]
        return data
    return value

def main():
    receipt = CASE / "RANGE2-INTEGRATION-CHECKS.PRIVATE.json"
    if receipt.exists():
        raise RuntimeError("Refusing to overwrite evidence")
    install_path = OUT / "installer/install.py"
    installer = ModuleType("private_range2_loader")
    installer.__file__ = str(install_path)
    exec(compile(install_path.read_bytes(), str(install_path), "exec"), installer.__dict__)
    engine = installer.load_engine(OUT / "installer/transaction_engine.py")
    _, manifest, payload = installer.load_release(engine, OUT)
    assert len(payload) == 23
    lua = LuaRuntime(unpack_returned_tuples=True)
    assert lua.eval("_VERSION") == "Lua 5.1"
    parser = lua.eval("function(s) local f,e=loadstring(s); return f~=nil,e end")
    syntax = {}
    for target, body in payload.items():
        ok, error = parser(body.decode("utf-8-sig"))
        assert ok, (target, error)
        syntax[target] = sha(OUT / ("core/GameDir/" + target))
    pack_hook_path = CASE / "PINNED-IH-PACK-HOOK.PRIVATE.json"
    pack_hook = json.loads(pack_hook_path.read_text())
    assert pack_hook["gitBlobSHA1"] == "c103b61d0cf30a80a519fce5da8d5e74e8828bb9"
    parent = N / "imb-owned-range-board-controller-20261120"
    pm = json.loads((parent / "SOURCE-MANIFEST.PRIVATE.json").read_text())
    dispatch_path = parent / "PINNED-IH-DISPATCH.PRIVATE.json"
    assert sha(dispatch_path) == pm["files"][dispatch_path.name]["sha256"]
    dispatch = json.loads(dispatch_path.read_text())
    assert dispatch["gitBlobSHA1"] == "8be92a249a07c2fdf63b8aae4ec0e90b6c47dae3"
    lua.globals().moduleSource = payload["mod/modules/NlabOwnedRangeBoard.lua"].decode("utf-8")
    lua.globals().packHookSource = pack_hook["text"]
    lua.globals().eventRegistration = dispatch["registration"]["text"]
    lua.globals().eventDispatch = dispatch["dispatch"]["text"]
    behavior = plain(lua.execute((CASE / "Test-Inert-Range2.lua").read_text()))
    assert behavior["status"] == "PASS" and behavior["effectReads"] == behavior["resetRequests"] == 0
    result = {
        "status": "PASS_PRIVATE23_INERT_RANGE2", "luaVersion": "Lua 5.1",
        "actualInstallerLoadReleaseCalled": True, "loadedScriptCount": 23,
        "compiledScriptCount": len(syntax), "scriptSha256": syntax, "behavior": behavior,
        "manifestSha256": sha(OUT / "installer/package-manifest.json"),
        "packHookSource": {"path": str(pack_hook_path), "sha256": sha(pack_hook_path), "gitBlobSHA1": pack_hook["gitBlobSHA1"]},
        "eventDispatchSource": {"path": str(dispatch_path), "sha256": sha(dispatch_path), "gitBlobSHA1": dispatch["gitBlobSHA1"]},
        "fixtureSha256": sha(CASE / "Test-Inert-Range2.lua"), "runnerSha256": sha(Path(__file__)),
        "archiveAccess": False, "installed": False, "nativeAccepted": False,
    }
    receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "loadedScripts": 23,
                      "compiledScripts": len(syntax), "publicChecks": len(behavior["checks"]),
                      "effectReads": behavior["effectReads"], "resetRequests": behavior["resetRequests"],
                      "receiptSha256": sha(receipt)}))
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
