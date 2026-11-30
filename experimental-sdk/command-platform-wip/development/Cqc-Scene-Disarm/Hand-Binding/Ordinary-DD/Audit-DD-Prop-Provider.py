"""Read-only, pinned source audit; does not execute Lua or call the game.
Replay: python -B Audit-DD-Prop-Provider.py (prints JSON, writes nothing).
"""
from pathlib import Path
import hashlib, json, re
C = Path(r"C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e")
BASE = C / "imb-receiver-integration-20261119/scene.13/core/GameDir/mod"
PINS = {
 "modules/NpcLife.lua": "52d5bd9ad1b8682543ac2027369ca25cd051b80e9f813ae0a32395ec2159d69a",
 "modules/NpcSoldiers.lua": "44a3e768e5a8536560bf53d9bbf91591ab5ef69b2442425139cf934a8e5aab57",
 "modules/NpcTraining.lua": "75cb1fc3eb06135a14d5d8c46c6b68cd3e5907343cc183295338eb77df1cb529",
 "nlab/NativeCqcTraining.lua": "c409eedc12eed09461344bac1df6bac0e4eca532254431702191e7b2a56dd61f",
}
OLD = {
 "stock-counter-prop-binding-20261118/CLOSED-PROP-HANDOFF.PRIVATE.json": "ae6fb40be9ac83eb0ba8d42c35f65881cbf9f21bff6baed042b09fa295a1849c",
 "imb-cutscene-prop-event-20261119/TWO-PROP-EVENTS.PRIVATE.json": "8617afa886bd749d871aacb5e4f5527154218a7dab8e34cce31350f67ad8d9dd",
}
def audit():
    sources, texts, total = [], {}, 0
    for rel, pin in PINS.items():
        p = BASE / rel; raw = p.read_bytes(); total += len(raw)
        assert total <= 2*1024*1024, "source read cap"
        assert hashlib.sha256(raw).hexdigest() == pin, "source changed: " + rel
        text = raw.decode("utf-8-sig"); texts[rel] = text
        ids = sorted(set(re.findall(r"\{\s*id\s*=\s*['\"]([^'\"]+)['\"]", text)))
        sources.append(dict(path=str(p), bytes=len(raw), sha256=pin, literalTableIdStrings=ids))
    for rel, pin in OLD.items():
        raw = (C / rel).read_bytes(); total += len(raw)
        assert hashlib.sha256(raw).hexdigest() == pin, "prior closed receipt changed"
    n = texts["nlab/NativeCqcTraining.lua"]
    s = texts["modules/NpcSoldiers.lua"]
    t = texts["modules/NpcTraining.lua"]
    acquire = n[n.index("port.Acquire=function"):n.index("port.Arrange=function")]
    release = n[n.index("port.Release=function"):n.index("port.Release=function")+4500]
    capture = n[n.index("port.Capture=function"):n.index("port.Acquire=function")]
    checks = {
      "existingOrdinarySoldierDiscovery": "GetGameObjectId('TppSoldier2',name)" in s and "existing=true" in s,
      "currentProviderOnlyFourLifeActionKinds": all("action.kind=="+x in s for x in ["'roam'", "'move'", "'hold'", "'nativeDuty'"]),
      "captureRecordsEquipIdNotFovaOrProp": 'id="GetCurrentEquipId"' in capture and not re.search("fova|instanceName|modelName|attach",capture,re.I),
      "conditionalEquipmentSuppression": 'type(saved.equip)=="number"and saved.equip>0' in acquire and 'id="SetUnarmed",enabled=true' in acquire,
      "ownedCleanupUnsuppressesOnlyWhenTouched": 'if a.unarmedTouched then' in release and 'id="SetUnarmed",enabled=false' in release,
      "cleanupHasIdentityAndBothOwnershipGates": all(x in release for x in ['actor==a.logicalActor','saved.identity==identity','actor.activityOwner==epoch','if not leaseOwned then']),
      "noFovaEquipAssignmentInCurrentNativeAdapter": not re.search(r'id=["\'](?:ChangeFova|SetEquipId|SetWearEquip)["\']',n),
      "separateFixedLabFovaExample": 'bodyId=TppEnemyBodyId.dds3_main0_v00' in t and 'function this.SetupActors(now)' in t,
    }
    assert all(checks.values()), checks
    return dict(schema="ordinary-dd-prop-source-audit-v1",status="SOURCE_BOUNDARY_NO_QUALIFIED_PROP_LIFECYCLE",sourceAssertions=checks,sources=sources,actualAuditReadBytes=total,
      nativeExecuted=False,luaExecuted=False,modelAttached=False,visibleTransferVerified=False,
      limitations=["Literal/static source audit, not Lua behavioral execution or engine command acceptance.","SetUnarmed(false) is not an exact restore of an independently captured prior unarmed/FOVA/prop state.","A fixed lab ChangeFova example is not a reversible FOVA lifecycle for enrolled MB staff.","No engine-wide absence claim follows from these four files or the cached SetAttach search."])
if __name__ == "__main__":
    print(json.dumps(audit(),indent=2))
