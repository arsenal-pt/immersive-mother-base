"""Parameterize the two verified four-person reviewers for their real two-person child sessions."""
from pathlib import Path
import hashlib
import sys


def make(parent, dest):
    dest.mkdir(parents=True, exist_ok=True)
    def write(source, expected_before, target, expected_after, edits):
        data = (parent/source).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected_before:
            raise ValueError("Historical session reviewer changed: "+source)
        s = data.decode("utf8").replace("\r\n","\n")
        for before, after, *counts in edits:
            count = counts[0] if counts else 1
            if s.count(before) != count:
                raise ValueError("Unexpected reviewer input: "+before)
            s = s.replace(before,after)
        raw = s.encode()
        if hashlib.sha256(raw).hexdigest() != expected_after:
            raise ValueError("Generated reviewer differs: "+target)
        f=dest/target
        compile(raw,str(f),"exec")
        if f.exists():
            if f.read_bytes() != raw:
                raise FileExistsError(f)
        else:
            with f.open("xb") as stream:
                stream.write(raw)

    write("Review-Walked-Punch-Session.py","37539a6588fbe181a895bd9b4e05513615d4fe83d3c9dc1c9b4c106dffc2537a",
          "Review-Station-Punch.py","95bccf0f98ad9f26795710b27c0cd27ba08ea7e3a1d754c79ded2dbdf9867884",[
        ("def terminal_evidence(last, technique, epoch, controller=None):",
         'def terminal_evidence(last, technique, epoch, controller=None, *, local_pair=False):\n'
         '    slots = (1,) if local_pair else (1, 2)\n    people = 2 * len(slots)\n'
         '    if local_pair and (technique != "punch_counter" or controller != WALKED_CONTROLLER):\n'
         '        raise ValueError("Local station evidence requires the walked standing punch.")'),
        ("did not finish and release all four soldiers.","did not finish and release its soldiers."),
        ("count*4:","count*people:"),("slot in (1,2) and","slot in slots and"),
        ("for slot in (1,2):","for slot in slots:"),
        ("len({a[n] for a in personnel.values()}) != 4","len({a[n] for a in personnel.values()}) != people"),
        ("Four independent staff identities are required.","The station roster must contain distinct staff identities."),
        ("len(unique) != 4","len(unique) != people"),("dict(people=4,stations=2,","dict(people=people,stations=len(slots),")])
    write("Review-Kick-Session.py","61170ea1713efc0a151c8935a03aaa8d75b72ca3cf4044172a6aa16b8bfe8bcb",
          "Review-Station-Kick.py","b29598c03bfddd28f50026cfeb9a683e7d92d44f50aabcb434dcf1b610bee3c8",[
        ("def review(last, epoch, profile):",
         "def review(last, epoch, profile, *, local_pair=False):\n"
         "    slots = (1,) if local_pair else (1, 2)\n    people = 2 * len(slots)\n"
         "    action_count, swap_count = people * 16, people * 3"),
        ("== 64 and len(returns) == 12","== action_count and len(returns) == swap_count"),
        ("== 64 and len(hold_by) == 12","== action_count and len(hold_by) == swap_count"),
        ("Expected eight partner actions per pair per round and twelve role swaps","Incomplete four-round kick sequence or role swaps"),
        ("slot in (1, 2) and","slot in slots and"),("for slot in (1, 2):","for slot in slots:"),
        ("len(staff) == 4","len(staff) == people"),
        ("for v in staff.values()}) == 4","for v in staff.values()}) == people",2),
        ("Four distinct ordinary staff are required","Each slot requires two distinct ordinary staff"),
        ('len(last["participants"]) == 4','len(last["participants"]) == people'),
        ("dict(actors=4, stations=2,","dict(actors=people, stations=len(slots),")])

if __name__ == "__main__":
    make(*map(Path,sys.argv[1:]))
