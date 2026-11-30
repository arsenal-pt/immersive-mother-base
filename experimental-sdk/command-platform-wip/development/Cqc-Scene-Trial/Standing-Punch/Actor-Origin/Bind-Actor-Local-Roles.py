"""Bind real packed action endpoints and the independent DD world-space motion checks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


SOURCE = "18125907a791fa3022fb90cd5f51e930334be7b73819da5ac257b4e416f61ed4"
LOCAL = "7b7b03d12823b734fc9031ccac7326284551368af1e00935c59bb4ee2d880837"
READER = "eff66c5f5163a74ed78742a1be54082abb6fee565472f51b58ae8bfd32afe08c"
PLACEMENT = "ff8c239ec4fa120935e93cf5179c8bc666bba337df3d005891a145aef152b122"
PACKED = "a42a3024a2d34cab8c2c46257afd5383d65742cf3e63c05e41424a451a35fe3a"
ROLES = {"drill_lead","drill_partner","hold_punch","hold_recoil"}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def mounted_json(info, expected_sha):
    path = Path(info["path"])
    require(path.stat().st_size == info["bytes"] and sha(path) == info["sha256"] == expected_sha,
            "Input readback differs from its measurement")
    return json.loads(path.read_bytes())


def bind(base, bank_path, reader, proof_path, output):
    require(not output.exists(), "Use a fresh receipt directory")
    bank = json.loads(bank_path.read_bytes())
    require(bank["physicallyReopened"] and bank["registeredMotions"] == 1411 and bank["unchangedMotions"] == 1410
            and bank["physicalFpkMembers"] == 10 and bank["originalRegistrationOrderAndOffsetsPreserved"]
            and set(bank["physicalRoles"]) == ROLES, "Expected the independently reopened fixed-size bank")
    require(sha(proof_path) == PLACEMENT, "DD world-space comparison changed")
    measured = json.loads(proof_path.read_bytes())
    packed = mounted_json(measured["independentPackedVerification"], PACKED)
    motion = mounted_json(measured["readback"], "4d3a119d5fa71b195282fa1aff23fe86f6e9ca3bf8c0c60620e5f90b4e5b17de")
    absolute_slots = [1,9,13,16,19]
    require(measured["sourceSHA256"] == SOURCE and measured["candidate"]["sha256"] == LOCAL
            and sha(Path(measured["candidate"]["path"])) == LOCAL and measured["inclusivePoses"] == 305
            and measured["intervals"] == 304 and measured["changedAbsoluteSlots"] == absolute_slots
            and measured["unchangedOtherControls"] == 51 and measured["allYBytesPreserved"]
            and measured["rotationsTimingHeaderAndOffsetsPreserved"] and measured["unchangedLeadAndHolds"],
            "Expected a single rigid change of the horizontal coordinate system")
    require(packed["headerAndDescriptorsExact"] and packed["allOtherPackedBytesExact"]
            and packed["allYAndDurationBytesExact"] and packed["allKeyCountAndTimingUnchanged"]
            and packed["changedSlots"] == absolute_slots, "Changed channel or time outside the five absolute positions")
    metrics = measured["metricSummary"]
    # The feet and skeleton are compared in millimetres; the separate orientation diagnostic is retained below.
    require(metrics["maximumPerFrameRootTravelDifferenceMm"] == 0 and metrics["maximumBoneMm"] < .01
            and metrics["maximumWeightedSoleMm"] < .01 and metrics["maximumSoleHeightMm"] < .001,
            "Physical trajectory or floor contact changed")
    require(motion["bones"] == 96 and motion["posesPerBody"] == 305
            and len(measured["commandFrames"]) == 12 and {p["station"] for p in measured["commandFrames"]} == {1,2}
            and len(measured["endpointChecks"]) == 24,
            "Incomplete formation or skeleton comparison")
    require(measured["diagnostic"]["rootOnly"]["maximumWeightedSoleMm"] > 900,
            "Expected the contrasting result when the four IK positions are omitted")
    angle = measured["diagnostic"]["initialStrictAssertion"]
    require(angle["otherStrictBoundsPassed"] and angle["thresholdWasNotChangedToClaimPass"]
            and angle["measuredDegrees"] == metrics["maximumRotationDegrees"] > angle["rotationLimitDegrees"],
            "Retain the standalone orientation diagnostic")
    require(sha(reader.parent/"Shoes.dll") == READER, "Reviewed animation decoder was replaced")
    output.mkdir()
    parsed = output/"REOPENED-ACTION-ENDPOINTS.PRIVATE.json"
    bank_sha = sha(bank_path)
    common = base/"imb-stock-gun-counter-motion-20261120/inputs/soldier.trk"
    subprocess.run(["dotnet", str(reader), str(bank_path), bank_sha, str(common), str(parsed)],
                   cwd=output, check=True, timeout=60, stdin=subprocess.DEVNULL)
    roles = json.loads(parsed.read_bytes())
    for role in ROLES:
        source, target = roles["before"][role], roles["after"][role]
        physical = bank["physicalRoles"][role]
        require(source["sha256"] == physical["beforeSha"] and target["sha256"] == physical["afterSha"]
                and source["intervals"] == target["intervals"] == physical["intervals"]
                and source["virtualPath"] == target["virtualPath"] == measured["sourceBodies"][role]["virtualPath"],
                "Wrong input for " + role)
        if role != "drill_partner":
            require(source == target, "Unrelated role changed: " + role)
    orig, local = roles["before"]["drill_partner"], roles["after"]["drill_partner"]
    require(orig["sha256"] == SOURCE and local["sha256"] == LOCAL and local["bytes"] == 113648
            and local["firstRoot"] == measured["candidateFirstRootXYZ"]
            and local["lastRoot"] == measured["candidateLastRootXYZ"], "Decoded candidate and measured copy disagree")
    report = dict(schema=1, status="PRIVATE_ACTOR_LOCAL_ENDPOINTS_AND_TRAJECTORY_QUALIFIED", **roles,
                  coordinateConvention="Packed Soldier2 action-origin XYZ in metres, before entity translation and yaw. Y is vertical.",
                  bankReadbackSha256=bank_sha, bankReadback=str(bank_path), physicallyReopened=True,
                  physicalRoles=bank["physicalRoles"], decodedEndpointSha256=sha(parsed),
                  candidateFPK=bank["candidateFPK"], candidateMTAR=bank["candidateMTAR"],
                  poseAndBootReadback=str(proof_path), poseAndBootReadbackSha256=PLACEMENT,
                  independentPackedVerificationSha256=PACKED, worldPoseAndBootComparisonPassed=True,
                  coveredPoses=305, movementMetrics=metrics, originalOrientationDiagnostic=angle,
                  qualification="Spatial equivalence for a private matched-controller test. The provisional angular diagnostic remains failed.",
                  nativeGameplay=False, installed=False)
    dest = output/"ROLE-BINDINGS.PRIVATE.json"
    with dest.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
    print("Paired four decoded roles and two Command stations", sha(dest))


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ("base","bank_path","reader","proof_path","output"):
        cli.add_argument(key,type=Path)
    bind(**{k:v.resolve() for k,v in vars(cli.parse_args()).items()})
