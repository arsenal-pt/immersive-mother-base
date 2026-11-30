"""Resolve stock names in the two recorded low-morale scene events. This reads saved game data only."""
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_json(path, wanted):
    data = path.read_bytes()
    if digest(data) != wanted:
        raise ValueError(f"Changed source {path.name}")
    return json.loads(data)


def get_events(scene, packet_start, packet, names):
    for event in (packet or {}).get("units", []):
        if event["sourceFormatLabel"] != "ExecCommand":
            continue
        literals = [item["storedHash"][2:].lower() for item in event["strings"]]
        labels = [item.get("sameSceneFOX2Name") or names.get(int(code, 16))
                  for item, code in zip(event["strings"], literals)]
        yield dict(scene=scene, packetStart=packet_start, offset=event["serializedOffset"],
                   times=[list(pair) for pair in event["rawTimes"]], words=list(event["ints"]),
                   floats=list(event["floats"]), strings=literals, sceneNames=labels)


def read_events(root):
    summary = checked_json(root / "weapon-handoff-check/SCENE-WEAPON-EVENTS.PRIVATE.json",
                           "781fb00f5804f68221f97d8901bdddf270a7c7e23275f669b9e2ed81ac8ac7c0")
    bindings = checked_json(root / "fpkd-companions/TARGET-BINDINGS-R2.PRIVATE.json",
                            "2c193d8892137d03ca3594093103f4f423b0e9eb4b76f6c729ac86cbfc0c5c62")
    names = {int(row["hash64"], 16): row["name"]
             for scene in bindings["scenes"].values() for row in scene["targets"]
             if row.get("name") and row.get("hash64")}
    source_info = summary["eventReaderSource"]
    path = Path(source_info["path"])
    raw = path.read_bytes()
    if digest(raw) != source_info["sha256"]:
        raise ValueError("The previously reviewed event reader changed")
    tree = ast.parse(raw)
    functions = [part for part in tree.body if isinstance(part, ast.FunctionDef) and part.name == "event_packet"]
    labels = [part for part in tree.body if isinstance(part, ast.Assign) and
              any(isinstance(arg, ast.Name) and arg.id == "EVENTS" for arg in part.targets)]
    if len(functions) != 1 or len(labels) != 1:
        raise ValueError("Cannot isolate the original event reader")
    namespace = {"struct": struct, "names_for": names.get}
    exec(compile(ast.Module(body=labels + functions, type_ignores=[]), str(path), "exec"), namespace)
    info = summary["010040"]
    chunks = info["retainedEventBlocks"]
    size = sum(chunk["range"][1] for chunk in chunks)
    if size != info["fsmReReadBytes"] or size > info["freshReadCap"]:
        raise ValueError("Wrong set of retained event sections")
    rows = []
    with Path(info["fsmPath"]).open("rb") as original:
        for chunk in chunks:
            offset, count = chunk["range"]
            original.seek(offset)
            data = original.read(count)
            if len(data) != count or digest(data) != chunk["sha256"]:
                raise ValueError("Changed retained event section")
            packet = namespace["event_packet"](data, 0)
            rows.extend(get_events("010040", chunk["start"], packet, names))
    training = checked_json(root / "010060-dd-technique-check/010060-CAST-ROOT-EVENTS.PRIVATE.json",
                            "cb04a216f3c27655e078f53923067b7559d1a9253f66ee5d8d22ed3fbfcc9ece")
    for packet in training["packets"]:
        rows.extend(get_events("010060", packet["start"], packet.get("event"), names))
    counts = Counter(row["scene"] for row in rows)
    if counts != {key: summary[key]["eventCounts"]["ExecCommand"] for key in ("010040", "010060")}:
        raise ValueError("Incomplete command sample")
    return rows, size, source_info["sha256"]


def read_names(research):
    path = research / "STOCK-LITERALS.PRIVATE.json"
    raw = path.read_bytes()
    source = json.loads(raw)
    if source["dictionaryRevision"] != "0d50b08a0e348e270abfff1c97cebf4454ac2b83":
        raise ValueError("Unexpected stock dictionary")
    by_id = defaultdict(set)
    for file in source["files"]:
        for record in file["matches"]:
            by_id[(record["width"], record["hash"])].add(record["literal"])
    inputs = {path.name: digest(raw)}
    section = research / "GAME-DATA-LITERALS.PRIVATE.json"
    if section.is_file():
        data = section.read_bytes()
        pe = json.loads(data)
        if pe["controls"] != source["hashControls"] or pe["hashAssemblies"] != source["hashAssemblies"]:
            raise ValueError("Different string-hash implementation")
        for record in pe["matches"]:
            by_id[(record["width"], record["hash"])].add(record["literal"])
        inputs[section.name] = digest(data)
    return by_id, inputs


def compare(scene, research, destination):
    rows, read_bytes, reader_hash = read_events(scene)
    names, inputs = read_names(research)
    target, = [row for row in rows if row["scene"] == "010040" and row["packetStart"] == 3354
               and row["offset"] == 1320 and row["times"] == [[3397, -1]]]
    peers = [row for row in rows if row["words"] == target["words"] and row["floats"] == target["floats"]
             and len(row["strings"]) == len(target["strings"])]
    if [(row["scene"], row["times"]) for row in peers] != [("010040", [[3397, -1]]), ("010040", [[8310, -1]])]:
        raise ValueError("Unexpected same-program comparison")
    changed = [i for i, (a, b) in enumerate(zip(peers[0]["strings"], peers[1]["strings"])) if a != b]
    if changed != [0, 3]:
        raise ValueError("The paired event payloads differ outside slots 0 and 3")
    selected = []
    for event in peers:
        pairs = []
        for ordinal in (0, 2, 4):
            field = f'{event["words"][ordinal]:08x}'
            tag, slot = divmod(event["words"][ordinal + 1], 65536)
            if tag != 11 or slot >= len(event["strings"]):
                raise ValueError("Changed adjacent index in the retained event")
            literal = event["strings"][slot]
            pairs.append(dict(integerWord=field, wordNames=sorted(names[("32", field)]),
                              followingWord=f'{event["words"][ordinal+1]:08x}', candidateStringIndex=slot,
                              storedString=literal, literalNames=sorted(names[("48", literal)]),
                              sameSceneName=event["sceneNames"][slot]))
        selected.append(dict(event=event, adjacentPairs=pairs))
    model_key = int("52277fd0", 16)
    model_rows = []
    for row in rows:
        for i, word in enumerate(row["words"][:-1]):
            if word != model_key:
                continue
            tag, index = divmod(row["words"][i + 1], 65536)
            in_range = tag == 11 and index < len(row["strings"])
            model_rows.append(dict(scene=row["scene"], times=row["times"], followingTag=tag,
                                   index=index, inRange=in_range,
                                   literal=row["strings"][index] if in_range else None,
                                   sameSceneName=row["sceneNames"][index] if in_range else None))
    report = dict(sourceSectionsBytes=read_bytes, originalReaderSHA256=reader_hash, inputs=inputs,
                  commandCounts=dict(Counter(row["scene"] for row in rows)), exactIntegerSequence=selected,
                  differentStringSlots=changed, eventsWithModelNameInteger=model_rows,
                  observed="The second encoded event repeats all nine integer words and six of eight string hashes. It has the same stock prop and root.",
                  interpretation="The adjacent words ending in 2, 1 and 0 are consistent with string-slot references. Name hits and matching payloads do not establish the command dispatch or a transfer between two people.",
                  receivingSoldierVerified=False, ordinarySoldierAttachmentVerified=False, nativeExecutionObserved=False)
    with destination.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    print(json.dumps({"commands": report["commandCounts"], "pairedFrames": [3397, 8310],
                      "adjacent": selected[0]["adjacentPairs"], "modelNameSamples": model_rows}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scene", "research", "destination"):
        parser.add_argument(name, type=Path)
    compare(**vars(parser.parse_args()))
