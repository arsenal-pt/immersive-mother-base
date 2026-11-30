"""Replay the normal standing-punch command from a staged release with forward-motion controls from the original pair."""
from pathlib import Path
import hashlib
import json
import runpy
import sys


def verify(package, route_map, tools, harness, facing, opening, reply, returns, libraries, kick_tools, output):
    manifest = json.loads((package / "installer/package-manifest.json").read_bytes())
    if manifest["version"] != "1.0.0-scene.13" or len(manifest["files"]) != 21:
        raise ValueError("Unexpected release payload")
    for row in manifest["files"]:
        source = package / row["source"]
        if hashlib.sha256(source.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Staged file differs from the release manifest: " + row["source"])
    captured = {}
    json_table = runpy.run_path(str(kick_tools / "Capture-Kick-Session-Fixtures.py"))["to_json"]
    def observe(name, terminal):
        if name in captured:
            raise ValueError("Repeated terminal packet for " + name)
        captured[name] = json_table(terminal)
    runner = runpy.run_path(str(tools / "Test-Walked-Punch-Routes.py"))["main"]
    result = output / "RELEASE-PUNCH-ROUTES.PRIVATE.json"
    runner(package, route_map, harness, facing, opening, reply, returns, libraries, result, terminal_sink=observe)
    outcomes = json.loads(result.read_bytes())
    if "animated_root" not in captured or len(outcomes["cases"]) != 3:
        raise ValueError("Missing normal-route comparisons or nominal session")
    packet = dict(version=manifest["version"], simulatedEngine=True, cases=captured)
    with (output / "RELEASE-PUNCH-TERMINALS.PRIVATE.json").open("x", encoding="utf-8") as dest:
        json.dump(packet, dest, separators=(",", ":"))
    print("Fresh Lua command cases", list(outcomes["cases"]), "captured terminal events", list(captured))


if __name__ == "__main__":
    verify(*(Path(value).resolve() for value in sys.argv[1:]))
