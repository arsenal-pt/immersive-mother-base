"""Build the scene.25 recording entry point with per-station return-to-patrol evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy


HANDOFF = "89230367f5eb97b2350448458d76eee29b397d7ad318cffbdd66500b75b95b4f"
RECORDER = "2c951c31c17cf340b0507dacd7561fb3691bfa1cf99f86c31e10e35d6da95c3b"


def checked(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Different input at " + str(path))
    return data


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected recorder section " + old[:90])
    return text.replace(old, new)


def build(original, destination):
    manifest = json.loads(checked(original/"HANDOFF-VERIFIED.PRIVATE.json", HANDOFF))
    for name, signature in manifest["files"].items():
        checked(original/name, signature)
    text = checked(original/"Observe-Forward-Counter.py", RECORDER).decode("utf-8-sig")
    motion_file = Path(__file__).resolve().with_name("counter_patrol_motion.py")
    signature = hashlib.sha256(motion_file.read_bytes()).hexdigest()
    text = change(text, "ROOT = Path(__file__).resolve().parent", f"ROOT = Path({original.resolve().as_posix()!r})")
    text = change(text, "def bind_review():",
        f"motion = load_checked(Path({motion_file.as_posix()!r}), {signature!r})\n\n\ndef bind_review():")
    text = change(text, "    arm_original = None", "    patrol_stations = motion['StationReturns']()\n    arm_original = None")
    text = change(text, "                    frame = dict(seconds=", """                    if version == "1.0.0-scene.25":
                        patrol_stations.observe(a, epoch, return_roster, patrol["observed_positions"](state, return_roster), tick, time.monotonic()-t0)
                    frame = dict(seconds=""")
    text = change(text, '                        result["terminal"] = last\n',
        '                        result["terminal"] = last\n                        patrol_stations.observe(last, epoch, return_roster, patrol["observed_positions"](state, return_roster), tick, terminal_seen-t0)\n')
    text = change(text, 'tracks["follow_patrol"](patrol["film_patrol_return"],',
        'motion["follow_motion"](tracks["follow_patrol"], patrol["film_patrol_return"], stations=patrol_stations,')
    text = change(text, 'result["status"] = return_status(result["patrolReturn"])',
        'result["status"] = motion["movement_status"](return_status, result["patrolReturn"])')
    compile(text, str(destination), "exec")
    with destination.open("x", encoding="utf-8", newline="\n") as out:
        out.write(text)
    reread = runpy.run_path(str(destination))
    if reread["PACKAGE"].as_posix() != manifest["package"] or reread["CASE"].as_posix() != manifest["case"]:
        raise ValueError("Generated recorder changed the trial package or native case")
    return hashlib.sha256(destination.read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(build(args.original, args.destination))
