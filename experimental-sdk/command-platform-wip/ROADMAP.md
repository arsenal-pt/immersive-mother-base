# Immersive Mother Base v1.0 development roadmap

Snapshot of the current project goal, November 30, 2026.

## Goal to use in Codex

> Bring Immersive Mother Base to a playable, placement-ready v1.0 using this roadmap. First recover the full cast, paired CQC and props from the DD return and low-morale cutscenes. Get two ordinary DD pairs performing upright, partner-facing throws, strikes and disarms, exchanging roles and resuming duty. Bring the spectators, Ocelot and practice boards into scheduled activities. Let soldiers take turns at hand-placed or automatically placed targets, including four soldiers using four independently reacting targets. Prove ordinary Command 1 gatherings, muster, real shower use, staffed sick call, schedules and recruit enrollment in game. Carry the photo-guided Floor Planner and verified activities through the other platforms, departments and construction stages. Use the shared MGSV research sources and owned game files. Continue through investigation, implementation, in-game verification and reversible packaging until the remaining work is placement choices and optional polish.

## 1. Recover the two scenes and make CQC work in free roam

Start at **00:08** in the DD return video and **00:13** in the low-morale video. Trace `LongTimeNoSee_DDSoldier` and `MoraleOfMBIsLow` separately. The upload and game stream may use different clocks. Keep the earlier Ocelot instruction scene as an additional source. The D-Dog affection and FOB-attack variants have separate IDs. [Return reference](https://youtu.be/a0UdNtV1ZrM?t=8) · [Low-morale reference](https://youtu.be/3pEwEzoHKUo?t=13) · [Exact archive and cast evidence](Scene-Training-Sources.md).

1. Recover the complete local scene references, including the fighters, reactions and recoveries, surrounding DD soldiers and Ocelot where present. Follow each scene through its package pair, descriptor and stream. Identify complete character models, heads, uniforms, rigs, body and face motion, props and their attachments. Record which resources are embedded, shared, inherited or unresolved. Bind each useful action to its source and hash, actor, rig, motion span, root transform and synchronized counterpart or prop event. Produce a titled full-character preview and still for each supported motion. [Animation research workflow](Animation-Research-Workflow.md).
2. Isolate the existing lean with the exact neutral played alone and after the same throw. Record each soldier’s facing, anchor and transition through entry, contact, recovery and the swap. Give each role its own approach and recovery facing. Calibrate the paired contact transform independently. Qualify the receiver, reaction and return pose before adding each move to the routine.
3. On ordinary Command 1, show a throw, matched punch/reaction and weapon disarm with visible prop, handoff and equipment restoration. Both pairs must finish a cycle in both roles and repeat. Film them through the swaps and check upright posture, ground contact, partner facing, drift, recovery and exit. Have the surrounding soldiers gather, react and disperse back to duty. Verify ordinary Soldier2 and named actors separately. Use the supported motion outside the event while preserving story state, morale, camera, player controls and save.

## 2. Build reusable target practice

- Compare the pictured upright target with the actual stock geometry, face and pedestal. Catalogue paper targets, folding boards and training dummies separately wherever supported. Bind each to its package, model, entity and state changes. Recover Ocelot’s own shooting animation and attachment timing. Qualify who can shoot, supervise or wait on each controller.
- Give each range editable target, shooter, waiting and approach marks, headings and capacity. Let the user move points or the whole layout. Automatic placement picks among valid sites on the current deck, accounting for obstacles, reachable approaches, occupied spaces and story protections. Preserve user placements. Reduce capacity or use another supported facility when the platform cannot fit four lanes.
- Start with one DD soldier on one assigned board. Require an actual NPC shot and matching board hit, a visible fall, a reset and a second hit. Check a miss and a neighboring board so the wrong board cannot receive credit. Then test four DD soldiers using four independent boards across repeated cycles, waiting staff rotating in and everyone resuming duty.
- Verify Ocelot and other eligible characters in their normal availability windows. Exercise interruptions, player priority, departures, reload and the ordinary Command target-practice side op. Record synchronized actor, shot, board state and gameplay footage for each supported variant.

## 3. Finish the planner and its handoff to the game

- Default to named decks. Main floor is the main deck. Number the substantial upper floors and lower decks in order. Keep short stairs, tiny height changes and exact NAV surfaces in the survey view. Give roofs their own entries and show the floor, access and photo evidence for each usable roof.
- Give each surveyed platform and level a real in-game overview or scene photo with camera position, view direction, build and capture date. Mark gaps in the photo and geometry coverage. Treat perspective pictures as map-linked references. An image becomes a placement underlay only after registration to verified world control points.
- Let people place, drag, rotate and reshape points, polygons and circles. Include heading arrows, adjustable grid snap, mouse and keyboard pan, undo and redo, import and export. Keep drafts and deep links stable across revisions.
- Keep stock fixtures, mod facilities, story protections, walls, roofs and draft changes on independent layers. Make baseline mod positions editable through draft copies with stable source IDs. Track unsurveyed fixture and obstacle coverage.
- Retain the requested outline and export the usable portion. Intersect with the selected floor’s mapped surfaces and remove mapped obstructions and protected areas. Carry exact world height, coordinates, heading, source IDs and limitations. Confirm loaded collision and native route reachability before applying a placement. Store camera and placement geometry in world space so a later angled view can use the same data.
- Build a reviewed placement-to-layout adapter. Resolve the platform and construction variant, show which route and source definitions will change, then compile a reversible candidate. Test old draft imports, protected overlaps, variant mismatch, save conflicts and rollback.

## 4. Make Command Platform 1 playable end to end

Use the accepted private package as the repeatable baseline. Keep its earlier round, routine and onboarding results as historical evidence. Reopen the visible features in the quality review. [Private v1.0 review](Private-V1-Quality-Review-20261110.md).

| Activity | Acceptance |
| --- | --- |
| Arrival and movement | Each required entrance, deck, roof and linked room has evidence for floor support, correct door clearance, arrival and exit. Record rendering, streaming and frame times from the tested build. |
| Muster and gathering | Troops arrive on the actual marks, face and space correctly, complete the activity and resume their schedules. Gatherings resume after interruptions and training. |
| CQC | Each pair approaches, faces its partner upright, repeats and swaps roles with correct contact and recovery. Test the neutral clip alone and after the throw to isolate the lean. Validate a strike and a disarm as separate paired routines, using the supplied scenes for matched reference where their evidence applies. |
| Range | Verify a user-placed layout and an automatically selected one. Observe NPC hits, individual board resets, changing occupants and normal duty return. Record which cast and controllers actually work. |
| Shower | Queue outside the actual fixture, admit one user at a time, show entry, washing and exit, and preserve player access. Confirm need relief and interrupted cleanup. |
| Sick call | A supported medic is present. Patients line up, receive the supported treatment, leave and resume their routines. Verify relief, capacity and interruption. |
| Routines and staff | Core service and shift schedules work in ordinary play, with persisted roles, recruit intake and correct controller capability. Keep specialist and named/story actor restrictions. |

Use the same roster for drills, gatherings, muster and care, including new recruits on the progression save. Verify rank-appropriate duties, schedule conflicts, interruptions, reload and return without duplicating staff. Leave field recruitment and deployment to the user. Use the previously observed nine-person muster, gathering, genuine recruit and shower-door queue as separate regressions. Shower entry, washing, exit and staffed treatment each require direct observation.

Capture the actual candidate in game and keep the source and version pins, reproducible install, footage and telemetry, failed cases and clean restore. Preserve the current progression save.

## 5. Extend by construction variant

Apply the pipeline to Command Platforms 2–4, then Combat, Support, R&D, Base Development, Intel and Medical. Use each platform's native transform, connection graph and build grade. Design each department's required services and spaces around its own geometry and staff. Use the contribution guide’s departmental space list and protect story/FOB doors, Paz, Huey/Battle Gear and other conditional facilities.

Track coverage by layout, department, platform, completed grade and variant. Include known decks and roofs, native source, fixture and photo evidence, safe approaches, services and fallback, feature test, performance and restore. A smaller or partially built base should route staff to its own compatible shared facilities. Unsupported paths or actor types should resolve to a clear availability state. Reuse the resolver and layout workflow while testing every distinct geometry, route and controller combination that changes behavior.

Start rollout with Command 2’s verified water service and a second construction variant. Compare their map, fixture and route behavior with Command 1 before making the workflow a template for the rest of the base.

## Completion condition

The planner opens a real, readable view and supports edits on the tested platforms. A placement can go from draft to a reviewed, reversible native candidate through a documented workflow. Each supported construction variant has core services, safe fallbacks and evidence for the behavior it exposes. Command 1 has a complete gameplay demonstration, and the other departments have their own coverage and verification records. The remaining work consists of choosing among tested locations, adding decorative details and optional extensions such as the angled view.

Build a reproducible install and rollback from authored files. Verify compatibility, frame times and restoration on the candidate that appears in the showcase. Show the paired drills, range rotations, gatherings and functioning facilities. Keep an explicit register of unsupported variants, actors and assets. An unresolved core feature stays on the v1.0 list. Distribute eligible authored code, definitions and build instructions under the contribution guide. Keep extracted characters, motions, game archives, saves and private builds local.

All MGSV workers use the source baseline in the workspace AGENTS.md. Record source revision, local asset identity, offline checks and native observations with each material finding. Advance to the next in-scope step after a milestone. When an asset binding, decoder or game test is blocked, record the precise dependency and continue independent work.

## Planner delivery already verified

The live planner uses the existing layout 3 geometry and draft schema. It adds 10 private Command 1 game screenshots, named decks and roof survey references, and 72 stock and mod reference marks. Command 2 has the saved verified water anchors. The available photos, authored room annotations and actual supported deck surfaces are recorded independently. The archive contains one saved construction layout’s map and known template gaps. Further platform and grade coverage, native placement compilation, roof access and the reopened gameplay work remain part of the active goal.

The standalone planner and dashboard embed passed browser checks. The existing live draft was preserved at revision 23. The private platform coverage record tracks the next surveys and native checks.
