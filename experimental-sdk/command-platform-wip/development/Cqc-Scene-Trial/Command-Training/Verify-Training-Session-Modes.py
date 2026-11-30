"""Verify all three Command drill record formats without dispatching anything to the game."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(observer, previous_observer, kick_fixtures, kick_expected, punch_fixtures, grounded_fixture, output):
    current = runpy.run_path(str(observer))
    previous = runpy.run_path(str(previous_observer))
    controller = current["VERSION"]
    new_review = current["terminal_reviewer"]
    prior_review = previous["review_terminal"]
    if current["PACKAGES"] != previous["PACKAGES"]:
        raise ValueError("Installed archive and package selection changed")
    ground = json.loads(grounded_fixture.read_bytes())
    punch = json.loads(punch_fixtures.read_bytes())["cases"]["animated_root"]
    for mode, packet, epoch in (("grounded_counter", ground, ground["epoch"]),
                                ("punch_counter", punch, punch["rehearsal"]["ends"][0]["epoch"])):
        if new_review(mode, controller)(packet, epoch) != prior_review(packet, mode, epoch, controller):
            raise ValueError("Previous session evidence changed for " + mode)
    packets = json.loads(kick_fixtures.read_bytes())["cases"]
    expected = json.loads(kick_expected.read_bytes())["validSessions"]
    review = new_review("kick_cycle", controller)
    for name, valid in expected.items():
        last = packets[name]
        actual = review(last, last["rehearsal"]["ends"][0]["epoch"])
        if actual != valid or len(actual["receiverHandoffsForVisualReview"]) != 24:
            raise ValueError("The native recorder lost a checked kick transition")
    for technique, profile in (("kick_cycle", kick_expected), ("unknown", None)):
        try:
            new_review(technique, controller, profile)
        except ValueError:
            continue
        raise ValueError("An unrelated profile or command was accepted")
    result = dict(status="THREE_TRAINING_MODES_VERIFIED_OFFLINE",sceneVersion="1.0.0-scene.11",gameTouched=False,
                  observerSHA256=digest(observer), earlierObserverSHA256=digest(previous_observer), kickTestsSHA256=digest(kick_expected),
                  oldPunchAndGroundedOutputsExact=True, kickSessionsMatched=len(expected), receiverCutsEach=24,
                  wrongProfileAndUnknownTechniqueRejected=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(result["status"],len(expected),"kick sessions accepted through the live recorder's selected callback")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("observer","previous_observer","kick_fixtures","kick_expected","punch_fixtures","grounded_fixture","output"):
        parser.add_argument(name,type=Path)
    verify(**vars(parser.parse_args()))
