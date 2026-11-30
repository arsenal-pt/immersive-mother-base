"""Capture the paired kick histories from the normal named-route test using real Lua 5.1."""
import argparse
import json
from pathlib import Path
import runpy


SCENARIOS = {
    "animated_root", "role_mark", "section_entry", "staggered_callbacks", "asymmetric_arrival",
    "translated_arrival", "narrow_arrival", "missing_end", "foreign_owner",
}


def to_json(value):
    if not hasattr(value, "items"):
        return value
    items = list(value.items())
    keys = {key for key, _ in items}
    if keys == set(range(1, len(keys)+1)):
        return [to_json(value[key]) for key in range(1, len(keys)+1)]
    return {key: to_json(v) for key, v in items}


def capture(candidate, routes, phases, facing, libraries, previous_summary, summary, output):
    manifest = json.loads((candidate/"installer/package-manifest.json").read_bytes())
    cases = {}

    def collect(name, packet):
        if name in SCENARIOS:
            cases[name] = to_json(packet)

    runner = runpy.run_path(str(Path(__file__).with_name("Test-Walked-Training-Routes.py")))["main"]
    runner(candidate, routes, phases, facing, libraries, summary, terminal_sink=collect)
    results = json.loads(summary.read_bytes())
    previous = json.loads(previous_summary.read_bytes())
    if results != previous or len(results["scenarios"]) != 15 or set(cases) != SCENARIOS:
        raise ValueError("The earlier fifteen outcomes or the selected event histories differ")
    packet = dict(simulatedEngine=True, version=manifest["version"], unchanged15Outcomes=True, cases=cases)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(packet, handle, separators=(",", ":"))
    print(len(cases), "complete event histories captured from fifteen named-route scenarios")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("candidate", "routes", "phases", "facing", "libraries", "previous_summary", "summary", "output"):
        parser.add_argument(key, type=Path)
    capture(**vars(parser.parse_args()))
