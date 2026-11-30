"""Coupled offline placement for the four scene.23 standing-punch routes.
Pure compile/apply functions return scoped edits; they do not repack archives.
Callers may combine disjoint arm edits on the same frozen baseline.
"""
import hashlib, json, math, re, struct
FRT_SHA = '245256c9f5314c78619bec04da4e90fc2442f0c152483724f44a112297568cac'
LUA_SHA = 'fca6a99cc96867f5640b47b3e5bfa9b08b7f99378270c5449518f3564e0ab353'
NAMES = [(1, 'lead', 'nlab_c1_punch_s1_lead_00794', 4288138224), (1, 'partner', 'nlab_c1_punch_s1_partner_00039', 4288487532), (2, 'lead', 'nlab_c1_punch_s2_lead_00761', 4293907838), (2, 'partner', 'nlab_c1_punch_s2_partner_00225', 4288730822)]
SOURCE_DELTA = (0.4806535840034485, 0.0, 0.8024905920028687)
SITE = (14.5, 0.0, -21.0)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def finite(v):
    require(type(v) in (int, float) and math.isfinite(v), 'Finite numeric scalar required')
    return float(v)

def xyz(p):
    require(isinstance(p, dict) and set(p) == set('xyz'), 'Expected x/y/z point')
    return tuple((finite(p[k]) for k in 'xyz'))

def point(v):
    return dict(zip('xyz', v))

def signed(deg):
    return (deg + 180) % 360 - 180

def f32(v):
    try:
        return struct.unpack('<3f', struct.pack('<3f', *v))
    except (OverflowError, struct.error) as e:
        raise ValueError('Float32 coordinate overflow') from e

def rotate(v, deg):
    h = math.radians(deg)
    c, s = (math.cos(h), math.sin(h))
    return (c * v[0] + s * v[2], v[1], -s * v[0] + c * v[2])

def transform(p, t):
    delta = rotate(tuple((a - b for a, b in zip(p, t['original']))), t['rotation'])
    return tuple((a + b for a, b in zip(t['placed'], delta)))

def read_routes(data):
    require(len(data) == 146332 and data[:4] == b'ROUT', 'Expected exact small route-set allocation')
    version, count = struct.unpack_from('<HH', data, 4)
    require((version, count) == (3, 744), 'Expected ROUTv3/744 routes')
    ids, defs, pos, tables, events = struct.unpack_from('<5I', data, 8)
    require(28 <= ids < defs < pos < tables < events < len(data), 'Invalid route sections')
    hashes = struct.unpack_from('<744I', data, ids)
    require(len(set(hashes)) == 744 and list(hashes) == sorted(hashes), 'Route ID order/uniqueness changed')
    rows = {}
    for ordinal, h in enumerate(hashes):
        at = defs + ordinal * 16
        a, b, c, nn, ne = struct.unpack_from('<IIIHH', data, at)
        po, to, eo = (at + a, at + b, at + c)
        require(pos <= po and po + 12 * nn <= tables and (tables <= to) and (to + 4 * nn <= events) and (events <= eo) and (eo + 48 * ne <= len(data)), 'Route bounds invalid')
        rows[h] = {'ordinal': ordinal, 'positionOffset': po, 'tableOffset': to, 'eventOffset': eo, 'nodes': [struct.unpack_from('<3f', data, po + 12 * i) for i in range(nn)], 'tables': [struct.unpack_from('<HH', data, to + 4 * i) for i in range(nn)], 'events': [data[eo + 48 * i:eo + 48 * (i + 1)] for i in range(ne)]}
    return (rows, sha(data[:pos] + data[tables:events]))

def baseline_contract(frt, lua):
    """Decode actual selected FRT/Lua bytes into the planner coordinate contract."""
    require(sha(frt) == FRT_SHA and sha(lua) == LUA_SHA, 'Baseline pins do not match scene.23')
    rows, shape = read_routes(frt)
    stations = []
    for station in (1, 2):
        marks = []
        for st, side, name, h in NAMES:
            if st != station:
                continue
            r = rows[h]
            ev = r['events']
            require(len(r['nodes']) == 2 and r['nodes'][0] == r['nodes'][1] and (r['tables'] == [(1, 0), (2, 1)]), 'Punch node grammar differs')
            require(len(ev) == 3 and ev[:2] == [struct.pack('<11I', 591731182, *[0] * 10) + b'\x00' * 4] * 2, 'Punch walk edge grammar differs')
            require(struct.unpack_from('<2I', ev[2]) == (561913624, 1) and struct.unpack_from('<H', ev[2], 8)[0] == 65535 and (ev[2][12:] == b'\x00' * 36), 'Punch standing grammar differs')
            word = struct.unpack_from('<H', ev[2], 10)[0]
            marks.append({'side': side, 'plannerStandingMarkId': f"standing-punch-{station}{('a' if side == 'lead' else 'b')}-stand", 'name': name, 'hash32': h, 'ordinal': r['ordinal'], 'routePoint': 0, 'standingNode': 1, 'nodes': [point(p) for p in r['nodes']], 'facingWordUnsigned': word, 'routeFacingDegrees': signed(word * 360 / 65535), 'positionOffset': r['positionOffset'], 'facingOffset': r['eventOffset'] + 106})
        a, b = [xyz(m['nodes'][1]) for m in marks]
        bearing = math.degrees(math.atan2(b[0] - a[0], b[2] - a[2]))
        basis = signed(bearing - math.degrees(math.atan2(SOURCE_DELTA[0], SOURCE_DELTA[2])))
        stations.append({'station': station, 'originalAnchor': point(tuple(((x + y) / 2 for x, y in zip(a, b)))), 'marks': marks, 'widthMetres': math.dist(a, b), 'partnerBearingDegrees': bearing, 'motionBasisDegrees': basis})
    roots = {}
    for name, pin, first in [('drill_lead', '39d5d54d685cd4addced10f4adaccf8bea690c86c5621b08d3e5b0ef62a8d0ef', (0.0, 0.0, 0.0, 1.0)), ('drill_partner', '8e6d48a8058fdcb1b64d9eefa823613a3462017c7b90bf72d233626455e37825', (0.0, -0.8931731581687927, 0.0, 0.4497130215167999))]:
        x, y, z, w = first
        length2 = x * x + y * y + z * z + w * w
        yaw = math.degrees(math.atan2(2 * (w * y + x * z), length2 - 2 * (x * x + y * y)))
        roots[name] = {'source': name + '.roots.f32', 'sha256': pin, 'entryQuaternionXYZW': first, 'entryRootYawDegrees': yaw, 'scope': 'Entry quaternion only; receiver localization preserves all rotational keys.'}
    return {'schema': 1, 'scene': 'scene.23', 'controllerSHA256': LUA_SHA, 'frtSHA256': FRT_SHA, 'shapeSHA256': shape, 'routeCount': 744, 'frtVirtualPath': '/Assets/tpp/level/mission2/nlab/nlab_routes.frt', 'mountFPK': '/Assets/tpp/pack/mission2/nlab/nlab_training.fpk', 'inheritedArchiveSHA256': 'ac2fab8ed7ebd762af6b2ca3835b0e9056deecb51941962a1e7b6f5c9dde7f87', 'stations': stations, 'sourceRelativeXZ': SOURCE_DELTA, 'motionBasisOffsetFromPartnerBearingDegrees': -math.degrees(math.atan2(SOURCE_DELTA[0], SOURCE_DELTA[2])), 'rootReadback': roots, 'frameConvention': 'Metres, Y up; positive yaw: xNew=cos*x+sin*z,zNew=-sin*x+cos*z. Rotations in input degrees; SpecialAction radians.', 'standingVsWalkIn': 'Original punch node0 and standing node1 coincide. routePoint0 is commanded. No separate final walking tangent is established.', 'nativeFloorArrivalAndYaw': 'UNVERIFIED; existing radius40m/Y±0.4m predicate is only a coarse guard.', 'supportedOriginalAnchorKinds': ['pair_midpoint', 'physical_a', 'physical_b']}

def lua_table(value):
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        require(math.isfinite(value), 'Nonfinite Lua scalar')
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return '{' + ','.join((lua_table(v) for v in value)) + '}'
    return '{' + ','.join(('[' + lua_table(k) + ']=' + lua_table(v) for k, v in value.items())) + '}'

def lua_insertions(profile, text):
    """Store placement on an existing captured table; Lua5.1 allows only60 upvalues."""
    definitions = 'punchPlacement=' + lua_table(profile) + ','
    edits = []
    anchors = [('punch_counter={{"nlab_c1_punch_s1_lead_00794","nlab_c1_punch_s1_partner_00039"},{"nlab_c1_punch_s2_lead_00761","nlab_c1_punch_s2_partner_00225"}},', definitions), ('assert(supportedPoint(planned.common)and supportedPoint(planned.getup)and supportedPoint(planned.neutral),"calibration target outside original coarse support predicate; native floor remains unverified")', 'if scene=="punch_counter" then\n local marks=trainingApproaches.punchPlacement[stationNumber or slot].marks\n planned.common=copyPoint(marks[1]);planned.neutral=copyPoint(marks[2]);planned.getup=copyPoint(marks[1])\nend\n'), ('if usesMatchedHold(r.scene) and station.walkedMarks then', 'if r.scene=="punch_counter" then\n planned.common,planned.neutral=copyPoint(firstMark),copyPoint(secondMark)\nend\n')]
    for logical, extra in anchors:
        pattern = '(?m)^([ \\t]*)' + re.escape(logical) + '\\r?$'
        matches = list(re.finditer(pattern, text))
        require(len(matches) == 1, 'Lua source anchor changed: ' + logical[:60])
        before = matches[0].group()
        indent = matches[0].group(1)
        prefix = '\n'.join((indent + line for line in extra.rstrip('\n').splitlines())) + '\n'
        edits.append({'before': before, 'after': prefix + before, 'owner': 'standing-punch'})
    return edits

def compile_punch_plan(transforms, frt, lua):
    """Compile two ordered station transforms from explicit selected reference bytes; no file I/O."""
    base = baseline_contract(frt, lua)
    rows, shape = read_routes(frt)
    require(isinstance(transforms, list) and len(transforms) == 2, 'Exactly two station transforms required')
    route_edits = []
    stations = []
    profile = []
    identity = True
    for i, (item, old) in enumerate(zip(transforms, base['stations']), 1):
        require(item.get('station', i) == i, 'Station transform order/identity mismatch')
        o, p = (xyz(item['originalAnchor']), xyz(item['placedAnchor']))
        angle = finite(item['rotationDegrees'])
        known_anchors = [xyz(old['originalAnchor'])] + [xyz(mark['nodes'][1]) for mark in old['marks']]
        require(any((math.dist(o, anchor) < 1e-09 for anchor in known_anchors)), 'Stale or wrong originalAnchor')
        angle = signed(angle)
        t = {'original': o, 'placed': p, 'rotation': angle}
        identity = identity and angle == 0 and (p == o)
        moved = []
        for m in old['marks']:
            r = rows[m['hash32']]
            new_nodes = []
            for ni, source in enumerate(r['nodes']):
                dest = f32(transform(source, t))
                require(abs(dest[1] - SITE[1]) < 0.4 and (dest[0] - SITE[0]) ** 2 + (dest[2] - SITE[2]) ** 2 < 1600, 'Outside unchanged Command training coarse support')
                at = r['positionOffset'] + 12 * ni
                before = frt[at:at + 12]
                after = struct.pack('<3f', *dest)
                if before != after:
                    route_edits.append({'offset': at, 'beforeHex': before.hex(), 'afterHex': after.hex(), 'route': m['name'], 'field': 'node' + str(ni), 'owner': 'standing-punch'})
                new_nodes.append(dest)
            word = m['facingWordUnsigned']
            new_word = round((word * 360 / 65535 + angle) % 360 / 360 * 65535)
            before = struct.pack('<H', word)
            after = struct.pack('<H', new_word)
            if before != after:
                route_edits.append({'offset': m['facingOffset'], 'beforeHex': before.hex(), 'afterHex': after.hex(), 'route': m['name'], 'field': 'standing-facing', 'owner': 'standing-punch'})
            moved.append(dict(m, nodes=[point(p) for p in new_nodes], routeFacingDegrees=signed(new_word * 360 / 65535), facingWordUnsigned=new_word))
        a, b = [xyz(m['nodes'][1]) for m in moved]
        bearing = math.degrees(math.atan2(b[0] - a[0], b[2] - a[2]))
        basis = signed(bearing + base['motionBasisOffsetFromPartnerBearingDegrees'])
        stations.append({'station': i, 'transform': item, 'marks': moved, 'widthMetres': math.dist(a, b), 'motionBasisDegrees': basis, 'leadAnimationRootEntryHeadingDegrees': signed(basis + base['rootReadback']['drill_lead']['entryRootYawDegrees']), 'partnerAnimationRootEntryHeadingDegrees': signed(basis + base['rootReadback']['drill_partner']['entryRootYawDegrees'])})
        profile.append({'marks': [point(a), point(b)], 'routes': [m['name'] for m in moved]})
    text = lua.decode('utf-8-sig').replace('\r\n', '\n')
    edits = [] if identity else lua_insertions(profile, text)
    require(len(route_edits) == len(set((e['offset'] for e in route_edits))), 'Overlapping route edit')
    return {'schema': 1, 'owner': 'standing-punch', 'baselineControllerSHA256': LUA_SHA, 'baselineFRTSHA256': FRT_SHA, 'shapeSHA256': shape, 'identity': identity, 'routeEdits': route_edits, 'luaEdits': edits, 'stations': stations, 'profile': profile, 'preserved': 'Every byte outside these four routes node/facing fields; all organic callback/hold/walk code, other technique/profile/schedule code.', 'nativeAccepted': False}

def validate_plan(plan, reference_frt, reference_lua):
    """Recompute the plan from explicit reference bytes; reject forged edits."""
    expected = compile_punch_plan([s['transform'] for s in plan['stations']], reference_frt, reference_lua)
    require(plan == expected, 'Forged/stale/out-of-scope placement plan')

def apply_route_edits(data, plan, reverse=False, *, reference_frt, reference_lua):
    """Apply only owned punch fields, preserving disjoint arm edits and all unrelated bytes."""
    validate_plan(plan, reference_frt, reference_lua)
    _, shape = read_routes(data)
    require(shape == plan['shapeSHA256'], 'Structural FRT context changed')
    result = bytearray(data)
    seen = set()
    for e in plan['routeEdits']:
        at = e['offset']
        a, b = (bytes.fromhex(e['beforeHex']), bytes.fromhex(e['afterHex']))
        if reverse:
            a, b = (b, a)
        require(not any((x in seen for x in range(at, at + len(a)))), 'Overlapping edit')
        require(result[at:at + len(a)] == a, 'Stale/conflicting owned route field')
        seen.update(range(at, at + len(a)))
        result[at:at + len(a)] = b
    return bytes(result)

def apply_lua_edits(data, plan, reverse=False, *, reference_frt, reference_lua):
    """Apply only the three punch edits and preserve all other caller bytes."""
    validate_plan(plan, reference_frt, reference_lua)
    if not plan['luaEdits']:
        return data
    text = data.decode('utf-8')
    newline = '\r\n' if b'\r\n' in data else '\n'
    require(newline == '\n' or data.count(b'\n') == data.count(b'\r\n'), 'Mixed caller Lua newlines')
    require(reverse or 'punchPlacement=' not in text, 'Punch placement already applied')
    for edit in reversed(plan['luaEdits']) if reverse else plan['luaEdits']:
        before, after = (edit['after'], edit['before']) if reverse else (edit['before'], edit['after'])
        before = before.replace('\n', newline)
        after = after.replace('\n', newline)
        require(text.count(before) == 1, 'Conflicting/missing owned Lua anchor')
        text = text.replace(before, after, 1)
    return text.encode('utf-8')
