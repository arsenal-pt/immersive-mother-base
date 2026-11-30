"""Enable direct, verified role handoffs in the bounded paired-drill scheduler."""
from pathlib import Path
import argparse
import hashlib

PARENT = "8bbe8f8185df56b3fd7e659f16fd527190bd1a37313cea6a34c218d3c88bb710"
EDITS = [
    (" local kickScore=config.actionScore==\"kick_cycle\"",
     " local kickScore=config.actionScore==\"kick_cycle\"\n local continuousRoleRounds = config.continuousRoleRounds == true"),
    ("  if kickScore then\n   -- Continue on the first normal update after every current actor's own completion.",
     "  if kickScore or continuousRoleRounds then\n   -- Continue on the first normal update after every current actor's own completion."),
    ("  if kickScore and session.state==\"PLAYING\" and now>=session.phaseDeadline then",
     "  if (kickScore or continuousRoleRounds) and session.state==\"PLAYING\" and now>=session.phaseDeadline then"),
    ("  if ready then\n   if session.state==\"ALIGNING\"then",
     "  if ready then\n   if continuousRoleRounds then session.pendingActionHandoff = false end\n   if session.state==\"ALIGNING\"then"),
    ("     session.trainingEnded=now;session.Stop(\"complete\")\n    else session.state=\"RESTING\";session.restUntil=now+restSeconds;if kickScore then session.nextPoll=0 end end",
     "     session.trainingEnded=now;session.Stop(\"complete\")\n    elseif continuousRoleRounds and not session.yieldToMuster then\n     -- Both original commands have ended. Preserve the moving join only when\n     -- every participant passes the next round's ordinary alignment checks.\n     if not arrange(now) then return end\n     local aligned, problem = observe(\"align\")\n     if problem then session.Stop(problem)\n     elseif aligned then play(now) end\n    else session.state=\"RESTING\";session.restUntil=now+restSeconds;if kickScore then session.nextPoll=0 end end"),
]

def build(parent, output):
    raw = parent.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PARENT:
        raise ValueError("Expected the verified scene.16 session module")
    eol = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for original, updated in EDITS:
        if text.count(original) != 1:
            raise ValueError("Session source changed at an expected edit")
        text = text.replace(original, updated)
    result = text.replace("\n", eol).encode("utf-8")
    if output.exists():
        if output.read_bytes() != result:
            raise FileExistsError(output)
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            stream.write(result)
    print(output.name, hashlib.sha256(result).hexdigest())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.parent, args.output)
