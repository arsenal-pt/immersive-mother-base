"""Stage the Command 1 gun-counter overlay alongside the existing two training drills."""
from pathlib import Path
import sys


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("The planner source changed near " + old[:90])
    return text.replace(old, new)


def stage(packet, output):
    source = packet / "source"
    output.mkdir(parents=True, exist_ok=True)
    js = (source / "floor-planner.js").read_text(encoding="utf-8")
    option = '{id:"standing-punch",label:"Standing punch",hash:"#standing-punch"}'
    js = replace(js, option, option + ',\n        {id:"gun-counter",label:"Gun counter",hash:"#gun-counter"}')
    js = replace(js, 'const fill = standing ? color : "#142633";',
                 'const exchange = row.stationNode === "swap";\n            const fill = standing ? color : "#142633";')
    js = replace(js, """let node = '<circle cx="' + x + '" cy="' + y + '" r="' + (active ? 7 : 5)""",
                 """let node = exchange
                ? '<path data-role-change="" d="M ' + x + ' ' + (y-6) + ' l 6 6 -6 6 -6 -6 Z" fill="#15242c" stroke="#f4ce78" stroke-width="2"/>'
                : '<circle cx="' + x + '" cy="' + y + '" r="' + (active ? 7 : 5)""")
    js = replace(js, 'else if (standing && $("labels").checked && view.scale >= 28)',
                 'else if ((standing || exchange) && $("labels").checked && view.scale >= 28)')
    js = replace(js, "+ escape(row.trainingSlot) + '</text>';",
                 "+ escape(exchange ? row.trainingSlot + ' · R2' : row.trainingSlot) + '</text>';")
    start = """body = '<circle cx="' + x + '" cy="' + y + '" r="' + (editing ? 7 : 5)"""
    js = replace(js, start, """body = stationDrills.get(row.id) === "gun-counter" && row.id.endsWith("-swap")
                ? '<path data-draft-role-change="" d="M ' + x + ' ' + (y-7) + ' l 7 7 -7 7 -7 -7 Z" fill="' + color + '"/>'
                : '<circle cx="' + x + '" cy="' + y + '" r="' + (editing ? 7 : 5)""")
    group_check = 'const angle = anchor.heading - source.heading, radians = angle * Math.PI/180;'
    js = replace(js, group_check, '''if (drill === "gun-counter") {
            const slots = stand.map(row => row.trainingSlot);
            if (!["approach","swap"].every(kind => slots.every(slot =>
                    group.filter(row => row.trainingSlot === slot && row.stationNode === kind).length === 1)) ||
                    group.length !== 6) throw new Error("The counter station needs both entrances, first-round marks and role changes.");
        }
        ''' + group_check)
    server = (source / "planner_server.py").read_text(encoding="utf-8")
    server = replace(server, "('training-stations.json', 'standing-punch-stations.json')",
                     "('training-stations.json', 'standing-punch-stations.json', 'gun-counter-stations.json')")
    html = (source / "floor-planner.html").read_text(encoding="utf-8")
    legend = "Arrows show each soldier’s standing direction. A solid line joins standing-punch partners. A dotted line shows an arm-check walk-in."
    html = replace(html, legend, "Standing arrows show facing. Dotted lines show the walk-ins. A solid line joins standing-punch partners. Gold diamonds mark each counter soldier’s round-two position.")
    for name, data in (("floor-planner.js", js), ("planner_server.py", server), ("floor-planner.html", html)):
        result = data.encode("utf-8")
        path = output / name
        if path.exists() and path.read_bytes() != result:
            raise ValueError("The staging directory contains another " + name)
        path.write_bytes(result)


if __name__ == "__main__":
    stage(Path(sys.argv[1]), Path(sys.argv[2]))
