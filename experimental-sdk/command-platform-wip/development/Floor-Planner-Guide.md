# Mother Base Floor Planner

## Gun counter on Command 1

Choose **Training drill → Gun counter**, or open the direct link. Each numbered pair has two soldiers, A and B. The dotted line joins a walk-in to the first-round standing arrow. A gold diamond labeled R2 marks where that same soldier starts the second round. To propose moving a station, select one of its Round 1 marks, edit its position and heading, then choose the control to move the pair together. The saved draft keeps both entries and both role-change marks aligned. [Command 1 counter stations](http://127.0.0.1:8786/#gun-counter)

## Standing-punch training stations

Open the [standing-punch stations](http://127.0.0.1:8786/#standing-punch) to see the two pairs on the Command 1 main deck. Each dot is one soldier’s standing position. The arrow shows the route’s standing direction, and the line joins the partners. Both route nodes for each soldier share that dot. The **Training drill** selector switches to the arm-check stations and their separate walk-in points.

[Open Floor Planner](http://127.0.0.1:8786/) or use the Floor Planner tab in the [companion dashboard](http://127.0.0.1:8785/#planner).

1. Choose a platform and floor. The main deck is **Main floor**. The upper and lower decks are named in order. Open **Survey and custom floors** to see individual heights and smaller surfaces. Roof references have their own entries.
2. Use **In-game views** to see the available screenshots for the selected floor. Enlarge an image or use **Find view on map**. The photo marker identifies the saved camera location. Command 1 has the first set of real views, including the main deck, shower, lower bay and upper rooms.
3. Use **Layers** to show your draft, the saved mod layout, stock fixtures, photo markers, walls and roof outlines independently. Search the map item list by name. Select a mod item and choose **Edit in draft** to propose a change while keeping the saved baseline visible.
4. Click **Point**, **Polygon** or **Circle** and choose a snap increment. Drag when placing a point to give it a heading. For a polygon, click each corner and press Enter. For a circle, click its centre and edge.
5. In **Select**, drag an existing mark to move it. Drag a polygon corner or circle radius handle to reshape it. Double-click a polygon edge to add a corner. Alt + click removes a corner. Drag the arrow to rotate or use the 15° buttons or R and Shift + R. Heading 0° points toward +Z.
6. Scroll to zoom. Use **Pan**, Space + drag, middle drag or the arrow keys to move the map. Home fits the selected floor. Use Undo and Redo for changes.
7. To move a saved mark to another deck, open **Exact coordinates**, choose **Move to floor**, then **Move placement**. The move keeps the annotation ID and horizontal outline.
8. **Copy location** includes the requested shape and its usable placement result. **Export draft JSON** makes an editable backup. **Export usable placements** supplies the geometry and review status for layout work. The saved outline and stable link remain available after clipping.

A filled region shows the portion supported by the selected mapped deck after mapped wall bands and protected planning areas are removed. Hatching retains the requested outline. A point outside the mapped surface, a height mismatch or an unsurveyed roof needs review. Route reachability, loaded collision and clearance are checked in game before a placement is applied.

The current geometry snapshot is the full layout 3 base. Its 28 platform selectors share one source snapshot, with known division template gaps. The current local set contains 10 in-game screenshots on Command 1, the stock shower and saved mod room and service marks. Command 2 includes the verified water cycle marks. The remaining photo, fixture, roof and construction coverage is tracked by platform. [Placement-ready roadmap](Placement-Ready-Roadmap.md).

Drafts autosave to the existing private local state. The server checks the saved revision before accepting an edit. If another tab saves first, export your browser copy before reloading. The upgraded service uses the original draft schema and retains the old planner’s storage location and annotation links.

After a Windows restart, use the private workspace launch script **Start-Workspace.ps1** in the recorded runtime packet. The previous planner source and geometry remain available for rollback. [Navigation evidence](research/floorplanner-navigation-20261103/Navigation-Research.md).

## Arm-check walk-ins and standing marks

[Open both training stations](http://127.0.0.1:8786/#training-stations) or select **CQC stations** beside **Fit**. The scene.17 arm-check takes place on Command 1’s Main floor. Each pair has an A side and a B side. The open circle starts the final 0.60 m walk, the filled circle marks the standing position, and the arrow gives the soldier’s facing. The soldiers switch roles while keeping their physical sides.

Select either endpoint, choose **Edit in draft**, and drag the point or its heading handle. The proposed walk appears alongside the staged route when both visible endpoints are on the same floor. Saved annotations can be reopened from their normal share links. **Mod layout** controls the source marks and **Your draft** controls proposed placements. Search for **arm check** to list all eight source points. The original general CQC markers support other drills.

The supplemental training data is generated privately by **Build-Cqc-Station-References.py** from the scene.17 controller profile and physically reopened route receipt. Save its output as **source/training-stations.json** in the existing planner packet and include it in the launch allowlist. The survey supports placement on the map. Collision clearance and visible movements are checked in the game.

## Move a paired training station

On either Command 1 training view, choose either soldier’s **Standing mark**, then **Edit in draft**. Drag the mark, enter its exact coordinates, or use the heading controls. Select **Move whole station here** to carry both soldiers and any walk-in points around that mark. Undo restores the whole move. **Apply fields** still edits one mark. Each station can be placed independently. A draft can contain placements for both drills.

Use **Export & import → Export draft JSON** to hand off the layout. The private placement builder reads the saved Command 1 main-deck geometry, the protected outlines in the export and the routes for the selected drills. A single edited standing mark can define the whole pair. Additional moved marks on that station must agree on position and heading. The review checks the arm-check approach footprint and the line between standing-punch partners, including narrow protected areas between their feet. Walking, body clearance and foot contact at a new spot still need a game recording.

The [paired station builder](source-review/floor-planner-20261110-workspace/Station-Placement/Build-Paired-Station.py) accepts the exported file, the private asset directory with `--assets`, and either `--review` or `--output` with a new directory. The output contains the placed route package and matching `NativeCqcTraining.lua`, plus the original components and a verified rollback. The [archive builder](source-review/floor-planner-20261110-workspace/Station-Placement/Pack-Paired-Station.py) accepts the verified component directory with `--placement`, the canonical project with `--project`, and a new private trial directory with `--case`. The current compiler supports both arm-check and both standing-punch stations on Command 1 in layout 3. The current standing-punch placements use the scene.23 controller and its matched actor-local motion archive. Explicit older arm-check packages remain available through the version selector. [Reopened route and controller](<C:/Users/Admin/.codex/visualizations/2026/10/05/01a10b3e-8df7-7ed2-b183-28a41ce5746e/imb-planner-paired-stations-20261120/qa-browser/translated-and-turned-candidate/candidate.json>)
