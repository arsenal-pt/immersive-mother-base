"""Build private, floor-indexed reference data from the retained local evidence."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from PIL import Image

GEOMETRY = "fc2c688b5c5d9d73c44402699113864a0b6d90a9188b1774d9cf310095756b79"
LIFE_LAYOUT = "fdfe2c8dee72af127024d7d1dffa9d7445d176390dafd902204e46325a8767c6"
ROOM_INDEX = "2b26333b9ab515b773f7647a4f8b3a4b69853b9b598120056cf9178d2961a4c8"
COMMAND = "ly003:0"
FLOORS = {
    -8: COMMAND + ":nav-y:-8.050656",
    0: COMMAND + ":nav-y:-0.05065632",
    4: COMMAND + ":nav-y:3.949344",
    8: COMMAND + ":nav-y:7.949343",
    12: COMMAND + ":nav-y:11.94934",
    16: COMMAND + ":nav-y:15.94934",
    20: COMMAND + ":nav-y:19.94934",
    24: COMMAND + ":nav-y:23.94934",
    34: "custom-reference-command1-roof34",
}

PHOTOS = [
    ("04-muster-wide-A-active", "Main deck and muster", 0, "Looking across the muster area"),
    ("16-shower-daylight-A", "Stock shower and the queue", 0, "Shower unit and queue position"),
    ("17-shower-daylight-B", "Shower from the opposite side", 0, "Second view of the same unit"),
    ("14-gathering-daylight-A", "Main deck gathering area", 0, "Gathering and training side of the deck"),
    ("22-main-room-L0-S1-inward", "Central room on the main floor", 0, "View inside the authored room"),
    ("24-west-room-L0-S2", "West room on the main floor", 0, "View of the west-side interior"),
    ("20-lower-shared-bay-eastward", "Lower shared bay", -8, "View looking east inside the bay"),
    ("21-lower-shared-bay-westward", "Lower bay from the far side", -8, "View looking west inside the bay"),
    ("25-upper-room-L12-S2", "Upper west briefing room", 12, "Fourth floor interior"),
    ("26-upper-command-room-L20-S1", "Upper command room", 20, "Sixth floor interior"),
]

def digest(data):
    return hashlib.sha256(data).hexdigest()

def checked(path, expected=None):
    raw = path.read_bytes()
    if expected and digest(raw) != expected:
        raise ValueError("Evidence hash changed: " + path.name)
    return raw

def table_at(text, key):
    start = text.index('["' + key + '"]={') + len(key) + 5
    depth = 0
    quote = False
    for pos in range(start, len(text)):
        c = text[pos]
        if c == '"' and (pos == 0 or text[pos-1] != "\\"):
            quote = not quote
        if not quote:
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[start:pos+1]
    raise ValueError("Unclosed table: " + key)

def point_record(text):
    values = {}
    for name in ("x","y","z","yaw","routeHash","commanderYawDegrees"):
        hit = re.search(r'\["' + name + r'"\]=(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)', text)
        if hit:
            values[name] = float(hit[1])
    route = re.search(r'\["route"\]="([^"]+)"', text)
    if route:
        values["route"] = route[1]
    if {"x","y","z"} <= values.keys():
        return values

def points(text):
    return [point for body in re.findall(r"\{[^{}]*\}",text) if (point := point_record(body)) is not None]

def feature(key, label, point, category, description, *, layer="mod", slots=(), floor=None, platform=COMMAND, source=None, show_label=False):
    return {
        "id":key, "label":label, "kind":"point", "category":category, "layer":layer,
        "layoutId":"3", "platformId":platform, "floorId":floor or FLOORS[0],
        "worldY":point["y"], "heading":point.get("yaw",point.get("commanderYawDegrees",0)) % 360,
        "vertices":[{axis:point[axis] for axis in "xyz"}], "radius":0,
        "slots":[{axis:item[axis] for axis in "xyz"} for item in slots],
        "description":description, "source":source or "Private 1.0.0 layout", "showLabel":show_label,
    }

def build(args):
    directory = args.root/"source"
    g = json.loads(checked(args.geometry, GEOMETRY))
    platform = next(p for l in g["layouts"] if str(l["id"]) == "3" for p in l["platforms"] if p["id"] == COMMAND)
    native_floors = {floor["id"] for floor in platform["floors"]}
    if not {floor for floor in FLOORS.values() if not floor.startswith("custom-")} <= native_floors:
        raise ValueError("Command 1 floors changed")
    layout_text = checked(args.mod/"LifeLayout.lua", LIFE_LAYOUT).decode("utf-8")
    room_index = json.loads(checked(args.rooms, ROOM_INDEX))
    shower = table_at(layout_text,"shower")
    fixture = points(table_at(shower,"fixtureOrigin"))[0]
    features = [
        feature("stock-shower-command1","Stock shower",fixture,"asset","The actual shower unit at the saved player-use position.",
                layer="stock",source="Stock fixture · observed player use",show_label=True)
    ]
    status = {
        "shower":("Shower","Doorway queue in the private baseline. The door, wash and exit animation are still under review."),
        "toilet":("Toilet prototype","Separate timed-use pad in the private 1.0.0 trial."),
        "clinic":("Sick-call prototype","Patient queue and two service slots. Staffed treatment remains a separate test."),
        "water":("Water","Configured Command 1 water pad."),
        "mess":("Mess","Configured Command 1 mess pad."),
        "bunk":("Rest","Configured Command 1 bunk and rest pad."),
        "training":("Training muster","Configured general training queue. Paired CQC stations are marked separately."),
    }
    for name, (label, description) in status.items():
        table = table_at(layout_text,name)
        queue = points(table_at(table,"queue"))
        uses = points(table_at(table,"uses"))
        features.append(feature("mod-"+name+"-queue-command1",label+" queue",queue[0],"duty",description,slots=queue,show_label=name in {"shower","clinic"}))
        for i, target in enumerate(uses,1):
            target_label = "Shower doorway" if name == "shower" else label+" use "+str(i)
            features.append(feature("mod-"+name+"-use-"+str(i)+"-command1",target_label,target,"duty",description))
    features.append(feature("mod-shower-exit-command1","Shower exit",points(table_at(shower,"exit"))[0],"duty","Configured exit mark beside the stock unit."))
    muster = table_at(layout_text,"muster")
    formation = list({row["route"]:row for row in points(muster) if row.get("route","").startswith("nlab_muster_6x3_")}.values())
    assert len(formation) == 18
    features.append(feature("mod-muster-command1","Muster formation",formation[0],"muster","The tested formation has 18 slots in a 6 × 3 arrangement.",
        slots=formation,show_label=True))
    lead = points(table_at(muster,"commander"))[0]
    features.append(feature("mod-muster-commander-command1","Muster leader",lead,"muster","Commander mark from the saved baseline."))
    gather = table_at(layout_text,"gather")
    sites = points(table_at(gather,"sites"))
    pair_routes = {row["route"]:row for row in sites if "route" in row}
    for site in range(2):
        pair = [pair_routes[f"nlab_chat_{site:02}_2_{role}"] for role in range(2)]
        for i, target in enumerate(pair):
            features.append(feature(f"mod-cqc-{site+1}-role-{i+1}-command1",f"CQC pair {site+1} · mark {i+1}",target,"cqc",
                "Route approach from the saved formation. Contact facing and native playback are separate.",slots=pair,show_label=i==0))
    for key in sorted({row["route"].split("_")[2] for row in sites if row.get("route","").startswith("nlab_chat_")}):
        party = [row for row in sites if row.get("route","").startswith(f"nlab_chat_{key}_4_")]
        if party:
            features.append(feature("mod-gather-"+key+"-command1","Gathering area "+str(int(key)+1),party[0],"circle",
                "Four-person stock conversation formation used by the mod.",slots=party))
    for room in room_index["rooms"]:
        anchor = next((item for item in room["anchors"] if item["object"] == room["roomAnchor"]),None)
        if not anchor:
            continue
        y = round(room["levelNativeY"])
        if y not in FLOORS:
            continue
        point = dict(zip("xyz",anchor["nativePosition"],strict=True))
        features.append(feature("mod-room-"+room["roomId"].lower().replace("_","-"),room["friendlyReviewName"],point,"room",
            "Authored room review position. Its proposed use still needs gameplay and service checks.",
            floor=FLOORS[y],source="Command 1 room authoring index"))
    catalog_path = args.mod/"NativeServiceData.lua"
    catalog_raw = checked(catalog_path)
    catalog_text = catalog_raw.decode("utf-8")
    water = table_at(catalog_text,"water")
    assert re.search(r'\["validatedRoutes"\]=\{\[2391547858\]=true,\[4192006159\]=true\}',catalog_text)
    for name in ("queue","uses"):
        target = points(table_at(water,name))[0]
        features.append(feature("mod-water-"+name+"-command2","Water "+("queue" if name == "queue" else "use"),
            target,"duty","Verified water cycle on Command 2 in the saved layout 3 trial.",platform="ly003:1",
            floor="ly003:1:nav-y:-0.05026245",source="Native water service evidence",show_label=True))
    camera_file = args.capture/"Camera-Views.jsonl"
    camera_rows = {row["label"]:row for line in camera_file.read_text(encoding="utf-8-sig").splitlines() if (row:=json.loads(line))}
    manifest = json.loads((args.capture/"capture-manifest.json").read_bytes())
    photo_rows = []
    receipts = []
    for key, label, y, description in PHOTOS:
        row = camera_rows[key]
        assert row["playerStatus"]["mission"] == 30050 and row["playerStatus"]["normalSlot"]
        assert Path(row["screenshot"]).name == key + ".png"
        source = args.capture/"screenshots-clean"/(key+".png")
        file = directory/"references"/(key+".jpg")
        with Image.open(source) as image:
            assert image.width >= 640 and image.height >= 360
            image = image.convert("RGB")
            image.thumbnail((1440,960),Image.Resampling.LANCZOS)
            image.save(file,quality=90,optimize=True,progressive=True)
        photo_rows.append({"id":key,"label":label,"layoutId":"3","platformId":COMMAND,"floorId":FLOORS[y],
            "url":"/references/"+file.name,"camera":dict(zip("xyz",row["cameraTarget"],strict=True)),
            "yaw":row["yaw"],"pitch":row["pitch"],"caption":description+" · 14 Oct 2026"})
        receipts.append({"file":file.name,"bytes":file.stat().st_size,"sha256":digest(file.read_bytes()),
            "source":source.name,"sourceSha256":digest(source.read_bytes())})
    deck_rows = [
        {"floorId":COMMAND+":nav-y:-4.05","kind":"detail"},
        {"floorId":COMMAND+":nav-y:16.94934","kind":"detail"},
        {"floorId":FLOORS[-8],"label":"Lower 1 · Shared bay","source":"navigation and room evidence"},
        {"floorId":FLOORS[0],"label":"Main floor","source":"navigation and game views"},
        {"floorId":FLOORS[4],"label":"2nd floor","source":"navigation and room evidence"},
        {"floorId":FLOORS[8],"label":"3rd floor","source":"navigation and room evidence"},
        {"floorId":FLOORS[12],"label":"4th floor","source":"navigation and game views"},
        {"floorId":FLOORS[16],"label":"5th floor","source":"navigation and room evidence"},
        {"floorId":FLOORS[20],"label":"6th floor","source":"navigation and game views"},
        {"floorId":FLOORS[24],"label":"7th floor","source":"navigation and room evidence"},
    ]
    context = {
        "schema":1,"geometryRevision":GEOMETRY,
        "photos":photo_rows,"features":features,"decks":{COMMAND:deck_rows},
        "walls":{COMMAND:[{"floorId":FLOORS[0],"referenceId":"command1-stock-wall-slice"}]},
        "extraFloors":{COMMAND:[
            {"id":FLOORS[34],"layoutId":"3","platformId":COMMAND,"label":"Roof · Communications workspace","worldY":34.0},
            {"id":"custom-reference-command1-roof-outlines","layoutId":"3","platformId":COMMAND,"label":"Roof outlines · height to survey","worldY":None},
        ]},
    }
    out = directory/"workspace-references.json"
    out.write_text(json.dumps(context,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    receipt = {
        "geometrySha256":GEOMETRY,"contextSha256":digest(out.read_bytes()),"screenshots":receipts,
        "captureBuild":manifest["build"],"cameraRecordsSha256":digest(camera_file.read_bytes()),
        "lifeLayoutSha256":LIFE_LAYOUT,"roomIndexSha256":ROOM_INDEX,"nativeServiceDataSha256":digest(catalog_raw),
        "stockFeatures":sum(row["layer"]=="stock" for row in features),"modFeatures":sum(row["layer"]=="mod" for row in features),
    }
    (args.root/"REFERENCE-SOURCES.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({"photos":len(photo_rows),"features":len(features),"contextSha256":receipt["contextSha256"]}))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root","geometry","mod","rooms","capture"):
        parser.add_argument("--"+key,type=Path,required=True)
    build(parser.parse_args())
