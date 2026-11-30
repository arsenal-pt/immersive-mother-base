"""Compare only the named MTAR header/table key ranges; do not read body payloads."""
from pathlib import Path
import hashlib
import ast
import json
import struct

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parent
HEADER = struct.Struct("<IIHHHHHHIQ")
ROW = struct.Struct("<QIHHHHHHII")
PARSER = PRIVATE / "motherbase-training-repair-20261026/neutral-alias-r2/private-package-sc2-source/Build-Private-Alias-Package.py"
PARSER_SHA = "312d3e097ed36037bb31f3a0e13678b2397e628cba54cb78410af7186e92d48b"
parser_bytes = PARSER.read_bytes()
assert hashlib.sha256(parser_bytes).hexdigest() == PARSER_SHA
parsed = ast.parse(parser_bytes)
HEADER_KEYS = ast.literal_eval(next(node.value for node in parsed.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "HEADER_KEYS" for target in node.targets)))

def require(value, message):
    if not value:
        raise ValueError(message)

def table(path, count):
    path = Path(path)
    with path.open("rb") as stream:
        header = stream.read(HEADER.size)
        rows = stream.read(count * ROW.size)
    require(len(header) == 32 and len(rows) == count * 32, "Named bounded table")
    fields = dict(zip(HEADER_KEYS, HEADER.unpack(header)))
    require(fields["fileCount"] == count and fields["flags"] & 0x1000, "Accepted exact MTAR fileCount/flags mapping")
    keys = [ROW.unpack_from(rows, index * 32)[0] for index in range(count)]
    require(len(set(keys)) == count, "Unique raw registration keys")
    return dict(path=str(path), fileBytes=path.stat().st_size,
                readBytes=32 + len(rows), headerFields=fields,
                tableSha256=hashlib.sha256(rows).hexdigest(),
                keySequenceSha256=hashlib.sha256(b"".join(struct.pack("<Q", key) for key in keys)).hexdigest(),
                keys=keys)

def main():
    raw = (HERE / "b/ARM-BANK-BUILD.PRIVATE.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == "b9bbf91b6dd244e6e700b9cd3dd34df5d6dd11ce6e661d952a4cc559ca694038",
            "Closed raw bank build pin")
    bank = json.loads(raw)
    parent_path = PRIVATE / "imb-toe-integration-20261119/bank-scene15/s_fpk/Assets/tpp/motion/mtar/soldier2/Soldier_common.mtar"
    before = table(parent_path, 1403)
    after = table(bank["candidateMtar"]["path"], 1411)
    old = before["keys"]
    current = after["keys"]
    old_set = set(old)
    added = {int(row["key"], 16): row["path"] for row in bank["appendedNames"]}
    require(set(current) == old_set | set(added) and not (old_set & set(added)), "Exact original plus eight keys")
    relative = [key for key in current if key in old_set]
    positions = {key: index for index, key in enumerate(current)}
    changed = [{"key":hex(key), "parentOrdinal":index, "candidateOrdinal":positions[key]}
               for index, key in enumerate(old) if index != positions[key]]
    new_rows = [{"key":hex(key), "candidateOrdinal":positions[key], "path":name}
                for key, name in added.items()]
    report = dict(
        status="CLOSED_RAW_TABLE_ORDER_QUALIFICATION",
        sourceBuildReceiptSHA256="b9bbf91b6dd244e6e700b9cd3dd34df5d6dd11ce6e661d952a4cc559ca694038",
        acceptedParserSHA256=PARSER_SHA,
        parent=before, candidate=after,
        parentUnsignedKeySorted=old == sorted(old),
        candidateUnsignedKeySorted=current == sorted(current),
        originalRelativeKeyOrderExact=relative == old,
        first1403CandidateKeysEqualAllOriginals=current[:1403] == old,
        sameOriginalKeySet=True, exactlyEightNewKeys=True,
        newRegistrations=sorted(new_rows, key=lambda row: row["candidateOrdinal"]),
        originalOrdinalChanges=changed,
        changedOriginalOrdinalCount=len(changed), unchangedOriginalOrdinalCount=1403-len(changed),
        maximumOriginalOrdinalIncrease=max(positions[key]-index for index,key in enumerate(old)),
        originalNegativeOrdinalShifts=sum(positions[key] < index for index,key in enumerate(old)),
        physicalFpkMemberOrderAndReferencesExact=bank["fpkMemberOrderAndReferencesExact"],
        writerObservedRule=("The accepted MtarTool v0.2.7 pack emitted the exact ascending unsigned registration-key merge; this is an observed output rule, not a decompiled stock-loader claim." if old == sorted(old) and current == sorted(current) and relative == old else "Raw key sequences recorded. No observed sorted-merge or stock-loader assertion is made."),
        consumers="The ordinary adapter dispatches full virtual GANI path strings. The old one-shot and other original registration keys and payloads remain exact. Parent-scoped analytical ordinal references must remain scoped to their source bank; no controller ordinal dispatch was authored.",
        nativeLoaderBoundary="Physical MtarTool reopen resolves all eight literal paths and all original payloads; native stock-loader execution remains for the root-owned trial.",
        physicalDatReadOrWritten=False, gameProcessAccess=False, sourceInputsChanged=False)
    diagnostic = HERE / "ORDER-INSPECTION-R1-ERROR.PRIVATE.json"
    with diagnostic.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(dict(status="READ_ONLY_OBSERVER_HEADER_ASSERTION_FAILED", script="Inspect-Arm-Bank-Order.py", error="Count is present in actual MTAR common header", cause="Observer tested a tuple slice rather than the accepted named fileCount field.", artifactWritesBeforeFailure=False, converterOrGameAccess=False, sourceInputsChanged=False), indent=2) + "\n")
    output = HERE / "ARM-BANK-ORDER.PRIVATE.json"
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    data = output.read_bytes()
    print(json.dumps(dict(receipt=dict(path=str(output),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()),
                          summary={key:value for key,value in report.items()
                                   if key not in ("parent","candidate","originalOrdinalChanges")}), indent=2))

if __name__ == "__main__":
    main()

