"""Build only the opt-in private session copy; never deploys or enables a provider."""
from pathlib import Path
import argparse
import difflib
import json
import hashlib

CASE = Path(__file__).resolve().parent
BASELINE_SHA = "0668b8991e4ea4b75579d9b8b38329f78c4e7adf7f5e71e5e9eb02b99538e232"


def build(baseline=None, destination=None, difference=None):
    baseline = Path(baseline or CASE / "baseline/CqcDrillSession.lua")
    target = Path(destination or CASE / "candidate/CqcDrillSession.lua")
    difference = Path(difference or CASE / "CqcDrillSession.patch")
    assert baseline.resolve() != target.resolve(), "Never overwrite the baseline"
    original = baseline.read_bytes()
    assert hashlib.sha256(original).hexdigest() == BASELINE_SHA
    text = original.decode("utf-8-sig").replace("\r\n", "\n")
    before = text

    def change(old, new):
        nonlocal text
        assert text.count(old) == 1, "Exact source anchor changed"
        text = text.replace(old, new)

    change(' local kickScore=config.actionScore=="kick_cycle"',
        ' local kickScore=config.actionScore=="kick_cycle"\n'
        ' local gunScore=config.actionScore=="gun_counter_10"\n'
        ' local scored=kickScore or gunScore\n'
        ' local actionCount=gunScore and 10 or 4')
    change('assert(config.actionScore==nil or kickScore and config.rehearsalRounds==4,"unknown action score")',
        'assert(config.actionScore==nil or scored and config.rehearsalRounds==4,"unknown action score")')
    change(' local roster={};for _,a in ipairs(actors)',
        ' if gunScore then\n'
        '  assert(not technique and not continuousRoleRounds and not config.singleRehearsal\n'
        '   and plan.mode=="parallel" and #plan.rounds==2,"gun score requires complete fixed parallel cycles")\n'
        ' end\n'
        ' local roster={};for _,a in ipairs(actors)')
    change(' local restSeconds=config.restSeconds or 1;local trainingSeconds=config.trainingSeconds or 300',
        ' local restSeconds=config.restSeconds or 1;local trainingSeconds=config.trainingSeconds or 300\n'
        ' if gunScore then assert(restSeconds==0,"gun score requires zero rest") end')
    change('  session.round=((session.roundSerial-1)%#plan.rounds)+1\n  session.actionIndex=kickScore and 1 or nil',
        '  session.round=gunScore and 1 or ((session.roundSerial-1)%#plan.rounds)+1\n'
        '  session.actionIndex=scored and 1 or nil')
    change('  if kickScore or continuousRoleRounds then', '  if scored or continuousRoleRounds then')
    change(' local function play(now)\n  session.pendingActionHandoff=false',
        ' local function play(now)\n'
        '  if gunScore then\n'
        '   -- Planner round1 remains the physical A/B assignment throughout both source rounds.\n'
        '   session.actionScore="gun_counter_10"\n'
        '   session.sourceRound=session.actionIndex<=5 and 1 or 2\n'
        '   session.sourceRoundSerial=(session.roundSerial-1)*2+session.sourceRound\n'
        '  end\n'
        '  session.pendingActionHandoff=false')
    change(' function session.Tick(now)',
        ' local function nextGunCycle(now)\n'
        '  -- Keep the same leases, physical references and port; no new Arrange or hold.\n'
        '  session.roundSerial=session.roundSerial+1\n'
        '  session.round=1;session.actionIndex=1\n'
        '  session.commands={};session.ends={}\n'
        '  play(now)\n'
        ' end\n'
        ' function session.Tick(now)')
    change('   if now>=session.restUntil and not session.yieldToMuster then arrange(now)end',
        '   if now>=session.restUntil and not session.yieldToMuster then\n'
        '    if gunScore then nextGunCycle(now) else arrange(now) end\n'
        '   end')
    change('  if (kickScore or continuousRoleRounds) and session.state=="PLAYING" and now>=session.phaseDeadline then',
        '  if (scored or continuousRoleRounds) and session.state=="PLAYING" and now>=session.phaseDeadline then')
    change('   elseif kickScore and session.actionIndex<4 then\n    session.actionIndex=session.actionIndex+1',
        '   elseif scored and session.actionIndex<actionCount then\n'
        '    if gunScore and session.actionIndex==5 then\n'
        '     -- Only the paired completed phase5 earns the first genuine source round.\n'
        '     session.completedRounds=session.completedRounds+1\n'
        '     session.completedCycles=math.floor(session.completedRounds/#plan.rounds)\n'
        '    end\n'
        '    session.actionIndex=session.actionIndex+1')
    change('    elseif continuousRoleRounds and not session.yieldToMuster then',
        '    elseif gunScore then\n'
        '     if session.yieldToMuster then\n'
        '      -- Yield after the complete physical cycle; its owner performs ordinary release.\n'
        '      session.state="RESTING";session.restUntil=now;session.nextPoll=0\n'
        '     else nextGunCycle(now) end\n'
        '    elseif continuousRoleRounds and not session.yieldToMuster then')
    output = text.replace("\n", "\r\n") if b"\r\n" in original else text
    expected = output.encode("utf-8")
    already_matching = target.exists()
    if already_matching:
        assert target.read_bytes() == expected, "Existing output is not this exact candidate"
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(expected)
    patch = "".join(difflib.unified_diff(before.splitlines(True),text.splitlines(True),fromfile="scene.23/CqcDrillSession.lua",tofile="private-gun-score/CqcDrillSession.lua"))
    patch_bytes = patch.encode("utf-8")
    if difference.exists():
        assert difference.read_bytes() == patch_bytes, "Existing diff changed"
    else:
        difference.parent.mkdir(parents=True, exist_ok=True)
        with difference.open("xb") as stream:
            stream.write(patch_bytes)
    print(json.dumps({"sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "output": str(target), "alreadyMatching": already_matching}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--diff", type=Path)
    args = parser.parse_args()
    build(args.baseline, args.output, args.diff)
