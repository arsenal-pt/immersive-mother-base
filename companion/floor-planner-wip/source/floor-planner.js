/* Local placement drafts and reference views. All game layout records are read-only baselines. */
(() => {
    "use strict";
    const G = window.PlannerGeometry;
    const $ = id => document.getElementById(id);
    const svg = $("plan");
    const draftKey = "motherbase-floorplanner-draft-v1";
    const categoryName = {
        muster:"Muster", cqc:"CQC", circle:"Gathering", duty:"Service or duty", asset:"Fixture or asset",
        room:"Room", shooting:"Shooting practice", staff:"Staff", protected:"Protected", "no-touch":"No-touch"
    };
    const layerControls = ["draft-layer","mod-layer","stock-layer","photo-layer","wall-layer","roof-layer","labels","grid-layer","nav-layer"];
    const escape = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
    const clone = value => structuredClone(value);
    const format = (n, digits = 2) => n == null ? "Unknown" : Number(n.toFixed(digits)).toLocaleString("en", {maximumFractionDigits:digits});
    const view = {x:0,z:0,w:850,h:600,scale:8};
    const regions = new Map();
    const floorCache = new Map();
    const stationDrills = new Map();
    const drills = [
        {id:"arm-check",label:"Arm check",hash:"#training-stations"},
        {id:"standing-punch",label:"Standing punch",hash:"#standing-punch"},
        {id:"gun-counter",label:"Gun counter",hash:"#gun-counter"}
    ];
    const undo = [];
    const redo = [];
    let geometry, revision, draft, savedRevision, references;
    let floorOptions, selection = null, selectedPhoto = null;
    let tool = "select", pending = [], gesture = null, spacePressed = false;
    let dirty = false, saving = false, timer = null, backup = null, ready = false, mapFrame = null;
    let playerSample = null, playerSeenAt = 0;
    let selectionResult = null, baseKey = null;
    let svgGrid, svgBase, svgItems;

    const layout = () => geometry.layouts.find(item => String(item.id) === $("layout").value);
    const platform = () => layout()?.platforms.find(item => item.id === $("platform").value);
    const floor = () => floorOptions && [...floorOptions.decks,...floorOptions.raw,...floorOptions.custom].find(item => item.id === $("floor").value);
    const mark = () => selection?.type === "draft" ? draft.annotations.find(item => item.id === selection.id) : null;
    const feature = () => selection?.type === "feature" ? references.features.find(item => item.id === selection.id) : null;
    const height = () => floor()?.y ?? null;
    const step = () => Number($("snap").value);
    const isBlocked = row => row.category === "protected" || row.category === "no-touch";
    const project = p => [view.w / 2 - (p.x - view.x) * view.scale, view.h / 2 - (p.z - view.z) * view.scale];
    const unproject = ([x,y]) => ({x:view.x - (x - view.w / 2) / view.scale, z:view.z - (y - view.h / 2) / view.scale});
    const snapPoint = (p, spacing = step()) => ({x:G.snap(p.x,spacing), z:G.snap(p.z,spacing)});
    const path = (points, closed = false) => points.map(([x,y],i) => (i ? "L" : "M") + x + " " + y).join("") + (closed ? "Z" : "");
    const multiPath = (region, transform = p => p) => region.map(poly => poly.map(ring => path(ring.map(transform),true)).join("")).join("");
    const warning = (message, error = false) => {
        $("status").textContent = message;
        $("status").classList.toggle("error", error);
    };

    function applyOptions(node, entries, selected) {
        node.replaceChildren();
        const groups = new Map();
        for (const entry of entries) {
            let parent = node;
            if (entry.group) {
                if (!groups.has(entry.group)) {
                    const group = document.createElement("optgroup");
                    group.label = entry.group;
                    groups.set(entry.group, group);
                    node.append(group);
                }
                parent = groups.get(entry.group);
            }
            const option = document.createElement("option");
            option.value = entry.id;
            option.textContent = entry.label;
            parent.append(option);
        }
        if (entries.some(item => item.id === selected)) node.value = selected;
    }

    function optionsFor(p) {
        const layoutId = String(geometry.layouts.find(item => item.platforms.includes(p)).id);
        const id = layoutId + "|" + p.id;
        if (!floorCache.has(id)) {
            const names = new Map((draft.floorLabels || []).filter(x => x.layoutId === layoutId && x.platformId === p.id)
                .map(x => [x.floorId,x.label]));
            const custom = draft.customFloors.filter(x => x.layoutId === layoutId && x.platformId === p.id);
            const knownRoofs = (references.extraFloors?.[p.id] || []).map(row => ({...row,reference:true}));
            const combined = [...knownRoofs.map(row => custom.find(item => item.id === row.id)
                ? {...row,label:custom.find(item => item.id === row.id).label} : row),
                ...custom.filter(row => !knownRoofs.some(item => item.id === row.id))];
            floorCache.set(id, G.deckOptions(p,references.decks[p.id] || [],names,combined));
        }
        return floorCache.get(id);
    }

    function findPlatform(row) {
        return geometry.layouts.find(item => String(item.id) === row.layoutId)?.platforms.find(item => item.id === row.platformId);
    }

    function boundView(row, p) {
        if (!p) return null;
        if (p.id === platform()?.id && floor()?.members.some(x => x.id === row.floorId)) return floor();
        return G.viewForFloor(optionsFor(p), row.floorId);
    }

    function wallReferences(p, deck) {
        const floorIds = new Set(deck.members.map(x => x.id));
        const referenceIds = (references.walls[p.id] || []).filter(entry => floorIds.has(entry.floorId)).map(entry => entry.referenceId);
        return (p.referenceLayers || []).filter(entry => referenceIds.includes(entry.id));
    }

    function regionFor(p, deck) {
        const id = p.id + "|" + deck.id;
        if (!regions.has(id)) regions.set(id, G.floorRegion(p,deck,wallReferences(p,deck)));
        return regions.get(id);
    }

    function fitsFloor(row, deck = floor()) {
        return !deck || deck.members.some(member => member.id === row.floorId);
    }

    function fitsLocation(row) {
        return row.layoutId === String(layout().id) && (!platform() || row.platformId === platform().id) && fitsFloor(row);
    }

    function linkedDrill() {
        return drills.find(drill => drill.hash === location.hash && Array.from($("training-drill").options).some(option => option.value === drill.id));
    }

    function matchesDrill(row) {
        const drill = stationDrills.get(row.id);
        return !drill || drill === $("training-drill").value;
    }

    function visibleMarks() {
        return $("draft-layer").checked ? draft.annotations.filter(row => fitsLocation(row) && matchesDrill(row)) : [];
    }

    function visibleFeatures() {
        if (!platform()) return [];
        return references.features.filter(row => fitsLocation(row) && matchesDrill(row) && $(row.layer + "-layer").checked);
    }

    function currentPhotos() {
        if (!platform()) return [];
        return references.photos.filter(row => fitsLocation(row));
    }

    function inspect(row) {
        const p = findPlatform(row);
        // Exports always use the saved deck binding. An advanced raw-height filter only changes the drawing.
        const deck = p && G.viewForFloor(optionsFor(p), row.floorId);
        if (!deck) return {status:"unsurveyed",layers:[]};
        try {
            const masks = [...draft.annotations,...references.features].filter(mask => mask.layoutId === row.layoutId &&
                mask.platformId === row.platformId && fitsFloor(mask,deck) && isBlocked(mask));
            return G.usablePlacement(row,deck,regionFor(p,deck),masks);
        } catch (error) {
            console.error(error);
            return {status:"geometry-error",layers:deck.members.map(x => ({id:x.id,worldY:x.worldY}))};
        }
    }

    function placementRecord(row) {
        const p = findPlatform(row);
        const info = inspect(row);
        return {
            annotationId:row.id, layoutId:row.layoutId, platformId:row.platformId, floorId:row.floorId,
            geometryRevision:revision, label:row.label, category:row.category, notes:row.notes,
            baselineFeatureId:row.id.startsWith("edit-") ? row.id.slice(5) : null,
            worldY:row.worldY, heading:row.heading, kind:row.kind, radius:row.radius,
            requestedWorldVertices:row.vertices,
            platformMatrix:p?.matrix,
            usablePlacement:info,
            link:location.origin + "/#annotation=" + encodeURIComponent(row.id)
        };
    }

    function showResult(info) {
        const node = $("coverage-result");
        node.dataset.status = info.status;
        if (info.status === "covered" && info.point) {
            node.textContent = "Point is on the mapped floor. Heading 0° points toward +Z.";
        } else if (info.status === "covered" || info.status === "partial" || (info.status === "outside" && info.requestedAreaM2 != null)) {
            const percent = info.requestedAreaM2 ? Math.min(100, Math.round(info.usableAreaM2 / info.requestedAreaM2 * 100)) : 0;
            node.textContent = format(info.usableAreaM2,1) + " of " + format(info.requestedAreaM2,1) + " m² usable on the map (" + percent + "%)."
                + (info.status === "partial" ? " Only the filled area is included." : info.status === "outside" ? " Move it or choose another floor." : "");
        } else {
            const messages = {
                outside:"Point is " + (info.reason || "outside the mapped floor") + ".",
                "check-height":"The height and floor disagree. Use Move to floor to choose the intended deck.",
                "invalid-outline":"The polygon crosses itself or has a collapsed edge.",
                unsurveyed:"This level has no mapped walking surface. Keep this as a location note until it is surveyed.",
                "geometry-error":"The map could not calculate a usable region here. Keep the mark for review."
            };
            node.textContent = messages[info.status] || "Placement needs review.";
        }
    }

    function select(item, {link = true} = {}) {
        selection = item;
        updateInspector(link);
        renderList();
        scheduleMap();
    }

    function updateInspector(link = false) {
        const row = mark();
        const known = feature();
        $("editor").hidden = !row;
        if ($("move-pair")) $("move-pair").hidden = !standingReference(row);
        $("feature-card").hidden = !known;
        $("empty-selection").hidden = !!(row || known);
        if (row) {
            $("label").value = row.label;
            $("notes").value = row.notes;
            $("heading").value = Number(row.heading.toFixed(2));
            $("height").value = row.worldY ?? "";
            $("radius").value = row.radius;
            $("radius-label").hidden = row.kind !== "circle";
            $("vertices").value = row.vertices.map(p => p.x + ", " + p.z).join("\n");
            $("category").value = row.category;
            const options = optionsFor(findPlatform(row));
            applyOptions($("move-floor"), [...options.decks, ...options.custom, ...($("raw-layers").checked ? options.raw : [])],
                G.viewForFloor(options,row.floorId)?.id);
            $("binding").textContent = row.id + "\n" + row.platformId + " / " + row.floorId;
            const payload = placementRecord(row);
            selectionResult = payload.usablePlacement;
            showResult(selectionResult);
            $("location-reference").value = JSON.stringify(payload,null,2);
            if (link) history.replaceState(null,"", "#annotation=" + encodeURIComponent(row.id));
        } else {
            selectionResult = null;
            if (known) {
                $("feature-title").textContent = known.label;
                $("feature-source").textContent = known.source;
                $("feature-description").textContent = known.description || "";
                $("edit-feature").textContent = known.layer === "mod" ? "Edit in draft" : "Mark this location";
            }
        }
    }

    function renderList() {
        const term = $("item-search").value.trim().toLowerCase();
        const rows = [...visibleMarks().map(row => ({row,type:"draft"})),...visibleFeatures().map(row => ({row,type:"feature"}))];
        const matches = rows.filter(({row}) => [row.label,categoryName[row.category],row.source].join(" ").toLowerCase().includes(term));
        $("count").textContent = String(matches.length);
        $("annotations").replaceChildren(...matches.map(({row,type}) => {
            const button = document.createElement("button");
            button.type = "button";
            const dot = document.createElement("span");
            dot.className = "dot " + (type === "draft" ? "draft" : row.layer);
            button.append(dot, document.createTextNode(row.label || categoryName[row.category]));
            button.setAttribute("aria-current", String(selection?.id === row.id && selection?.type === type));
            button.addEventListener("click", () => {
                setTool("select");
                select({type,id:row.id});
                centerView(G.center(row));
            });
            return button;
        }));
    }

    function refreshPhotos() {
        const photos = currentPhotos();
        if (!photos.some(photo => photo.id === selectedPhoto)) selectedPhoto = photos[0]?.id ?? null;
        const index = photos.findIndex(photo => photo.id === selectedPhoto);
        const photo = photos[index];
        $("photo-content").hidden = !photo;
        $("no-photo").hidden = !!photo;
        $("no-photo").textContent = platform() ? "This floor has no saved game views yet." : "Choose a platform to see its game views.";
        $("photo-count").textContent = photo ? (index + 1) + " / " + photos.length : "";
        if (!photo) return;
        $("photo").src = photo.url;
        $("photo").alt = photo.label;
        $("photo-title").textContent = photo.label;
        $("photo-subtitle").textContent = photo.caption;
        $("previous-photo").disabled = photos.length < 2;
        $("next-photo").disabled = photos.length < 2;
    }

    function showPhoto(id, locate = false) {
        const photo = currentPhotos().find(item => item.id === id);
        if (!photo) return;
        selectedPhoto = id;
        refreshPhotos();
        if (locate) {
            $("photo-layer").checked = true;
            centerView(photo.camera);
        }
        scheduleMap();
    }

    function refreshLocation({platformId = $("platform").value, deckId = null, keepSelection = false, refit = true} = {}) {
        const selectedLayout = layout();
        applyOptions($("platform"), [{id:"*",label:"Whole base (" + selectedLayout.platforms.length + " platforms)"},
            ...selectedLayout.platforms.map(row => ({id:row.id,label:row.label}))], platformId);
        const p = platform();
        floorOptions = p ? optionsFor(p) : null;
        const choices = floorOptions ? [...floorOptions.decks,...floorOptions.custom] : [];
        if (floorOptions && $("raw-layers").checked) choices.push(...floorOptions.raw);
        if (deckId && !choices.some(item => item.id === deckId)) {
            const legacy = floorOptions?.raw.find(item => item.id === deckId);
            if (legacy) choices.push(legacy);
        }
        applyOptions($("floor"), [...choices,{id:"*",label:p ? "All levels" : "Choose a platform"}],
            deckId || floorOptions?.main || choices[0]?.id || "*");
        $("floor").disabled = !p;
        $("add-floor").disabled = !p;
        $("rename-floor").disabled = !floor() || !!floor()?.representative.reference;
        const deck = floor();
        if (deck?.group === "Roofs") $("roof-layer").checked = true;
        $("map-platform").textContent = p?.label || "Mother Base";
        $("map-floor").textContent = deck?.label || (p ? "All levels" : "Platform overview");
        $("floor-info").textContent = deck ? (deck.y == null ? "Height unknown" : "Y " + format(deck.y,3) + " m")
            + " · " + deck.source : p ? "Choose a floor for placement." : "Select a platform to open its decks.";
        $("evidence").textContent = [
            ...(deck?.representative?.notes || []), ...(p?.gaps || []),
            ...((deck?.members || []).map(item => item.id)),
            ...(deck && wallReferences(p,deck).length ? ["Mapped wall lines exclude a 0.20 m band on either side in placement results."] : [])
        ].join("\n");
        if (!keepSelection) selection = null;
        pending = [];
        refreshPhotos();
        updateInspector();
        renderList();
        updateTool();
        baseKey = null;
        if (refit) fit();
        else scheduleMap();
    }


    function linkedAnnotation() {
        const prefix = "#annotation=";
        if (!location.hash.startsWith(prefix)) return null;
        try {
            const id = decodeURIComponent(location.hash.slice(prefix.length));
            return draft.annotations.find(row => row.id === id) || null;
        } catch (_) {
            return null;
        }
    }

    function showTrainingStations(updateLink = true) {
        const drill = drills.find(item => item.id === $("training-drill").value);
        const nodes = references.features.filter(row => row.stationNode && matchesDrill(row));
        if (!nodes.length) return;
        const first = nodes[0];
        $("item-search").value = "";
        $("layout").value = first.layoutId;
        $("mod-layer").checked = true;
        const deck = G.viewForFloor(optionsFor(findPlatform(first)),first.floorId);
        refreshLocation({platformId:first.platformId,deckId:deck.id,refit:false});
        setTool("select");
        const placements = visibleMarks().filter(row => stationDrills.get(row.id) === drill.id);
        const points = [...nodes,...placements].map(row => row.vertices[0]);
        const xs = points.map(p => p.x), zs = points.map(p => p.z);
        const xmin = Math.min(...xs), xmax = Math.max(...xs);
        const zmin = Math.min(...zs), zmax = Math.max(...zs);
        view.scale = Math.min(90, Math.max(.05, Math.min(view.w/(xmax-xmin+2),view.h/(zmax-zmin+2))));
        centerView({x:(xmin+xmax)/2,z:(zmin+zmax)/2});
        if (updateLink) history.replaceState(null,"",drill.hash);
    }

    function centerView(point) {
        view.x = point.x;
        view.z = point.z;
        scheduleMap();
    }

    function zoom(factor, at = [view.w/2,view.h/2]) {
        const p = unproject(at);
        view.scale = Math.max(.05, Math.min(90, view.scale * factor));
        const q = unproject(at);
        view.x += p.x - q.x;
        view.z += p.z - q.z;
        scheduleMap();
    }

    function pan(dx,dy) {
        view.x += dx / view.scale;
        view.z += dy / view.scale;
        scheduleMap();
    }

    function fit() {
        const selected = platform();
        const items = selected ? [selected] : layout().platforms;
        let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
        function extend({x,z}) {
            minX = Math.min(minX,x); maxX = Math.max(maxX,x);
            minZ = Math.min(minZ,z); maxZ = Math.max(maxZ,z);
        }
        for (const p of items) {
            const layers = selected && floor() ? floor().members : p.floors;
            let any = false;
            for (const layer of layers) {
                for (const contour of layer.contours || []) {
                    if (contour.kind !== "nav_triangle") continue;
                    contour.points.forEach(([x,z]) => extend(G.world(p.matrix,{x,z})));
                    any = true;
                }
            }
            if (!any) {
                const [x0,z0,x1,z1] = p.localBounds || [-35,-35,35,35];
                for (const x of [x0,x1]) for (const z of [z0,z1]) extend(G.world(p.matrix,{x,z}));
            }
        }
        if (!Number.isFinite(minX)) return;
        view.x = (minX + maxX) / 2;
        view.z = (minZ + maxZ) / 2;
        view.scale = Math.min(65, Math.max(.05, Math.min(Math.max(40,view.w-85)/Math.max(12,maxX-minX), Math.max(40,view.h-85)/Math.max(12,maxZ-minZ))));
        scheduleMap();
    }

    function floorPath(p,deck) {
        if (deck) {
            try {
                const region = regionFor(p,deck);
                if (region.surveyed) return multiPath(region.surface);
            } catch (_) { /* The individual survey triangles remain available for review. */ }
        }
        const pieces = [];
        for (const layer of (deck ? deck.members : p.floors)) {
            for (const contour of layer.contours || []) {
                if (contour.kind !== "nav_triangle") continue;
                const ring = contour.points.map(([x,z]) => Object.values(G.world(p.matrix,{x,z})));
                if (G.ringArea(ring) < 0) ring.reverse();
                pieces.push(path(ring,true));
            }
        }
        return pieces.join("");
    }

    function renderBase() {
        const p = platform();
        const deck = floor();
        const key = [$("layout").value,p?.id,deck?.id,$("wall-layer").checked,$("roof-layer").checked,$("nav-layer").checked].join("|");
        if (key !== baseKey) {
            baseKey = key;
            const items = [];
            for (const row of p ? [p] : layout().platforms) {
                const d = floorPath(row,deck);
                if (d) {
                    // Individual triangles use matching winding. Union rings carry holes with opposite winding.
                    items.push('<path d="' + d + '" fill="#2b4a53" stroke="' + (deck ? "#64858a" : "none")
                        + '" stroke-width="1.1" vector-effect="non-scaling-stroke"/>');
                }
                if ($("nav-layer").checked && p) {
                    const nav = (deck?.members || row.floors).flatMap(f => (f.contours || []).filter(t => t.kind === "nav_triangle")
                        .map(t => path(t.points.map(([x,z]) => Object.values(G.world(row.matrix,{x,z}))),true))).join("");
                    items.push('<path d="' + nav + '" fill="none" stroke="#648c96" stroke-opacity=".53" stroke-width=".65" vector-effect="non-scaling-stroke"/>');
                }
                const walls = deck ? wallReferences(row,deck) : [];
                for (const ref of row.referenceLayers || []) {
                    const roof = ref.kind === "roof_projection_height_unknown";
                    if (!(roof && $("roof-layer").checked) && !(walls.includes(ref) && $("wall-layer").checked)) continue;
                    const d = (ref.contours || []).map(c => path(c.points.map(([x,z]) => Object.values(G.world(row.matrix,{x,z}))),c.points.length > 2)).join("");
                    items.push('<path d="' + d + '" fill="none" stroke="' + (roof ? "#a8b7f1" : "#c39886")
                        + '" stroke-opacity=".83" stroke-width="1.25" ' + (roof ? 'stroke-dasharray="5 4" ' : "")
                        + 'vector-effect="non-scaling-stroke"><title>' + escape(ref.label) + '</title></path>');
                }
            }
            svgBase.innerHTML = items.join("");
        }
        svgBase.setAttribute("transform", "matrix(" + (-view.scale) + " 0 0 " + (-view.scale) + " "
            + (view.w/2+view.x*view.scale) + " " + (view.h/2+view.z*view.scale) + ")");
    }

    function renderGrid() {
        if (!$("grid-layer").checked) {svgGrid.replaceChildren();return;}
        const [lo,hi] = [unproject([view.w,view.h]),unproject([0,0])];
        const snap = step();
        const target = 64/view.scale;
        const decade = 10 ** Math.floor(Math.log10(target));
        const gridStep = snap && snap*view.scale >= 10 ? snap : [1,2,5,10].map(n => n*decade).find(n => n >= target);
        const lines = [];
        for (let x = Math.ceil(lo.x/gridStep)*gridStep; x < hi.x; x += gridStep) {
            const q = project({x,z:0})[0];
            lines.push("M"+q+" 0V"+view.h);
        }
        for (let z = Math.ceil(lo.z/gridStep)*gridStep; z < hi.z; z += gridStep) {
            const q = project({x:0,z})[1];
            lines.push("M0 "+q+"H"+view.w);
        }
        svgGrid.innerHTML = '<path d="' + lines.join("") + '" stroke="#25404c" stroke-opacity=".61" fill="none"/>';
    }

    function labelAt(text,p,color) {
        return '<text x="' + (p[0]+10) + '" y="' + (p[1]-10) + '" fill="' + color
            + '" font-size="12" paint-order="stroke" stroke="#0d202b" stroke-width="3.8" pointer-events="none">' + escape(text) + '</text>';
    }

    function arrow(x,y,degrees,length,color,handle = false) {
        const angle = -degrees * Math.PI / 180;
        const tx = x + Math.sin(angle)*length;
        const ty = y - Math.cos(angle)*length;
        const wing = a => [tx-Math.sin(a)*8,ty+Math.cos(a)*8];
        const d = path([[x,y],[tx,ty]]) + path([wing(angle-.52),[tx,ty],wing(angle+.52)]);
        return '<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="2" pointer-events="none"/>'
            + (handle ? '<circle cx="' + tx + '" cy="' + ty + '" r="8" fill="#16323b" stroke="' + color + '" stroke-width="2" data-handle="heading"><title>Drag to set heading</title></circle>' : "");
    }

    function renderMark(row) {
        const editing = selection?.type === "draft" && selection.id === row.id;
        if (editing && gesture?.preview) row = gesture.preview;
        const color = G.categories[row.category];
        const points = row.vertices.map(project);
        const [x,y] = project(G.center(row));
        const attrs = ' stroke="' + color + '" stroke-width="' + (editing ? 2.1 : 1.4) + '"';
        let body = "";
        if (row.kind === "point") {
            body = stationDrills.get(row.id) === "gun-counter" && row.id.endsWith("-swap")
                ? '<path data-draft-role-change="" d="M ' + x + ' ' + (y-7) + ' l 7 7 -7 7 -7 -7 Z" fill="' + color + '"/>'
                : '<circle cx="' + x + '" cy="' + y + '" r="' + (editing ? 7 : 5) + '" fill="' + color + '"/>';
        } else {
            const requestedFill = editing ? "url(#requested-hatch)" : color;
            const props = attrs + ' fill="' + requestedFill + '" fill-opacity="' + (editing ? ".75" : ".13") + '" stroke-dasharray="' + (editing || isBlocked(row) ? "6 3" : "none") + '"';
            body = row.kind === "circle"
                ? '<circle cx="' + x + '" cy="' + y + '" r="' + (row.radius*view.scale) + '"' + props + '/>'
                : '<path d="' + path(points,true) + '"' + props + '/>';
        }
        if (editing && !gesture?.preview && selectionResult?.worldXZ?.length) {
            const covered = multiPath(selectionResult.worldXZ, ([px,pz]) => project({x:px,z:pz}));
            body += '<path d="' + covered + '" fill-rule="evenodd" fill="' + color + '" fill-opacity=".39" pointer-events="none"/>';
        }
        if (row.kind === "point" || editing) body += arrow(x,y,row.heading,editing ? 38 : 21,color,editing);
        if (editing && row.kind === "polygon") {
            points.forEach(([px,py], i) => {
                body += '<circle cx="' + px + '" cy="' + py + '" r="5.5" fill="#142a35" stroke="' + color
                    + '" stroke-width="2" data-handle="vertex" data-vertex="' + i + '"><title>Corner ' + (i+1) + '</title></circle>';
            });
        }
        if (editing && row.kind === "circle") {
            body += '<circle cx="' + (x+row.radius*view.scale) + '" cy="' + y + '" r="5.5" fill="#142a35" stroke="' + color
                + '" stroke-width="2" data-handle="radius"><title>Drag to resize</title></circle>';
        }
        if ($("labels").checked) body += labelAt(row.label,[x,y],color);
        return '<g data-mark="' + escape(row.id) + '"><title>' + escape(row.label) + '</title>' + body + '</g>';
    }

    function trainingWalks(features, marks) {
        const baseline = new Map(features.map(row => [row.id,row]));
        const visibleDraft = new Map(marks.map(row => [row.id,row]));
        const edited = new Set(draft.annotations.map(row => row.id));
        const lines = [];
        function line(start,end,walk,kind) {
            if (!start || !end) return;
            const d = path([project(G.center(start)),project(G.center(end))]);
            const color = kind === "draft" ? "#99f0d8" : "#99d8f0";
            lines.push('<path data-training-walk="' + escape(walk.stand) + '" data-version="' + kind
                + '" d="' + d + '" fill="none" stroke="' + color + '" stroke-width="2" stroke-dasharray="4 3" pointer-events="none"/>');
        }
        for (const walk of references.walkIns || []) {
            line(baseline.get(walk.approach),baseline.get(walk.stand),walk,"baseline");
            const start = "edit-" + walk.approach, end = "edit-" + walk.stand;
            if (edited.has(start) || edited.has(end)) {
                line(edited.has(start) ? visibleDraft.get(start) : baseline.get(walk.approach),
                    edited.has(end) ? visibleDraft.get(end) : baseline.get(walk.stand),walk,"draft");
            }
        }
        return lines;
    }

    function standingPairs(features, marks) {
        const ends = features.filter(row => stationDrills.get(row.id) === "standing-punch");
        const edited = new Map(marks.map(row => [row.id,row]));
        const lines = [];
        for (const lead of ends.filter(row => row.trainingSlot.endsWith("A"))) {
            const partnerSlot = lead.trainingSlot.slice(0,-1) + "B";
            const partner = ends.find(row => row.trainingSlot === partnerSlot);
            if (!partner) continue;
            const draw = (a,b,version) => {
                const d = path([project(G.center(a)),project(G.center(b))]);
                lines.push('<path data-training-pair="' + escape(lead.trainingSlot.slice(0,-1)) + '" data-version="' + version
                    + '" d="' + d + '" fill="none" stroke="' + (version === "draft" ? "#99f0d8" : "#99d8f0")
                    + '" stroke-width="2" opacity=".65" pointer-events="none"/>');
            };
            draw(lead,partner,"baseline");
            const a = edited.get("edit-" + lead.id), b = edited.get("edit-" + partner.id);
            if (a || b) draw(a || lead,b || partner,"draft");
        }
        return lines;
    }

    function renderFeature(row) {
        const [x,y] = project(G.center(row));
        const active = selection?.type === "feature" && selection.id === row.id;
        const color = row.stationNode ? "#99d8f0" : row.layer === "stock" ? "#ffd184" : "#c8a9ee";
        if (row.stationNode) {
            const standing = row.stationNode === "stand";
            const exchange = row.stationNode === "swap";
            const fill = standing ? color : "#142633";
            let node = exchange
                ? '<path data-role-change="" d="M ' + x + ' ' + (y-6) + ' l 6 6 -6 6 -6 -6 Z" fill="#15242c" stroke="#f4ce78" stroke-width="2"/>'
                : '<circle cx="' + x + '" cy="' + y + '" r="' + (active ? 7 : 5)
                + '" fill="' + fill + '" stroke="' + color + '" stroke-width="2"/>';
            if (standing && (active || view.scale >= 22)) node += arrow(x,y,row.heading,22,color);
            if (active) {
                node += labelAt(row.label,[x,y + 29],color);
            } else if ((standing || exchange) && $("labels").checked && view.scale >= 28) {
                node += '<text x="' + (x-10) + '" y="' + (y+17) + '" text-anchor="end" fill="' + color
                    + '" font-size="12" paint-order="stroke" stroke="#0d202b" stroke-width="3.8" pointer-events="none">'
                    + escape(exchange ? row.trainingSlot + ' · R2' : row.trainingSlot) + '</text>';
            }
            node += '<circle data-station-point="" cx="' + x + '" cy="' + y + '" r="10" fill="transparent" pointer-events="all"/>';
            return '<g data-feature="' + escape(row.id) + '"><title>' + escape(row.label) + '</title>' + node + '</g>';
        }
        const c = active ? 7 : 5;
        let body = row.kind === "polygon"
            ? '<path d="' + path(row.vertices.map(project),true) + '" fill="' + color + '" fill-opacity=".07" stroke="' + color
                + '" stroke-opacity=".62" stroke-dasharray="4 4" />'
            : "";
        body += '<rect x="' + (x-c) + '" y="' + (y-c) + '" width="' + (2*c) + '" height="' + (2*c)
            + '" rx="2" fill="#142633" stroke="' + color + '" stroke-width="1.5"/>';
        if (active) {
            body += arrow(x,y,row.heading,27,color);
            for (const point of row.slots || []) {
                const [px,py] = project(point);
                body += '<circle cx="' + px + '" cy="' + py + '" r="3" fill="' + color + '" pointer-events="none"/>';
            }
        }
        if (active || ($("labels").checked && row.showLabel !== false)) body += labelAt(row.label,[x,y],color);
        return '<g data-feature="' + escape(row.id) + '"><title>' + escape(row.label) + '</title>' + body + '</g>';
    }

    function livePosition() {
        if (!playerSample || (performance.now() - playerSeenAt)/1000 + playerSample.feedAgeSeconds > 8) return null;
        return playerSample;
    }

    function locatePlayer(sample) {
        const area = geometry.layouts.find(item => String(item.id) === String(sample.layoutCode));
        if (!area) return {};
        const point = sample.player;
        const places = area.platforms.filter(p => p.cluster0 === sample.cluster0 && p.localBounds).map(p => {
            const q = G.local(p.matrix,point);
            const [xmin,zmin,xmax,zmax] = p.localBounds;
            return {p, gap:Math.hypot(Math.max(xmin-q.x,0,q.x-xmax),Math.max(zmin-q.z,0,q.z-zmax)),
                center:Math.hypot(q.x-(xmin+xmax)/2,q.z-(zmin+zmax)/2)};
        }).sort((a,b) => a.gap-b.gap || a.center-b.center);
        const nearest = places[0];
        if (!nearest) return {area};
        const {p,gap} = nearest;
        const levels = optionsFor(p);
        const candidates = [...levels.decks,...levels.custom].filter(row => Number.isFinite(row.y) && Math.abs(point.y-row.y) <= 1.5)
            .sort((a,b) => Math.abs(a.y-point.y)-Math.abs(b.y-point.y));
        return {area,p,deck:candidates[0],near:gap>0};
    }

    function playerOverlay() {
        const sample = livePosition();
        const find = $("find-snake"), state = $("player-state");
        find.disabled = !sample;
        if (!sample) {state.textContent = "Waiting for a live Mother Base position"; return "";}
        const {area,p,deck,near} = locatePlayer(sample);
        const point = sample.player;
        const name = p ? (near ? "Near " : "") + p.label : "Mother Base";
        const label = name + (deck ? " · " + deck.label + (near ? " elevation" : "") : "") + " · Y " + format(point.y,2) + " m";
        state.textContent = label;
        if (!$("player-layer").checked || area !== layout() || (platform() && p !== platform())) return "";
        const chosen = floor();
        if (chosen && (!deck || (chosen.id !== deck.id && !chosen.members?.some(f => deck.members?.some(m => m.id === f.id))))) return "";
        const [x,y] = project(point);
        return '<g id="player-marker" data-world-x="' + point.x + '" data-world-y="' + point.y + '" data-world-z="' + point.z
            + '" data-yaw="' + point.yaw + '" transform="translate(' + x + ' ' + y + ')" pointer-events="none">'
            + '<title>Snake · ' + escape(label) + ' · facing ' + format(point.yaw,0) + '°</title>'
            + '<path d="M0 -12 L8 8 L0 5 L-8 8 Z" transform="rotate(' + (-point.yaw)
            + ')" fill="#fcdb68" stroke="#172028" stroke-width="2" stroke-linejoin="round"/></g>';
    }

    function findPlayer() {
        const sample = livePosition();
        if (!sample) return;
        const {area,p,deck} = locatePlayer(sample);
        if (!area) return;
        $("player-layer").checked = true;
        if (area !== layout() || p !== platform() || deck?.id !== floor()?.id) {
            $("layout").value = String(area.id);
            refreshLocation({platformId:p?.id || "*",deckId:deck?.id || "*"});
        }
        centerView(sample.player);
    }

    async function pollPlayer() {
        try {
            if (!document.hidden && !$("planner-panel").hidden) {
                const response = await fetch("/planner-player",{cache:"no-store",signal:AbortSignal.timeout(3500)});
                if (!response.ok) throw Error("Player feed unavailable");
                const s = await response.json();
                const pos = s.player;
                playerSample = s.inMotherBase === true && s.complete === true && !s.loading && !s.activating && s.playerYawUnit === "degrees"
                    && Number.isFinite(s.feedAgeSeconds) && s.feedAgeSeconds >= 0 && s.feedAgeSeconds <= 8
                    && pos && [pos.x,pos.y,pos.z,pos.yaw].every(Number.isFinite) ? s : null;
                playerSeenAt = performance.now();
            }
        } catch (_) {playerSample = null;}
        if (ready && !$("planner-panel").hidden) scheduleMap();
        window.setTimeout(pollPlayer,2000);
    }

    function connectWorkspace() {
        const nav = $("workspace-tabs"), planner = $("planner-panel"), soldiers = $("soldiers-panel");
        const mapTab = $("planner-tab"), rosterTab = $("soldiers-tab");
        if (window.self !== window.top) {nav.hidden = true; return;}
        function show(roster) {
            planner.hidden = roster;
            soldiers.hidden = !roster;
            rosterTab.setAttribute("aria-selected",String(roster));
            mapTab.setAttribute("aria-selected",String(!roster));
            rosterTab.tabIndex = roster ? 0 : -1;
            mapTab.tabIndex = roster ? -1 : 0;
            const frame = $("soldiers-frame");
            if (roster && !frame.hasAttribute("src")) frame.src = "http://127.0.0.1:8785/?embedded=roster#daily-life";
            if (!roster && ready) scheduleMap();
        }
        let plannerHash = location.hash === "#soldiers" ? "" : location.hash;
        function select(roster) {
            if (roster && location.hash !== "#soldiers") plannerHash = location.hash;
            history.replaceState(null,"",location.pathname + location.search + (roster ? "#soldiers" : plannerHash));
            show(roster);
        }
        mapTab.onclick = () => select(false);
        rosterTab.onclick = () => select(true);
        nav.onkeydown = event => {
            if (!["ArrowLeft","ArrowRight","Home","End"].includes(event.key)) return;
            event.preventDefault();
            const roster = event.key === "End" || (event.key !== "Home" && event.target === mapTab);
            select(roster); (roster ? rosterTab : mapTab).focus();
        };
        show(location.hash === "#soldiers");
    }

    function renderMap() {
        mapFrame = null;
        if (!ready) return;
        renderGrid();
        renderBase();
        const features = visibleFeatures();
        $("station-key").hidden = !features.some(row => row.stationNode);
        const marks = visibleMarks();
        const content = [...trainingWalks(features,marks),...standingPairs(features,marks),...features.map(renderFeature)];
        if (!platform()) {
            for (const p of layout().platforms) {
                const [x,y] = project({x:p.matrix[4],z:p.matrix[5]});
                content.push('<g data-platform="' + escape(p.id) + '"><circle cx="' + x + '" cy="' + y + '" r="8" fill="#264c50" stroke="#a1d5ca"/>'
                    + labelAt(p.label,[x,y],"#b8e2db") + '</g>');
            }
        }
        content.push(...marks.map(renderMark));
        if ($("photo-layer").checked) {
            for (const photo of currentPhotos()) {
                const [x,y] = project(photo.camera);
                content.push('<g data-photo="' + escape(photo.id) + '"><title>' + escape(photo.label)
                    + '</title><rect x="' + (x-7) + '" y="' + (y-5) + '" width="14" height="10" rx="2" fill="#132a3a" stroke="#95d8fc"/>'
                    + '<circle cx="' + x + '" cy="' + y + '" r="2.5" fill="none" stroke="#95d8fc" pointer-events="none"/></g>');
            }
        }
        if (pending.length) {
            const points = pending.map(project);
            content.push('<path d="' + path(points) + '" fill="none" stroke="#f2dca1" stroke-width="2" stroke-dasharray="5 3"/>');
            for (const [x,y] of points) content.push('<circle cx="' + x + '" cy="' + y + '" r="4" fill="#f2dca1"/>');
        }
        if (gesture?.mode === "place" && gesture.moved && tool === "point") {
            const anchor = snapPoint(unproject(gesture.start));
            const [x,y] = project(anchor);
            content.push(arrow(x,y,G.heading(anchor,unproject(gesture.last)),40,"#99f0d8"));
        }
        if (tool === "circle" && pending.length && pointerWorld) {
            const [x,y] = project(pending[0]);
            const radius = G.distance(pending[0],pointerWorld)*view.scale;
            content.push('<circle cx="' + x + '" cy="' + y + '" r="' + radius + '" fill="none" stroke="#f2dca1" stroke-dasharray="5 3"/>');
        }
        content.push('<path d="M' + (view.w-25) + ' 46v-22m-5 6l5-6 5 6" fill="none" stroke="#c6dae2" pointer-events="none"/>'
            + '<text x="' + (view.w-35) + '" y="19" fill="#c6dae2" font-size="11" pointer-events="none">+Z</text>');
        const metres = [.25,.5,1,2,5,10,20,50,100,200,500,1000].find(n => n*view.scale >= 58) || 1000;
        const y = view.h-20;
        content.push('<path d="M16 ' + y + 'v4h' + (metres*view.scale) + 'v-4" fill="none" stroke="#c6dae2" pointer-events="none"/>'
            + '<text x="16" y="' + (y-5) + '" fill="#c6dae2" font-size="11" pointer-events="none">' + metres + ' m</text>');
        content.push(playerOverlay());
        svgItems.innerHTML = content.join("");
        $("scale").textContent = view.scale.toFixed(1) + " px/m";
    }

    function scheduleMap() {
        if (mapFrame === null) mapFrame = requestAnimationFrame(renderMap);
    }

    function backupDraft() {
        try {
            localStorage.setItem(draftKey,JSON.stringify({revision:savedRevision,draft}));
        } catch (_) { warning("Browser backup unavailable. Save the draft or export a copy.",true); }
    }

    function historyButtons() {
        $("undo").disabled = !undo.length;
        $("redo").disabled = !redo.length;
    }

    function changed() {
        dirty = true;
        warning("Unsaved changes");
        backupDraft();
        renderList();
        updateInspector();
        scheduleMap();
        clearTimeout(timer);
        timer = setTimeout(save,850);
        historyButtons();
    }

    function record() {
        undo.push(clone(draft));
        if (undo.length > 20) undo.shift();
        redo.length = 0;
    }

    function restoreHistory(from,to) {
        if (!from.length) return;
        to.push(clone(draft));
        draft = from.pop();
        floorCache.clear();
        refreshLocation({deckId:$("floor").value,keepSelection:true,refit:false});
        $("title").value = draft.title;
        changed();
    }

    async function save() {
        if (!ready || !dirty || saving) return;
        clearTimeout(timer);
        saving = true;
        const sent = JSON.stringify(draft);
        try {
            const response = await fetch("/planner-draft",{method:"POST",headers:{"Content-Type":"application/json"},
                body:JSON.stringify({expectedRevision:savedRevision,draft:JSON.parse(sent)})});
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || "Draft save failed");
            savedRevision = result.revision;
            if (JSON.stringify(draft) === sent) {
                draft = result.draft;
                dirty = false;
                warning("Saved · revision " + savedRevision);
            } else {
                timer = setTimeout(save,170);
            }
            backupDraft();
        } catch (error) {
            warning(error.message + ". Your browser copy is available to export.",true);
        } finally {
            saving = false;
        }
    }

    function validateMark(row) {
        const invalid = row.vertices.some(p => !Number.isFinite(p.x) || !Number.isFinite(p.z) || Math.abs(p.x)>1e6 || Math.abs(p.z)>1e6);
        if (invalid || (row.worldY !== null && (!Number.isFinite(row.worldY) || Math.abs(row.worldY)>1e6))
            || !Number.isFinite(row.heading) || !Number.isFinite(row.radius) || row.radius>10000 || (row.kind === "circle" && row.radius<.01)) {
            throw new Error("Enter a finite position, heading and radius within the map range.");
        }
        if (row.kind === "polygon" && !G.validPolygon(row.vertices)) throw new Error("Use a polygon with distinct corners and no crossed edges.");
    }

    function writeMark(row, {add = false} = {}) {
        validateMark(row);
        if (add && draft.annotations.length >= 2000) throw new Error("The draft has reached 2,000 marks.");
        record();
        delete row.binding;
        const roof = (references.extraFloors?.[row.platformId] || []).find(item => item.id === row.floorId);
        if (roof && !draft.customFloors.some(item => item.id === roof.id)) draft.customFloors.push(clone(roof));
        if (add) draft.annotations.push(row);
        else draft.annotations[draft.annotations.findIndex(x => x.id === row.id)] = row;
        $("draft-layer").checked = true;
        select({type:"draft",id:row.id});
        changed();
    }

    function placementFloor(points, deck, p) {
        const preferred = deck.representative;
        if (deck.members.length === 1 || points.length !== 1) return preferred;
        const [point] = points;
        const localPoint = G.local(p.matrix,point);
        return [preferred,...deck.members.filter(item => item !== preferred)].find(item =>
            (item.contours || []).some(c => c.kind === "nav_triangle" && G.inRing(localPoint,c.points))) || preferred;
    }

    function place(kind,points,radius = 0,heading = 0) {
        const p = platform();
        const f = floor();
        if (!p || !f) throw new Error("Choose a platform and floor first.");
        const bound = placementFloor(points,f,p);
        const y = bound.worldY ?? null;
        const category = $("draw-category").value;
        writeMark({id:"ann-"+crypto.randomUUID(),layoutId:String(layout().id),platformId:p.id,floorId:bound.id,
            category,kind,label:categoryName[category],notes:"",heading,worldY:y,vertices:points.map(point => ({...point,y})),radius},{add:true});
        setTool("select");
    }

    function applyRotation(angle) {
        const row = mark();
        if (row) writeMark(G.rotate(row,angle));
    }

    function updateTool() {
        const drawing = ["point","polygon","circle"].includes(tool);
        svg.dataset.tool = tool;
        $("draw-bar").hidden = !drawing;
        $("finish").hidden = tool !== "polygon";
        $("draw-hint").textContent = ({
            point:"Click to place or drag to set facing.",
            polygon:"Click corners, then press Enter.",
            circle:pending.length ? "Click the edge to set the radius." : "Click the centre, then the edge."
        })[tool] || "";
        for (const button of document.querySelectorAll("button[data-tool]")) {
            button.setAttribute("aria-pressed", String(button.dataset.tool === tool));
            if (["point","polygon","circle"].includes(button.dataset.tool)) button.disabled = !floor();
        }
    }

    function setTool(value) {
        if (!floor() && ["point","polygon","circle"].includes(value)) return;
        tool = value;
        pending = [];
        updateTool();
        scheduleMap();
    }

    function finishPolygon() {
        if (tool !== "polygon") return;
        try { place("polygon",pending); } catch (error) { warning(error.message,true); }
    }


    let pointerWorld = null;

    function canvasPoint(event) {
        const bounds = svg.getBoundingClientRect();
        return [event.clientX - bounds.left,event.clientY - bounds.top];
    }

    function pointerDown(event) {
        if (!ready || gesture || (event.button !== 0 && event.button !== 1)) return;
        event.preventDefault();
        svg.focus({preventScroll:true});
        const pos = canvasPoint(event);
        const target = event.target;
        const item = target.closest("[data-mark]");
        const handle = target.closest("[data-handle]");
        const id = item?.dataset.mark;
        const grab = tool === "pan" || spacePressed || event.button === 1;
        const original = !grab && tool === "select" && draft.annotations.find(row => row.id === id);
        if (original && event.altKey && handle?.dataset.handle === "vertex") {
            if (original.vertices.length <= 3) {warning("Keep at least three corners.",true);return;}
            const row = clone(original);
            row.vertices.splice(Number(handle.dataset.vertex),1);
            try { writeMark(row); } catch (error) { warning(error.message,true); }
            return;
        }
        const photo = target.closest("[data-photo]");
        const known = target.closest("[data-feature]");
        const other = target.closest("[data-platform]");
        const mode = grab ? "pan" : original ? handle?.dataset.handle || "move" : tool === "select" ? "pan" : "place";
        gesture = {pointer:event.pointerId,start:pos,last:pos,mode,original:original ? clone(original) : null,
            vertex:handle?.dataset.vertex,photo:photo?.dataset.photo,feature:known?.dataset.feature,
            platform:other?.dataset.platform,moved:false,explicitPan:grab};
        svg.setPointerCapture(event.pointerId);
        if (original && selection?.id !== original.id) select({type:"draft",id:original.id});
        svg.dataset.panning = String(mode === "pan");
    }

    function pointerMove(event) {
        if (!ready) return;
        const q = canvasPoint(event);
        pointerWorld = unproject(q);
        $("coordinates").textContent = "X " + pointerWorld.x.toFixed(2) + "   Y "
            + (height() == null ? "—" : height().toFixed(3)) + "   Z " + pointerWorld.z.toFixed(2) + " m";
        if (gesture?.pointer !== event.pointerId) {
            if (tool === "circle" && pending.length) scheduleMap();
            return;
        }
        const g = gesture;
        if (!g.moved) {
            g.moved = Math.hypot(q[0]-g.start[0],q[1]-g.start[1]) >= 3;
            if (!g.moved) return;
        }
        const row = g.original;
        if (g.mode === "pan") {
            pan(q[0]-g.last[0],q[1]-g.last[1]);
        } else if (g.mode === "heading") {
            const degrees = G.heading(G.center(row),pointerWorld);
            g.preview = G.rotate(row,event.shiftKey ? G.snap(degrees,15) : degrees);
        } else if (g.mode === "vertex") {
            g.preview = clone(row);
            g.preview.vertices[Number(g.vertex)] = {...snapPoint(pointerWorld),y:row.worldY};
        } else if (g.mode === "radius") {
            g.preview = {...row,radius:Math.max(.01,G.snap(G.distance(row.vertices[0],pointerWorld),step()))};
        } else if (g.mode === "move") {
            const start = unproject(g.start);
            const center = G.center(row);
            const desired = snapPoint({x:center.x + pointerWorld.x - start.x,z:center.z + pointerWorld.z - start.z});
            g.preview = {...row,vertices:row.vertices.map(p => ({...p,x:p.x+desired.x-center.x,z:p.z+desired.z-center.z}))};
        }
        g.last = q;
        scheduleMap();
    }

    function pointerUp(event) {
        if (gesture?.pointer !== event.pointerId) return;
        const g = gesture;
        gesture = null;
        svg.dataset.panning = "false";
        try {
            if (g.preview) {
                writeMark(g.preview);
            } else if (!g.explicitPan && g.mode === "place") {
                const end = unproject(canvasPoint(event));
                const start = snapPoint(unproject(g.start));
                const at = snapPoint(end);
                if (tool === "point") place("point",[start],0,g.moved ? Math.round(G.heading(start,end)) % 360 : 0);
                else if (tool === "polygon") {
                    if (pending.length >= 128) throw new Error("A polygon supports up to 128 corners.");
                    if (!g.moved) pending.push(at);
                } else if (tool === "circle" && !g.moved) {
                    if (pending.length) place("circle",[pending[0]],Math.max(.01,G.snap(G.distance(pending[0],at),step())));
                    else pending = [at];
                }
            } else if (!g.moved && !g.explicitPan && !g.original) {
                if (g.photo) showPhoto(g.photo);
                else if (g.feature) select({type:"feature",id:g.feature});
                else if (g.platform) refreshLocation({platformId:g.platform});
                else select(null);
            }
        } catch (error) {warning(error.message,true);}
        updateTool();
        scheduleMap();
    }

    function insertCorner(event) {
        if (tool !== "select" || event.target.closest("[data-handle]")) return;
        const row = mark();
        if (row?.kind !== "polygon" || row.vertices.length >= 128) return;
        const at = unproject(canvasPoint(event));
        let nearest = null;
        let distance = 11/view.scale;
        row.vertices.forEach((vertex,i) => {
            const candidate = G.along(vertex,row.vertices[(i+1)%row.vertices.length],at);
            const gap = G.distance(candidate,at);
            if (gap < distance) {distance=gap;nearest={i,candidate};}
        });
        if (!nearest) return;
        const replacement = clone(row);
        replacement.vertices.splice(nearest.i+1,0,{...nearest.candidate,y:row.worldY});
        try { writeMark(replacement); } catch (error) { warning(error.message,true); }
    }

    function draftFeature(row) {
        const {layoutId,platformId,floorId,kind,category,label,heading,worldY,vertices,radius} = row;
        return {id:"edit-" + row.id,layoutId,platformId,floorId,kind,category,label,heading,worldY,
            vertices:clone(vertices),radius,notes:"Placement based on " + row.source + "."};
    }

    function standingReference(row) {
        return row && references.features.find(item => item.stationNode === "stand" && row.id === "edit-" + item.id);
    }

    function movePairedStation(anchor) {
        const source = standingReference(anchor);
        if (!source || source.platformId !== anchor.platformId || source.floorId !== anchor.floorId ||
                source.layoutId !== anchor.layoutId || anchor.worldY !== source.worldY) {
            throw new Error("Keep the pair on its surveyed Command 1 main deck.");
        }
        validateMark(anchor);
        const station = source.trainingSlot.slice(0,-1);
        const drill = stationDrills.get(source.id);
        const group = references.features.filter(item => stationDrills.get(item.id) === drill && item.platformId === source.platformId &&
            item.floorId === source.floorId && item.trainingSlot.slice(0,-1) === station);
        const stand = group.filter(item => item.stationNode === "stand");
        const approach = group.filter(item => item.stationNode === "approach");
        if (new Set(stand.map(item => item.trainingSlot)).size !== 2 || stand.length !== 2 ||
                (drill === "arm-check" && approach.length !== 2)) throw new Error("The station is missing a paired route mark.");
        if (drill === "gun-counter") {
            const slots = stand.map(row => row.trainingSlot);
            if (!["approach","swap"].every(kind => slots.every(slot =>
                    group.filter(row => row.trainingSlot === slot && row.stationNode === kind).length === 1)) ||
                    group.length !== 6) throw new Error("The counter station needs both entrances, first-round marks and role changes.");
        }
        const angle = anchor.heading - source.heading, radians = angle * Math.PI/180;
        const sin = Math.sin(radians), cos = Math.cos(radians);
        const pivot = source.vertices[0], target = anchor.vertices[0];
        const replacements = new Map();
        for (const item of group) {
            const id = "edit-" + item.id;
            const previous = draft.annotations.find(row => row.id === id);
            const row = item.id === source.id ? {...anchor} : {...(previous || draftFeature(item))};
            const point = item.vertices[0], dx = point.x-pivot.x, dz = point.z-pivot.z;
            Object.assign(row, {layoutId:item.layoutId,platformId:item.platformId,floorId:item.floorId,
                kind:"point",worldY:item.worldY,radius:0,heading:G.normalizeAngle(item.heading+angle),
                vertices:[{x:target.x+dx*cos+dz*sin, y:item.worldY, z:target.z-dx*sin+dz*cos}]});
            delete row.binding;
            validateMark(row);
            replacements.set(id,row);
        }
        const next = draft.annotations.map(row => {
            if (!replacements.has(row.id)) return row;
            const revised = replacements.get(row.id);
            replacements.delete(row.id);
            return revised;
        }).concat([...replacements.values()]);
        if (next.length > 2000) throw new Error("The draft has reached 2,000 marks.");
        record();
        draft.annotations = next;
        $("draft-layer").checked = true;
        select({type:"draft",id:anchor.id});
        changed();
    }

    function editFeature() {
        const row = feature();
        if (!row) return;
        const id = "edit-" + row.id;
        if (draft.annotations.some(item => item.id === id)) {select({type:"draft",id});return;}
        try {
            writeMark(draftFeature(row),{add:true});
            setTool("select");
        } catch (error) { warning(error.message,true); }
    }

    function applyFields(wholeStation = false) {
        const row = mark();
        if (!row) return;
        try {
            const height = $("height").value.trim();
            const y = height === "" ? null : Number(height);
            const heading = Number($("heading").value);
            const exact = $("vertices").value.trim();
            const unchanged = row.vertices.map(p => p.x + ", " + p.z).join("\n") === exact;
            const vertices = exact.split("\n").map(line => {
                const [x,z,...extra] = line.split(",").map(value => value.trim());
                if (!x || !z || extra.length) throw new Error("Enter each vertex as X, Z.");
                return {x:Number(x),z:Number(z),y};
            });
            if (row.kind !== "polygon" && vertices.length !== 1) throw new Error("A point or circle has one centre.");
            let updated = {...row, label:$("label").value, notes:$("notes").value, category:$("category").value,
                worldY:y, vertices, radius:row.kind === "circle" ? Number($("radius").value) : 0};
            if (heading !== Number(row.heading.toFixed(2))) {
                if (unchanged) updated = G.rotate(updated,heading);
                else updated.heading = G.normalizeAngle(heading);
            }
            if (wholeStation) movePairedStation(updated);
            else writeMark(updated);
        } catch (error) { warning(error.message,true); }
    }

    function moveFloor() {
        const row = mark();
        if (!row) return;
        const p = findPlatform(row);
        const options = optionsFor(p);
        const target = [...options.decks,...options.raw,...options.custom].find(item => item.id === $("move-floor").value);
        if (!target) return;
        const bound = placementFloor(row.vertices,target,p);
        const y = bound.worldY ?? null;
        try {
            writeMark({...row,floorId:bound.id,worldY:y,vertices:row.vertices.map(point => ({...point,y}))});
            refreshLocation({platformId:p.id,deckId:target.id,keepSelection:true,refit:false});
            centerView(G.center(row));
        } catch (error) { warning(error.message,true); }
    }

    function validateImport(value) {
        if (value?.schema !== 1 || value.geometryRevision !== revision || typeof value.title !== "string"
            || !Array.isArray(value.annotations) || value.annotations.length > 2000 || !Array.isArray(value.customFloors)
            || value.customFloors.length > 256) throw new Error("The draft format or geometry revision does not match this planner.");
        const ids = new Set();
        for (const row of value.annotations) {
            const p = findPlatform(row);
            const custom = value.customFloors.some(item => item.id === row.floorId && item.layoutId === row.layoutId && item.platformId === row.platformId);
            if (!p || (!custom && !p.floors.some(item => item.id === row.floorId)) || ids.has(row.id) || !G.categories[row.category]
                || !["polygon","point","circle"].includes(row.kind) || !Array.isArray(row.vertices)
                || (row.kind === "polygon" ? row.vertices.length < 3 || row.vertices.length > 128 : row.vertices.length !== 1)
                || !row.vertices.every(point => Number.isFinite(point.x) && Number.isFinite(point.z) && point.y === row.worldY)) {
                throw new Error("A placement has an invalid or duplicate position, floor or identifier.");
            }
            ids.add(row.id);
        }
        return value;
    }

    function importDraft(value) {
        validateImport(value);
        record();
        draft = value;
        floorCache.clear();
        regions.clear();
        $("title").value = draft.title;
        refreshLocation({deckId:$("floor").value,refit:false});
        changed();
    }

    function download(name,text,type) {
        const url = URL.createObjectURL(new Blob([text],{type}));
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = name;
        anchor.click();
        setTimeout(() => URL.revokeObjectURL(url),1000);
    }

    function connectControls() {
        $("save").onclick = () => dirty ? save() : warning("Saved · revision " + savedRevision);
        $("layout").onchange = () => refreshLocation();
        $("platform").onchange = () => refreshLocation();
        $("floor").onchange = () => refreshLocation({deckId:$("floor").value});
        $("raw-layers").onchange = () => refreshLocation({deckId:$("floor").value,keepSelection:true,refit:false});
        $("snap").onchange = scheduleMap;
        $("item-search").oninput = renderList;
        $("undo").onclick = () => restoreHistory(undo,redo);
        $("redo").onclick = () => restoreHistory(redo,undo);
        $("zoom-in").onclick = () => zoom(1.33);
        $("zoom-out").onclick = () => zoom(1/1.33);
        $("fit").onclick = fit;
        $("focus-training").onclick = () => showTrainingStations();
        $("training-drill").onchange = () => showTrainingStations();
        window.addEventListener("hashchange",() => {
            if (!ready) return;
            const drill = linkedDrill();
            if (drill) {
                $("training-drill").value = drill.id;
                showTrainingStations(false);
                return;
            }
            const target = linkedAnnotation();
            if (!target) return;
            if (stationDrills.has(target.id)) $("training-drill").value = stationDrills.get(target.id);
            const p = findPlatform(target);
            if (!p) return;
            $("layout").value = target.layoutId;
            const deck = G.viewForFloor(optionsFor(p),target.floorId);
            refreshLocation({platformId:p.id,deckId:deck?.id});
            select({type:"draft",id:target.id},{link:false});
            centerView(G.center(target));
        });
        $("finish").onclick = finishPolygon;
        $("cancel").onclick = () => setTool("select");
        $("rotate-left").onclick = () => applyRotation((mark()?.heading ?? 0)-15);
        $("rotate-right").onclick = () => applyRotation((mark()?.heading ?? 0)+15);
        $("apply").onclick = () => applyFields();
        if ($("move-pair")) $("move-pair").onclick = () => applyFields(true);
        $("move-to-floor").onclick = moveFloor;
        $("edit-feature").onclick = editFeature;
        $("title").onchange = () => {record();draft.title=$("title").value;changed();};
        $("delete").onclick = () => {
            if (!mark() || !confirm("Delete this draft placement?")) return;
            record();
            draft.annotations = draft.annotations.filter(row => row.id !== selection.id);
            select(null);
            if (location.hash.startsWith("#annotation=")) history.replaceState(null,"",location.pathname);
            changed();
        };
        $("copy-location").onclick = async () => {
            const field = $("location-reference");
            try {
                await navigator.clipboard.writeText(field.value);
                warning("Location and usable area copied.");
            } catch (_) {field.hidden = false;field.focus();field.select();warning("Location selected. Press Ctrl+C to copy.");}
        };
        $("previous-photo").onclick = () => cyclePhoto(-1);
        $("next-photo").onclick = () => cyclePhoto(1);
        $("locate-photo").onclick = () => showPhoto(selectedPhoto,true);
        $("open-photo").onclick = () => {
            const photo = currentPhotos().find(item => item.id === selectedPhoto);
            if (!photo) return;
            $("full-photo").src = photo.url;
            $("full-photo").alt = photo.label;
            $("full-caption").textContent = photo.label + " · " + photo.caption;
            $("photo-dialog").showModal();
        };
        for (const id of layerControls) $(id).onchange = () => {renderList();scheduleMap();};
        document.querySelectorAll("button[data-tool]").forEach(button => button.onclick = () => setTool(button.dataset.tool));

        $("rename-floor").onclick = () => {
            const f = floor();
            const name = f && prompt("Name this floor",f.label);
            if (!name?.trim()) return;
            record();
            const row = f.representative;
            const custom = draft.customFloors.find(item => item.id === row.id);
            if (custom) custom.label = name.trim().slice(0,120);
            else {
                draft.floorLabels ??= [];
                draft.floorLabels = draft.floorLabels.filter(item => !(item.platformId === platform().id && item.layoutId === String(layout().id) && item.floorId === row.id));
                draft.floorLabels.push({layoutId:String(layout().id),platformId:platform().id,floorId:row.id,label:name.trim().slice(0,120)});
            }
            floorCache.clear();
            refreshLocation({deckId:f.id,keepSelection:true,refit:false});
            changed();
        };
        $("add-floor").onclick = () => {
            const p = platform();
            const label = p && prompt("Name the unsurveyed floor");
            if (!label?.trim()) return;
            const raw = prompt("Height in world metres (blank if unknown)","");
            if (raw === null) return;
            const y = raw.trim() === "" ? null : Number(raw);
            if (y !== null && (!Number.isFinite(y) || Math.abs(y)>1e6)) {warning("Enter a finite height in metres.",true);return;}
            record();
            const id = "custom-" + crypto.randomUUID();
            draft.customFloors.push({id,platformId:p.id,layoutId:String(layout().id),label:label.trim().slice(0,120),worldY:y});
            floorCache.clear();
            refreshLocation({deckId:"raw:"+id});
            changed();
        };
        $("export").onclick = () => download("motherbase-floor-plan.json",JSON.stringify(draft,null,2),"application/json");
        $("placements-export").onclick = () => {
            const placements = draft.annotations.map(placementRecord);
            download("motherbase-usable-placements.json",JSON.stringify({
                schema:1, geometryRevision:revision, units:"metres", coordinates:"world X, Y up, Z; region rings use [X,Z]",
                basis:"Mapped navigation surface minus scoped wall bands and protected draft areas. Native clearance and route checks follow.",
                placements
            },null,2),"application/json");
        };
        $("svg-export").onclick = () => {
            const drawing = svg.cloneNode(true);
            drawing.setAttribute("xmlns","http://www.w3.org/2000/svg");
            drawing.setAttribute("width",view.w);
            drawing.setAttribute("height",view.h);
            download("motherbase-floor-map.svg",new XMLSerializer().serializeToString(drawing),"image/svg+xml");
        };
        $("import").onchange = async () => {
            try {
                const file = $("import").files[0];
                if (!file) return;
                if (file.size > 2097152) throw new Error("A draft must be smaller than 2 MiB.");
                const next = validateImport(JSON.parse(await file.text()));
                if (confirm("Replace this draft with the selected file?")) importDraft(next);
            } catch (error) {warning(error.message,true);}
            finally {$("import").value = "";}
        };
        $("recover-local").onclick = () => {
            try { if (backup && confirm("Recover the browser copy into this draft?")) importDraft(backup.draft); }
            catch (error) {warning(error.message,true);}
        };
        historyButtons();
    }

    function cyclePhoto(delta) {
        const photos = currentPhotos();
        const index = photos.findIndex(item => item.id === selectedPhoto);
        if (photos.length) showPhoto(photos[(index + delta + photos.length) % photos.length].id);
    }

    function connectMap() {
        svg.innerHTML = '<defs><pattern id="requested-hatch" width="8" height="8" patternUnits="userSpaceOnUse">'
            + '<path d="M-2 2L2-2M0 8L8 0M6 10L10 6" stroke="#dcaf78" stroke-width="1" stroke-opacity=".36"/></pattern></defs>'
            + '<g id="map-grid" pointer-events="none"></g><g id="map-survey" pointer-events="none"></g><g id="map-items"></g>';
        svgGrid = $("map-grid");
        svgBase = $("map-survey");
        svgItems = $("map-items");
        svg.addEventListener("pointerdown",pointerDown);
        svg.addEventListener("pointermove",pointerMove);
        svg.addEventListener("pointerup",pointerUp);
        svg.addEventListener("pointercancel",() => {gesture=null;svg.dataset.panning="false";scheduleMap();});
        svg.addEventListener("dblclick",insertCorner);
        svg.addEventListener("auxclick",event => {if(event.button===1) event.preventDefault();});
        svg.addEventListener("wheel",event => {
            if (!ready) return;
            event.preventDefault();
            zoom(Math.exp(-Math.max(-200,Math.min(200,event.deltaY))*.0045),canvasPoint(event));
        },{passive:false});
        svg.addEventListener("keydown",event => {
            if (!ready) return;
            const key = event.key.toLowerCase();
            if (key === " ") {spacePressed=true;event.preventDefault();return;}
            const actions = {
                arrowleft:() => pan(38,0), arrowright:() => pan(-38,0), arrowup:() => pan(0,38), arrowdown:() => pan(0,-38),
                "+":() => zoom(1.33), "=":() => zoom(1.33), "-":() => zoom(1/1.33), home:fit, enter:finishPolygon,
                escape:() => setTool("select"), v:() => setTool("select"), h:() => setTool("pan"),
                p:() => setTool("point"), g:() => setTool("polygon"), c:() => setTool("circle"),
                r:() => applyRotation((mark()?.heading ?? 0)+(event.shiftKey ? -15 : 15))
            };
            if (actions[key] && !event.ctrlKey && !event.metaKey) {
                event.preventDefault();
                try {actions[key]();} catch (error) {warning(error.message,true);}
            }
        });
        window.addEventListener("keyup",event => {if(event.key===" ") spacePressed=false;});
        window.addEventListener("blur",() => {spacePressed=false;});
        document.addEventListener("keydown",event => {
            if (!ready || event.target.closest("input,textarea,select,[contenteditable]") || !(event.ctrlKey || event.metaKey)) return;
            const key = event.key.toLowerCase();
            if (key !== "z" && key !== "y") return;
            event.preventDefault();
            if (key === "y" || event.shiftKey) restoreHistory(redo,undo);
            else restoreHistory(undo,redo);
        });
        new ResizeObserver(() => {
            const rect = svg.getBoundingClientRect();
            if (rect.width <= 10 || rect.height <= 10) return;
            const initial = !view.measured;
            view.w = Math.max(1,rect.width);
            view.h = Math.max(1,rect.height);
            view.measured = rect.width > 10 && rect.height > 10;
            svg.setAttribute("viewBox","0 0 " + view.w + " " + view.h);
            if (ready && initial && view.measured) {
                if (linkedDrill()) showTrainingStations(false);
                else fit();
            }
            else scheduleMap();
        }).observe(svg);
        window.addEventListener("beforeunload",event => {
            if (!dirty) return;
            backupDraft();
            event.preventDefault();
            event.returnValue = "";
        });
    }

    async function get(path) {
        const response = await fetch(path);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Unable to open the map.");
        return data;
    }

    async function start() {
        try {
            const [map,saved,context] = await Promise.all([
                get("/planner-geometry"),get("/planner-draft"),
                get("/planner-references").catch(() => ({photos:[],features:[],decks:{},walls:{}}))
            ]);
            geometry = map.geometry;
            revision = map.geometryRevision;
            references = context.geometryRevision && context.geometryRevision !== revision
                ? {photos:[],features:[],decks:{},walls:{}} : context;
            draft = saved.draft;
            savedRevision = saved.revision;
            applyOptions($("category"),Object.entries(categoryName).map(([id,label]) => ({id,label})));
            $("title").value = draft.title;
            try {
                backup = JSON.parse(localStorage.getItem(draftKey));
                if (backup?.draft && JSON.stringify(backup.draft) !== JSON.stringify(draft)) $("recover-local").hidden = false;
            } catch (_) {}
            for (const row of references.features.filter(item => item.stationNode)) {
                const drill = row.trainingDrill || "arm-check";
                stationDrills.set(row.id,drill);
                stationDrills.set("edit-" + row.id,drill);
            }
            const available = new Set(stationDrills.values());
            const wanted = linkedAnnotation();
            applyOptions($("training-drill"),drills.filter(drill => available.has(drill.id)),stationDrills.get(wanted?.id));
            if (linkedDrill()) $("training-drill").value = linkedDrill().id;
            $("training-drill-field").hidden = available.size < 2;
            applyOptions($("layout"),geometry.layouts.map(item => ({id:String(item.id),label:item.label || "Base layout " + item.id})),
                wanted?.layoutId || String(geometry.defaultLayoutId ?? geometry.layouts[0].id));
            ready = true;
            const initial = wanted ? findPlatform(wanted) : layout().platforms.find(p => p.label === "Command 1") || layout().platforms[0];
            const initialDeck = wanted && G.viewForFloor(optionsFor(initial),wanted.floorId);
            refreshLocation({platformId:initial?.id ?? "*",deckId:initialDeck?.id});
            $("focus-training").hidden = !$("training-drill").options.length;
            if (linkedDrill()) showTrainingStations(false);
            if (wanted) {
                select({type:"draft",id:wanted.id},{link:false});
                centerView(G.center(wanted));
            }
            warning(draft.geometryRevision === revision ? "Draft ready · revision " + savedRevision : "Draft geometry changed. Export for review.", draft.geometryRevision !== revision);
        } catch (error) {
            warning(error.message,true);
            $("planner-panel").querySelectorAll("button,input,select,textarea").forEach(node => node.disabled = true);
        }
    }

    connectWorkspace();
    $("find-snake").onclick = findPlayer;
    $("player-layer").onchange = scheduleMap;
    connectMap();
    connectControls();
    pollPlayer();
    start();
})();

