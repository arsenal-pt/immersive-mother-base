"""Verify staff identities in the ordinary-soldier counter after the live JSON writer has run."""
import hashlib
from pathlib import Path
import re
import runpy


MOTION_REVIEWER = "892cca2d1c6643b7a1c33bcba3c1ec9318a834d5676e225450c50dd59610d743"


def staff_id(identity):
    match = re.fullmatch(r"mb_staff_([1-9][0-9]{0,15})", identity) if isinstance(identity, str) else None
    if match is None or int(match[1]) > 2**53 - 1:
        raise ValueError("Expected an ordinary native staff identity")
    return int(match[1])


def verify_numeric_id(row):
    expected = staff_id(row["identity"])
    if type(row.get("staff")) is not int or row["staff"] != expected:
        raise ValueError("The published staff number differs from the soldier's stable identity")


def bind(profile_path, project, motion_source=None):
    source = Path(motion_source) if motion_source else Path(__file__).with_name("Review-Counter-Motion.py")
    if hashlib.sha256(source.read_bytes()).hexdigest() != MOTION_REVIEWER:
        raise ValueError("The movement reviewer changed")
    motion = runpy.run_path(str(source))["bind"](profile_path, project)

    def capture_original(active, epoch):
        roster = motion.capture_original(active, epoch)
        for row in active["participants"]:
            staff_id(row["identity"])
            if row.get("staff") is not None:
                verify_numeric_id(row)
        return roster

    def review(last, epoch, original=None):
        result = motion(last, epoch, original)
        count = 0
        for station in last["pairSessions"]:
            events = station["last"]["forwardGun"]
            for row in (*events["routes"].values(), *events["starts"], *events["ends"]):
                verify_numeric_id(row)
                count += 1
        if count != 164:
            raise ValueError("Missing a staff identity from the four arrivals or 160 motion events")
        result["exactStaffFields"] = count
        return result

    review.capture_original = capture_original
    return review
