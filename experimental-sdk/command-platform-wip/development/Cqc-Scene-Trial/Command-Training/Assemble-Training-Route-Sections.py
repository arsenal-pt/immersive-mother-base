"""Extend the verified TPP route set with eight stock standing approaches and prove the inverse."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

HEADER = struct.Struct("<4sHH5I")
WORD = struct.Struct("<I")
DEFINITION = struct.Struct("<IIIHH")
POSITION = struct.Struct("<fff")
NODE = struct.Struct("<HH")
EVENT_BYTES = 48
ORIGINAL = "d48f9bcf4330e2a81d0b4b37208375c677493c2ce6894d2735e78b7c14dc3c86"
PLAN = "29ebc37dcc8accdfc4c063a492987e0a882209a8ff49f9293d7d9baf795fb4a2"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_routes(data):
    signature, version, count, ids, definitions, points, tables, events = HEADER.unpack_from(data)
    assert signature == b"ROUT" and version == 3 and ids == HEADER.size
    assert definitions == ids + WORD.size * count and points == definitions + DEFINITION.size * count
    next_point, next_table, next_event = points, tables, events
    routes = []
    for index in range(count):
        name, = WORD.unpack_from(data, ids + WORD.size * index)
        position = definitions + DEFINITION.size * index
        a,b,c, node_count, event_count = DEFINITION.unpack_from(data, position)
        assert (position+a,position+b,position+c) == (next_point,next_table,next_event)
        point_end = next_point + node_count * POSITION.size
        table_end = next_table + node_count * NODE.size
        event_end = next_event + event_count * EVENT_BYTES
        route = (name, data[next_point:point_end], data[next_table:table_end], data[next_event:event_end])
        assert sum(row[0] for row in NODE.iter_unpack(route[2])) == event_count
        routes.append(route)
        next_point, next_table, next_event = point_end, table_end, event_end
    assert (next_point,next_table,next_event) == (tables,events,len(data))
    assert [r[0] for r in routes] == sorted({r[0] for r in routes})
    return routes


def encode_routes(routes):
    count = len(routes)
    ids = HEADER.size
    definitions = ids + count * WORD.size
    points = definitions + count * DEFINITION.size
    tables = points + sum(len(r[1]) for r in routes)
    events = tables + sum(len(r[2]) for r in routes)
    point_at, table_at, event_at = points, tables, events
    entries = bytearray()
    for index, (_, point_data, table_data, event_data) in enumerate(routes):
        origin = definitions + index * DEFINITION.size
        n,extra_p = divmod(len(point_data), POSITION.size)
        m,extra_e = divmod(len(event_data), EVENT_BYTES)
        assert not extra_p and not extra_e and len(table_data)==n*NODE.size
        entries.extend(DEFINITION.pack(point_at-origin, table_at-origin, event_at-origin, n, m))
        point_at += len(point_data)
        table_at += len(table_data)
        event_at += len(event_data)
    header = HEADER.pack(b"ROUT",3,count,ids,definitions,points,tables,events)
    return b"".join([header, b"".join(WORD.pack(r[0]) for r in routes), bytes(entries),
                     *(b"".join(r[i] for r in routes) for i in range(1,4))])


def main(source, plan_file, out):
    raw, plan_raw = source.read_bytes(), plan_file.read_bytes()
    assert digest(raw) == ORIGINAL and digest(plan_raw) == PLAN
    routes = read_routes(raw)
    assert len(routes) == 720 and encode_routes(routes) == raw
    template = next(r for r in routes if r[0] == 4016872311)
    events = template[3]
    nodes = list(NODE.iter_unpack(template[2]))
    assert nodes[0][0] >= 1 and nodes[1][0] >= 2
    first_edge = events[0:EVENT_BYTES]
    at = nodes[1][1] * EVENT_BYTES
    second_edge = events[at:at+EVENT_BYTES]
    standing = events[at+EVENT_BYTES:at+2*EVENT_BYTES]
    assert first_edge[4] == 0 and second_edge[4] == 0 and standing[4] == 1
    plan = json.loads(plan_raw)
    assert len(plan)==8
    additions = []
    for mark in sorted(plan,key=lambda m:m["hash"]):
        assert mark["hash"]>routes[-1][0] and mark["routePoint"]==0 and mark["terminalPoint"]==1
        point = POSITION.pack(*(mark[axis] for axis in "xyz"))
        hold = bytearray(standing)
        facing = round((mark["yaw"] % 360.0) * 65535 / 360.0)
        assert struct.unpack_from("<H",hold,8)[0] == 65535
        struct.pack_into("<H",hold,10,facing)
        additions.append((mark["hash"], point*2, NODE.pack(1,0)+NODE.pack(2,1), first_edge+second_edge+bytes(hold)))
    candidate = encode_routes(routes+additions)
    reopened = read_routes(candidate)
    assert reopened == routes + additions and encode_routes(reopened[:720]) == raw
    assert sum(len(r[1])//POSITION.size for r in reopened) == 1471
    for i in range(1,4):
        assert b"".join(r[i] for r in reopened).startswith(b"".join(r[i] for r in routes))
    with out.open("xb") as stream:
        stream.write(candidate)
    assert out.read_bytes()==candidate
    print(out,len(candidate),digest(candidate))


if __name__=="__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
