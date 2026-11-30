(function (root, factory) {
    if (typeof module === "object" && module.exports) {
        module.exports = factory(require("./polygon-clipping.js"));
    } else {
        root.PlannerGeometry = factory(root.polygonClipping);
    }
})(typeof window === "undefined" ? globalThis : window, function (clip) {
    "use strict";

    const categories = {
        room: "#a9bde6", asset: "#c1a8eb", "no-touch": "#e28775", protected: "#e7b65c",
        muster: "#65d8bb", cqc: "#f5a6ca", shooting: "#f2b577", circle: "#65cce3",
        staff: "#afb8ef", duty: "#c5d682"
    };
    const wallBuffer = 0.20;
    const deckHeightBand = 0.12;
    const epsilon = 1e-7;
    const finite = Number.isFinite;
    const distance = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);

    function world(matrix, point) {
        return {
            x: matrix[0] * point.x + matrix[2] * point.z + matrix[4],
            z: matrix[1] * point.x + matrix[3] * point.z + matrix[5]
        };
    }

    function local(matrix, point) {
        const [a, b, c, d, tx, tz] = matrix;
        const det = a * d - b * c;
        if (Math.abs(det) < 1e-9) throw new Error("Singular platform transform");
        const x = point.x - tx;
        const z = point.z - tz;
        return {x: (d * x - c * z) / det, z: (a * z - b * x) / det};
    }

    function ringArea(ring) {
        if (!ring.length) return 0;
        const [x, z] = ring[0];
        let twiceArea = 0;
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
            twiceArea += (ring[j][0] - x) * (ring[i][1] - z) - (ring[j][1] - z) * (ring[i][0] - x);
        }
        return twiceArea / 2;
    }

    function area(polygons) {
        return polygons.reduce((sum, polygon) => sum + polygon.reduce((total, ring, index) => {
            return total + Math.abs(ringArea(ring)) * (index === 0 ? 1 : -1);
        }, 0), 0);
    }

    function triangleSize(floor) {
        return (floor.contours || []).reduce((sum, contour) => {
            return sum + (contour.kind === "nav_triangle" ? Math.abs(ringArea(contour.points)) : 0);
        }, 0);
    }

    function biggestConnectedArea(members) {
        const parents = [];
        const sizes = [];
        const shared = new Map();
        function root(i) {
            while (i !== parents[i]) {
                parents[i] = parents[parents[i]];
                i = parents[i];
            }
            return i;
        }
        const key = point => point.map(value => Math.round(value * 100)).join(",");
        for (const floor of members) {
            for (const triangle of floor.contours) {
                if (triangle.kind !== "nav_triangle") continue;
                const size = Math.abs(ringArea(triangle.points));
                if (size < epsilon) continue;
                const index = parents.length;
                parents.push(index);
                sizes.push(size);
                const vertices = triangle.points.map(key);
                vertices.forEach((vertex, i) => {
                    const edge = [vertex, vertices[(i + 1) % vertices.length]].sort().join("|");
                    if (!shared.has(edge)) shared.set(edge, index);
                    const other = root(shared.get(edge));
                    const current = root(index);
                    if (current !== other) {
                        parents[other] = current;
                        sizes[current] += sizes[other];
                    }
                });
            }
        }
        return parents.reduce((largest, parent, i) => parent === i ? Math.max(largest, sizes[i]) : largest, 0);
    }

    function ordinal(n) {
        const suffix = [11, 12, 13].includes(n % 100) ? "th" : ({1:"st", 2:"nd", 3:"rd"}[n % 10] || "th");
        return n + suffix;
    }

    function deckOptions(platform, reviewed = [], names = new Map(), custom = []) {
        const sizes = new Map(platform.floors.map(floor => [floor.id, triangleSize(floor)]));
        const native = platform.floors.filter(floor => sizes.get(floor.id) > epsilon && finite(floor.worldY))
            .sort((a, b) => a.worldY - b.worldY);
        const bands = [];
        for (const floor of native) {
            const previous = bands.at(-1);
            if (previous && floor.worldY - previous[0].worldY <= deckHeightBand + epsilon) previous.push(floor);
            else bands.push([floor]);
        }
        const surveys = bands.map(members => {
            const representative = members.reduce((a, b) => sizes.get(a.id) >= sizes.get(b.id) ? a : b);
            const y = representative.worldY;
            const relativeY = y - (platform.worldY || 0);
            return {id:"deck:" + representative.id, representative, members, y, relativeY,
                connectedArea:biggestConnectedArea(members), source:"mapped deck"};
        });
        const main = surveys.filter(group => Math.abs(group.relativeY) <= 0.35)
            .sort((a, b) => b.connectedArea - a.connectedArea)[0];
        const reviewedById = new Map(reviewed.map(entry => [entry.floorId, entry]));
        const core = surveys.filter(group => {
            const review = reviewedById.get(group.representative.id);
            return group === main || (review ? review.kind !== "detail" :
                group.connectedArea >= 30 && Math.abs(group.relativeY) >= 1.15);
        });
        const heightOrigin = main?.y ?? platform.worldY ?? 0;
        const upper = core.filter(group => group !== main && group.y > heightOrigin);
        const lower = core.filter(group => group !== main && group.y < heightOrigin).reverse();
        core.forEach(group => {
            const entry = reviewedById.get(group.representative.id);
            group.label = group === main ? "Main floor" : group.y > heightOrigin
                ? ordinal(upper.indexOf(group) + 2) + " floor"
                : "Lower " + (lower.indexOf(group) + 1);
            if (entry) {
                group.label = entry.label;
                group.source = entry.source || group.source;
            }
            group.label = names.get(group.representative.id) || group.label;
            group.group = entry?.kind === "roof" ? "Roofs" : "Decks";
        });
        const raw = platform.floors.map(floor => ({
            id:"raw:" + floor.id, representative:floor, members:[floor], y:floor.worldY,
            label:names.get(floor.id) || floor.label, group:"Survey layers",
            source:sizes.get(floor.id) > epsilon ? "individual navigation surface" : "geometry reference"
        }));
        const customOptions = custom.map(floor => ({
            id:"raw:" + floor.id, representative:floor, members:[floor], y:floor.worldY,
            label:floor.label, group:floor.reference ? "Roofs" : "Your floors",
            source:floor.reference ? "roof reference for survey" : "user-defined level" 
        }));
        return {decks:[...core].reverse(), raw, custom:customOptions, main:main?.id ?? core.at(-1)?.id};
    }

    function viewForFloor(options, floorId) {
        return options.decks.find(view => view.members.some(floor => floor.id === floorId))
            || options.raw.find(view => view.representative.id === floorId)
            || options.custom.find(view => view.representative.id === floorId);
    }

    function heading(from, to) {
        return normalizeAngle(Math.atan2(to.x - from.x, to.z - from.z) * 180 / Math.PI);
    }

    function normalizeAngle(angle) {
        return ((angle % 360) + 360) % 360;
    }

    function snap(value, step) {
        return step > 0 ? Math.round(value / step) * step : value;
    }

    function shapePoints(mark) {
        if (mark.kind !== "circle") return mark.vertices;
        const center = mark.vertices[0];
        return Array.from({length:96}, (_, i) => {
            const theta = i * 2 * Math.PI / 96;
            return {x:center.x + Math.cos(theta) * mark.radius, z:center.z + Math.sin(theta) * mark.radius};
        });
    }

    function center(mark) {
        if (mark.kind !== "polygon") return mark.vertices[0];
        const origin = mark.vertices[0];
        let area2 = 0;
        let x = 0;
        let z = 0;
        for (let i = 0, j = mark.vertices.length - 1; i < mark.vertices.length; j = i++) {
            const a = mark.vertices[j];
            const b = mark.vertices[i];
            const cross = (a.x - origin.x) * (b.z - origin.z) - (b.x - origin.x) * (a.z - origin.z);
            area2 += cross;
            x += (a.x + b.x - 2 * origin.x) * cross;
            z += (a.z + b.z - 2 * origin.z) * cross;
        }
        if (Math.abs(area2) < epsilon) return origin;
        return {x:origin.x + x / (3 * area2), z:origin.z + z / (3 * area2)};
    }

    function rotate(mark, angle) {
        const radians = (angle - mark.heading) * Math.PI / 180;
        if (mark.kind !== "polygon") return {...mark, heading:normalizeAngle(angle)};
        const pivot = center(mark);
        return {...mark, heading:normalizeAngle(angle), vertices:mark.vertices.map(point => {
            const dx = point.x - pivot.x;
            const dz = point.z - pivot.z;
            return {...point, x:pivot.x + dx * Math.cos(radians) + dz * Math.sin(radians),
                z:pivot.z + dz * Math.cos(radians) - dx * Math.sin(radians)};
        })};
    }

    function along(a, b, point) {
        const dx = b.x - a.x;
        const dz = b.z - a.z;
        const t = Math.min(1, Math.max(0, ((point.x - a.x) * dx + (point.z - a.z) * dz) / (dx * dx + dz * dz || 1)));
        return {x:a.x + t * dx, z:a.z + t * dz};
    }

    function cross(a, b, c) {
        return (b.x - a.x) * (c.z - a.z) - (b.z - a.z) * (c.x - a.x);
    }

    function segmentsIntersect(a, b, c, d) {
        return (cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0)
            || [[a,b,c], [a,b,d], [c,d,a], [c,d,b]].some(([p,q,r]) => distance(along(p,q,r),r) < epsilon);
    }

    function validPolygon(points) {
        if (points.length < 3 || points.length > 128 || Math.abs(ringArea(points.map(p => [p.x,p.z]))) < epsilon) return false;
        for (let i = 0; i < points.length; i++) {
            const next = (i + 1) % points.length;
            if (distance(points[i], points[next]) < epsilon) return false;
            for (let j = i + 2; j < points.length; j++) {
                if (i === 0 && j === points.length - 1) continue;
                if (segmentsIntersect(points[i], points[next], points[j], points[(j + 1) % points.length])) return false;
            }
        }
        return true;
    }

    function inRing(point, ring) {
        let inside = false;
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
            const [ax, az] = ring[i], [bx, bz] = ring[j];
            if (distance(point, along({x:ax,z:az}, {x:bx,z:bz}, point)) < epsilon) return true;
            if ((az > point.z) !== (bz > point.z) && point.x < (bx - ax) * (point.z - az) / (bz - az) + ax) inside = !inside;
        }
        return inside;
    }

    function inRegion(point, polygons) {
        return polygons.some(([outer, ...holes]) => inRing(point, outer) && !holes.some(hole => inRing(point, hole)));
    }

    function polygon(points) {
        return [points.map(point => [Math.round(point.x * 1e5) / 1e5, Math.round(point.z * 1e5) / 1e5])];
    }

    function floorRegion(platform, view, references) {
        const triangles = [];
        const seen = new Set();
        for (const floor of view.members) {
            for (const contour of floor.contours || []) {
                if (contour.kind !== "nav_triangle" || Math.abs(ringArea(contour.points)) < epsilon) continue;
                const poly = polygon(contour.points.map(([x,z]) => world(platform.matrix, {x,z})));
                const key = poly[0].map(point => point.join(",")).sort().join("|");
                if (!seen.has(key)) {
                    seen.add(key);
                    triangles.push(poly);
                }
            }
        }
        if (!triangles.length) return {surface:[], walls:[], usable:[], surveyed:false};
        const surface = clip.union(...triangles);
        const obstacles = [];
        for (const ref of references) {
            for (const contour of ref.contours || []) {
                if (contour.kind !== "wall_segment" || contour.points.length !== 2) continue;
                const [a,b] = contour.points.map(([x,z]) => world(platform.matrix, {x,z}));
                const length = distance(a,b);
                if (length < epsilon) continue;
                const dx = (b.x - a.x) * wallBuffer / length;
                const dz = (b.z - a.z) * wallBuffer / length;
                obstacles.push(polygon([
                    {x:a.x-dx-dz,z:a.z-dz+dx}, {x:b.x+dx-dz,z:b.z+dz+dx},
                    {x:b.x+dx+dz,z:b.z+dz-dx}, {x:a.x-dx+dz,z:a.z-dz-dx}
                ]));
            }
        }
        const walls = obstacles.length ? clip.intersection(surface, clip.union(...obstacles)) : [];
        return {surface, walls, usable:walls.length ? clip.difference(surface, walls) : surface, surveyed:true};
    }

    function usablePlacement(mark, view, region, protectedMarks = []) {
        const evidence = {layers:view.members.map(floor => ({id:floor.id, worldY:floor.worldY})),
            mappedWalls:region.walls.length > 0};
        if (!region.surveyed) return {status:"unsurveyed", ...evidence};
        if (!finite(mark.worldY) || !view.members.some(floor => finite(floor.worldY) && Math.abs(floor.worldY - mark.worldY) <= 0.20)) {
            return {status:"check-height", ...evidence};
        }
        const masks = protectedMarks.filter(row => row.id !== mark.id && row.kind !== "point" &&
            finite(row.worldY) && Math.abs(row.worldY - mark.worldY) <= 0.20 &&
            (row.kind !== "polygon" || validPolygon(row.vertices)));
        const cuts = masks.map(row => polygon(shapePoints(row)));
        if (mark.kind === "point") {
            const point = mark.vertices[0];
            const onDeck = inRegion(point, region.surface);
            const atWall = inRegion(point, region.walls);
            const protectedPoint = masks.some(row => inRing(point, shapePoints(row).map(p => [p.x,p.z])));
            return {status:onDeck && !atWall && !protectedPoint ? "covered" : "outside",
                point:onDeck && !atWall && !protectedPoint ? point : null,
                reason:!onDeck ? "outside mapped floor" : atWall ? "mapped wall" : protectedPoint ? "protected area" : null,
                ...evidence};
        }
        if (mark.kind === "polygon" && !validPolygon(mark.vertices)) return {status:"invalid-outline", ...evidence};
        const outline = polygon(shapePoints(mark));
        const requestedAreaM2 = area([outline]);
        const onDeck = clip.intersection(outline, region.surface);
        const onFloorAreaM2 = area(onDeck);
        let usable = region.walls.length ? clip.difference(onDeck, region.walls) : onDeck;
        if (usable.length && cuts.length) usable = clip.difference(usable, ...cuts);
        const usableAreaM2 = area(usable);
        const status = usableAreaM2 < epsilon ? "outside" : requestedAreaM2 - usableAreaM2 < 0.001 ? "covered" : "partial";
        return {status, requestedAreaM2, onFloorAreaM2, usableAreaM2, worldXZ:usable,
            circleApproximation:mark.kind === "circle" ? 96 : undefined, ...evidence};
    }

    return {categories, wallBuffer, world, local, distance, ringArea, area, deckOptions, viewForFloor,
        heading, normalizeAngle, snap, shapePoints, center, rotate, along, validPolygon, inRing, inRegion,
        floorRegion, usablePlacement};
});