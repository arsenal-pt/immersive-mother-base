"use strict";

// Use the same registered deck surfaces, wall bands and exclusion outlines as the planner.
const fs = require("node:fs");
const path = require("node:path");

function hull(points) {
    const sorted = [...points].sort((a, b) => a.x - b.x || a.z - b.z);
    function boundary(order) {
        const edge = [];
        for (const point of order) {
            while (edge.length >= 2) {
                const a = edge[edge.length - 2], b = edge[edge.length - 1];
                if ((b.x-a.x)*(point.z-a.z) - (b.z-a.z)*(point.x-a.x) > 0) break;
                edge.pop();
            }
            edge.push(point);
        }
        return edge.slice(0, -1);
    }
    return [...boundary(sorted), ...boundary(sorted.reverse())];
}

// Return distances along AB where it meets CD, including collinear overlap endpoints.
function crossings(a, b, c, d) {
    const dx = b.x-a.x, dz = b.z-a.z, ex = d.x-c.x, ez = d.z-c.z;
    const cx = c.x-a.x, cz = c.z-a.z, denom = dx*ez-dz*ex;
    const eps = 1e-9;
    if (Math.abs(denom) > eps) {
        const t = (cx*ez-cz*ex)/denom, u = (cx*dz-cz*dx)/denom;
        return t >= -eps && t <= 1+eps && u >= -eps && u <= 1+eps ? [Math.max(0, Math.min(1,t))] : [];
    }
    if (Math.abs(cx*dz-cz*dx) > eps) return [];
    const length2 = dx*dx+dz*dz;
    const t0 = (cx*dx+cz*dz)/length2, t1 = ((d.x-a.x)*dx+(d.z-a.z)*dz)/length2;
    const lo = Math.max(0, Math.min(t0,t1)), hi = Math.min(1, Math.max(t0,t1));
    return lo <= hi+eps ? [lo,hi] : [];
}

function spanOnDeck(station, G, deck, region, masks) {
    const [a,b] = station.points;
    if (station.points.length !== 2 || G.distance(a,b) < 1e-6) throw Error("Missing standing partner");
    const cuts = [0,1];
    function inspectRing(ring, blocked) {
        for (let i=0; i<ring.length; ++i) {
            const c = ring[i], d = ring[(i+1)%ring.length];
            const meets = crossings(a,b,{x:c[0],z:c[1]},{x:d[0],z:d[1]});
            if (blocked && meets.length) throw Error("Standing pair crosses a wall or protected area");
            cuts.push(...meets);
        }
    }
    for (const poly of region.surface) for (const ring of poly) inspectRing(ring, false);
    for (const poly of region.walls) for (const ring of poly) inspectRing(ring, true);
    for (const mask of masks.filter(row => Math.abs(row.worldY-a.y) <= .20)) {
        if (mask.kind === "point") {
            const p = mask.vertices[0];
            if (crossings(a,b,p,p).length) throw Error("Standing pair crosses a protected point");
        } else {
            inspectRing(G.shapePoints(mask).map(p => [p.x,p.z]), true);
        }
    }
    cuts.sort((x,y) => x-y);
    const probes = cuts.concat(cuts.slice(1).map((end,i) => (end+cuts[i])/2));
    for (const t of probes) {
        const point = {x:a.x+t*(b.x-a.x), y:a.y, z:a.z+t*(b.z-a.z)};
        const mark = {id:"standing-pair-" + station.slot, kind:"point", worldY:a.y, vertices:[point]};
        if (G.usablePlacement(mark,deck,region,masks).status !== "covered")
            throw Error("Standing pair crosses a mapped wall, protected area or deck edge");
    }
    return {station:station.slot, nodes:2, markSeparationMetres:G.distance(a,b)};
}

function check({ source, geometry, annotations, stations, platformId, floorId }) {
    const G = require(path.join(source, "map-geometry.js"));
    const clip = require(path.join(source, "polygon-clipping.js"));
    const survey = JSON.parse(fs.readFileSync(geometry, "utf8"));
    const refs = JSON.parse(fs.readFileSync(path.join(source,"workspace-references.json"), "utf8"));
    const platform = survey.layouts.find(layout => String(layout.id) === "3").platforms.find(p => p.id === platformId);
    const deck = G.viewForFloor(G.deckOptions(platform, refs.decks[platformId] || []), floorId);
    if (!deck || !deck.members.some(x => x.id === floorId))
        throw Error("Unknown Command 1 deck");
    const memberIds = new Set(deck.members.map(row => row.id));
    const wallIds = new Set((refs.walls[platformId] || []).filter(row => memberIds.has(row.floorId)).map(row => row.referenceId));
    const walls = platform.referenceLayers.filter(row => wallIds.has(row.id));
    const region = G.floorRegion(platform, deck, walls);
    const masks = [...annotations, ...refs.features].filter(row =>
        row.layoutId === "3" && row.platformId === platformId && memberIds.has(row.floorId) &&
        ["no-touch","protected"].includes(row.category));
    for (const mask of masks) {
        if (!Number.isFinite(mask.worldY) || !["circle","polygon","point"].includes(mask.kind) ||
            !Array.isArray(mask.vertices) || !mask.vertices.length ||
            mask.vertices.some(p => !Number.isFinite(p.x) || !Number.isFinite(p.z)) ||
            (mask.kind === "polygon" && !G.validPolygon(mask.vertices)) ||
            (mask.kind === "circle" && !(Number.isFinite(mask.radius) && mask.radius > 0))) {
            throw Error("Invalid protected outline in the selected deck");
        }
    }
    if (stations.some(station => station.kind === "standing-pair")) {
        if (stations.length !== 2 || !stations.every(station => station.kind === "standing-pair"))
            throw Error("Both standing pairs must be reviewed together");
        const results = stations.map(station => spanOnDeck(station,G,deck,region,masks));
        if (crossings(...stations[0].points,...stations[1].points).length) throw Error("The two standing pairs overlap");
        return {platform:platformId, floor:floorId, stations:results, wallLayers:walls.length, protectedMarks:masks.length,
            scope:"Two standing positions and the line between them on the surveyed deck. Foot contact and walking arrival require gameplay."};
    }
    const hulls = [], checks = [];
    for (const station of stations) {
        const polygon = hull(station.points);
        const mark = {id:"compiled-station-" + station.slot, worldY:station.points[0].y, kind:"polygon", vertices:polygon};
        const area = G.usablePlacement(mark, deck, region, masks);
        const onDeck = station.points.every(point =>
            G.usablePlacement({...mark,kind:"point",vertices:[point]},deck,region,masks).status === "covered");
        if (!onDeck || area.status !== "covered" || Math.abs(area.requestedAreaM2 - area.usableAreaM2) > 1e-7)
            throw Error("Station " + station.slot + " crosses a mapped wall, protected area or deck edge");
        const ring = polygon.map(p => [p.x, p.z]);
        if (masks.some(m => m.kind === "point" && Math.abs(m.worldY - mark.worldY) <= .20 && G.inRing(m.vertices[0],ring)))
            throw Error("Station " + station.slot + " contains a marked protected point");
        hulls.push([ring.concat([ring[0]])]);
        checks.push({station:station.slot, areaM2:area.requestedAreaM2, nodes:station.points.length});
    }
    if (G.area(clip.intersection(hulls[0],hulls[1])) > 1e-8)
        throw Error("The two station footprints overlap");
    return {platform:platformId, floor:floorId, stations:checks, wallLayers:walls.length, protectedMarks:masks.length,
        scope:"Mapped approach and standing footprint. Loaded collision, reachability and body clearance still require gameplay."};
}

try {
    process.stdout.write(JSON.stringify(check(JSON.parse(fs.readFileSync(0, "utf8")))));
} catch (error) {
    process.stderr.write(error.message + "\n");
    process.exitCode = 1;
}
