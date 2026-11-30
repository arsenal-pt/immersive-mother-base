# Immersive Mother Base long-term roadmap

Public planning snapshot. The current [v1.0 scope](ROADMAP.md), [native gameplay status](gameplay-status.json) and [retained idea register](Parked-Simulation-Ideas.json) are published alongside this plan. Detailed task execution, authorization and private run evidence remain in the development workspace.

Updated November 30, 2026.

## Read this when choosing work or a release boundary

Use this document when setting the next feature, accepting a milestone, planning a version, resuming after a pause or recovering context. Use CURRENT_CHECKPOINT.md for the present state and authorization, TASKS.json for task execution/evidence, and Placement-Ready-Roadmap.md for the full v1.0 acceptance scope. Parked-Simulation-Ideas.json retains the original idea records and their stable IDs.

The current v1.0 goal is paused by the user. This update authorizes planning and source documentation. Proposed version numbers below describe a release sequence and can be revised explicitly as capability evidence develops.

The existing simulation roadmap and 29 saved ideas already provide long-term history. This plan consolidates that material with the later placement-ready goal and the user's November 30 additions. Source records and dated decisions remain linked for details.

## Product direction

Make Mother Base feel like an inhabited working base. Staff should have persistent identities, appropriate jobs, needs, shifts, facilities, social time and visible activities. New supported recruits join the same system. The user can configure placement through a coherent planner and inspect actual staff behavior through the companion dashboard.

Each department and construction variant needs suitable spaces, reachable services and honest fallbacks. Activities should look organic, share people/resources consistently and return participants to normal duty. Player access, progression, story availability and supported upstream behavior are part of acceptance.

## Current v1.0 boundary

Placement-Ready-Roadmap.md is authoritative for v1.0. Its existing requirements continue to belong to that release.

| Required area | Evidence needed before v1.0 acceptance |
| --- | --- |
| Scene-derived CQC and cast | Both ordinary pairs perform upright, partner-facing throws, strikes and disarms with matched reactions, visible prop ownership where required, natural returns, role swaps, repeat cycles and duty release. |
| Practice ranges | Actual NPC shooting, the correct target reacting and resetting, repeated hits, four independent lanes/rotations, placed and automatic layouts, supported Ocelot/other cast and stock side-op compatibility. |
| Core daily life | Ordinary gatherings, muster, actual shower use and staffed sick call. Preserve essential meal/water/rest coverage, shift priorities, rank rules, persistence and genuine recruit enrollment. |
| Planner and dashboard | Named standable decks/roofs, meaningful photo/fixture references, placement editing and headings, usable-area handling, live soldiers/Snake and a reviewed reversible placement-to-game workflow. |
| Platform coverage | Command 1 acceptance followed by the requested Command 2–4 and departmental construction variants, supported facility coverage and tested small-base fallbacks. |
| Release quality | Exact candidate footage/telemetry, compatibility and measured performance, reproducible authored-source packaging, install/restore and documented remaining limitations. |

At the November 30 checkpoint, four CQC drill types have two complete native role cycles at both stations. Kick recovery, further visible animation acceptance, facilities, shooting and broader platform coverage remain open. Detailed current results belong in CURRENT_CHECKPOINT.md and TASKS.json.

The earlier meal endpoint work and core shower/sick-call/CQC requirements retain their existing release acceptance. Later dining, crowd and medical enrichment below extends those baselines.

## Proposed release sequence after v1.0

These are planning targets. Select a finite candidate scope at the start of each release and record changes to it with reasons and retained backlog IDs.

| Planning target | Theme and first deliverable | Boundary for the version |
| --- | --- | --- |
| v1.0.x | Fix regressions in the accepted v1.0 behavior, saves, layouts or compatibility. | The reported regression is reproduced, fixed and checked against the affected supported variants. |
| v1.1 | Dining and daily-life enrichment. Begin with an eating/mess area, visible eating and orderly seat/queue rotation. | The selected dining loop works from arrival through eating, relief, cleanup/exit and return to duty, including simultaneous diners and interruptions. |
| v1.2 | Ground operations. Begin with soldiers boarding, driving, parking and leaving an assigned vehicle. | The selected transport/work cycle repeats with actual drivers, safe pedestrian interaction and clean ownership handoff. |
| v1.3 | Walker Gear duty and training. | A supported soldier can approach, mount, operate along the selected circuit, park, dismount and resume duty across repeated rotations. |
| v1.4 | Base aviation. Begin with a supported helicopter/crew routine and ground-crew coordination. | The selected arrival/landing/service/departure cycle works with protected helipads, stock flight availability and safe staff release. |
| v1.5 | Base security activity. Begin with a working drone loop and separately qualified security cameras/operator duty. | The selected drone/camera behaviors run on supported native controllers with bounded population, interruptions and lifecycle cleanup. |
| Later releases | Remaining social, medical, maintenance, environmental and departmental ideas from the retained backlog. | Each release closes a deliberately selected, evidence-backed group of ideas and preserves earlier accepted behavior. |

The initial post-v1.0 priority is the dining loop. Vehicle control, Walker Gear, helicopter, drone and camera research can proceed as independent finite work when authorized and useful. Feasibility findings may change the order or split a proposed version.

## November 30 additions and extensions

### Eating area and mess routines

Extend IDEA-019, Mess Hall Rush Hour. Provide a recognizable eating area with seated or otherwise supported dining positions, a serving/queue approach and room for people to leave. The planner should expose tables, chairs, queue/serving points, access and occupancy. Use an appropriate existing space or a reviewed later layout.

A diner should walk in, wait when needed, occupy a real usable position, visibly eat/drink with supported animation/props, receive the appropriate need effect, leave and rejoin the schedule. Add multiple diners and rotations after one complete visit works. Follow with meal peaks, cleanup, kitchen/support staff and the previously requested small social variations as supported.

Preserve essential meal availability during closures, partial construction, seat contention, urgent duties and interrupted visits. The existing basic hunger/meal routine remains part of the current simulation baseline.

### Drones

IDEA-030 covers visible drones participating in base activity. First determine which owned native UAV/Cypher resources and controllers load safely in ordinary Mother Base. Define launch/arrival, a suitable native flight circuit, loiter/return and a parking or recovery state. Link staff/operator or maintenance work where the supported controller allows it.

Acceptance requires a visible repeatable loop, correct entity identity, interruption/despawn handling, save/streaming behavior and bounded active instances. Determine the desired patrol/inspection/security role during the feature design.

### Soldiers using Walker Gears

IDEA-031 covers actual staff use of a supported Walker Gear. Define approach and mounting points, operator identity, a training or duty circuit, parking, dismounting and the return to ordinary work. Include pedestrian separation and platform-specific clearance.

Verify the operator, machine, motion, controller and route together. Treat bridges, narrow decks, unavailable equipment, interruptions and returning operators as explicit cases. Reuse the shared roster and reservations.

### Soldiers driving vehicles

IDEA-032 covers real staff-operated vehicles for base work, transport or training. Start with one compatible vehicle and one real driver. Expand to passengers, loading/service stops and rotating drivers where supported. Use the earlier motor-pool and maintenance ideas as related work.

Survey driveable routes, parking, boarding and pedestrian areas per platform/build. Verify boarding, driving, stops, parking, exit and the driver's duty return, including player interaction and stream/reload boundaries.

### Helicopters and ground crews

IDEA-033 extends the helicopter ground-crew reactions already recorded in IDEA-013 into a supported aircraft routine. Research aircraft availability, crew addressability, route/pad ownership and conflicts with the player's support helicopter and story sequences.

Plan the chosen approach, landing, ground service/loading, departure and standby cycle. Add pilot/crew rotations and hand signals only with compatible actor/controller evidence. Native observation must cover rotor/ground clearances and regular service recovery.

### Cameras

IDEA-034 records the planning interpretation of cameras as base security/CCTV cameras and associated operator/watch duty. The existing optional CQC observation camera remains part of the current controls work.

Determine which physical camera entities, scan/aim states, viewing options and monitoring behaviors are supported. Plan editable placements, orientation/coverage, optional operator stations and integration with guard schedules. Establish viewing/control and performance constraints before selecting a live-feed design.

Verify visible camera behavior and the corresponding duty state. Protect stock story/FOB devices and preserve the player's chosen camera when an optional view ends. The exact desired surveillance/viewing behavior can be refined when this feature is selected.

## Other retained directions

- Continue the original 29 simulation ideas in the register below. Core CQC/care coverage already required for v1.0 stays in its current tasks. Crowd, medical and personality variations can extend accepted routines in later releases.
- Extend persistent roles, leadership, relationships and restrained individual variation using the existing rank ceilings, eligibility and shared registry.
- Develop departmental rooms, barracks, workshops, offices and specialist activity around verified platform/build geometry. Follow the earlier Special-Room-Integration-Plan.md for conditional Paz/Huey/Battle Gear spaces and reusable assets.
- Keep later angled/3D planner views compatible with stored world-space placements, camera records and source identities.
- Continue motion/prop/character research and the reference library through Animation-Research-Workflow.md. Whole-game catalogue coverage and the animation-library workflow retain their own task status and scope.
- Investigate larger logical populations, unloaded staff simulation and optional backend/tooling changes against measured runtime cost. REDox/SpacetimeDB evaluation is retained as deferred research in MB-TOOLS-RESEARCH-001.
- Preserve base defense as a future design topic recorded in the earlier parked-project notes. Its gameplay scope and compatibility need definition before a release assignment.

## Architecture that supports the roadmap

Use the existing shared roster, life scheduler, capability resolver and planner data as the integration points. Future activities need to declare eligible controllers/roles, required facilities/equipment, approach/interaction/exit positions, capacity, priorities, interruption behavior and evidence-backed completion conditions.

Persistent person identity and assignments must survive supported roster changes and reloads. Native handles and activity/equipment ownership must be revalidated when their lifetime changes. Reserve a seat, vehicle, machine, pad, camera station or target through the same ownership model that coordinates current activities. An interrupted operation should leave a consistent state for retry or normal duty.

Store authorable placement and schedule data outside individual activity scripts. Identify the department, construction variant, world transform, route/nav dependencies and protected regions. Adding one new recruit or moving an accepted station should reuse these definitions.

Keep format conversion, decoded previews, native commands and observed gameplay evidence distinguishable in task records. The current planner projects stock NAV2-derived geometry. New NAV2 baking for changed floors and controller-specific vehicle/air navigation still need their own native proof.

Measure active entity counts, per-frame work, telemetry cost and frame times as systems expand. Use the existing finite resource limits and checkpoints recorded for the actual task. Preserve versioned data migration, install/restore and meaningful feature availability when a capability is missing.

## Milestone and release completion

For a selected feature, record its supported actor/controller and platform/build combinations, required resources, dependencies, authored change, verification scope and next evidence question.

A release candidate is ready for its existing publication workflow when every feature selected for that version meets its acceptance criteria, required regressions and compatibility checks pass, installation/data migration/restore are verified, and release notes/showcase match the candidate. Required open failures keep that version in progress. Deferred optional work retains an explicit backlog ID and reason.

Native activities need evidence for arrival, actual interaction, completion effects, exit and clean ownership/duty return. Repeated users, interruption, saving/reloading and the relevant stock-system interaction belong to the feature's proof. An unavailable resource, missing controller binding or observed failure stays visible in the ledger.

Use the publication and deployment authority recorded in CURRENT_CHECKPOINT.md and DECISIONS.md. Cross-game or other externally sourced animations retain the user's explicit review-and-approval requirement.

## How every agent keeps the plan current

1. Recover CURRENT_CHECKPOINT.md, the active TASKS.json entries and the relevant version/theme here before choosing the next implementation step.
2. Map a new user idea to an existing backlog ID or add one. Record its source, intended release, dependencies, acceptance and planning/implementation status.
3. At a meaningful feature checkpoint, update the task evidence and this plan's affected milestone. Keep superseded results in dated history.
4. After a verified milestone, select the next dependency-ready item within the authorized version. A pause, concrete blocker or completed release boundary determines the stopping point.
5. When a version closes, retain its release record and remaining IDs, choose the next finite version scope from this plan, and carry the current next action into the checkpoint.
6. Mirror and locally commit the scoped authored updates under the project completion checklist. Keep the public roadmap synchronized with authorized source publication.

The roadmap holds product direction and release boundaries. TASKS.json holds executable work and evidence. Parked-Simulation-Ideas.json holds stable idea identities and original wording. CURRENT_CHECKPOINT.md holds the present state, next action and authorization.

## Source and recovery index

- The user conversation through November 30, 2026, including the current post-v1.0 request, supplies the new topics and interpretation of the eating area.
- Simulation-Roadmap.md, especially Ordered work and Parked ideas and projects, preserves the earlier simulation plan.
- Parked-Simulation-Ideas.json preserves all 29 original individually recorded ideas. IDEA-019 is extended and IDEA-030 through IDEA-034 are additive.
- Placement-Ready-Roadmap.md carries the later, broader v1.0 goal and its actual acceptance boundary.
- Development-Plan.md, TASKS.json, DECISIONS.md and Special-Room-Integration-Plan.md retain implementation decisions, past tests and the parked-room constraints.
- Engine/controller research starts with the MGSV Modding Wiki command catalogue at revision 2326cdf753a6fcfefb1867dd66ed97a078d4d114 and FoxRE at f14a8a1575671e483d66a613b9a8d2c2c42d3d72. These source descriptions guide research. Owned-build and native gameplay evidence establish support for this mod.

[MGSV commands reference](https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/Commands.md) · [FoxRE reference](https://github.com/WannabeCoderLuc/foxre-wiki/tree/f14a8a1575671e483d66a613b9a8d2c2c42d3d72)

## Retained idea register

The original IDs and descriptions below remain available for release selection. Their individual task/native status must be read with the later checkpoint. Related ideas stay linked so variants can share implementation without losing the original request.

| ID | Saved idea | Requested behavior | Planning theme |
| --- | --- | --- | --- |
| IDEA-001 | Toxic CQC Loop | Combat-platform fight circles, stock enemy hand-to-hand sparring and compatible crowd-cheering audio. | Core v1.0 CQC plus later crowd variations |
| IDEA-002 | Sick Bay Congestion | Low-health or deployment-returning staff seek Medical; injured sitting/leaning candidates. | Core v1.0 sick call plus later congestion |
| IDEA-003 | Post-Traumatic Solitude | Occasional quiet horizon-watching near safe railings; old Mother Base soldier behavior candidates. | Later wellbeing/social |
| IDEA-004 | Disciplinary Standing | A junior soldier at attention and a senior soldier scolding. Command-room placement requires separately resumed room work. | Later discipline and leadership |
| IDEA-005 | Slacker Guard | Rare patrol detours behind containers or into existing alcoves; standing-sleep or magazine-reading candidates. | Later guard variation |
| IDEA-006 | Stink Repulsion | Coughing/face-cover reactions to Snake's actual foul-odor status. | Later player/social reactions |
| IDEA-007 | Motor Pool Inspection | Mechanic inspects parked vehicles using compatible crouched repair actions and props. | v1.2 ground operations |
| IDEA-008 | Cardboard Box Club | Very rare staff box hiding, player-triggered exit, salute and compatible Boss response. | Later rare social events |
| IDEA-009 | Armory Inventory Check | Shelf/ammunition inventory actions; locker-room placement depends on usable existing space or later room work. | v1.2 supply/inventory work |
| IDEA-010 | Contraband Trading | Two staff exchange an item/document and react to Snake's proximity. | Later bounded social events |
| IDEA-011 | Radio Banter Boredom | Isolated guards use compatible mundane radio audio and Diamond Dogs voice candidates. | v1.5 watch duty and later dialogue |
| IDEA-012 | Night-Watch Exhaustion | Around 03:00, tired guards occasionally yawn, stretch or rub their eyes. | Later night-watch variation |
| IDEA-013 | Helicopter Ground Crew Bravo | Nearby pad staff react to verified helicopter approach/rotor wash with suitable dust-cover gestures. | v1.4 ground crews |
| IDEA-014 | Procedural Saluting Errors | Rare distracted/tired late salutes or fumbling props, subject to available assets. | Later recruit/duty variation |
| IDEA-015 | Interactive Wildlife & Mascot Life | Dogs/birds, feeding, petting or shooing where native entities/actions are supported. | Later wildlife/mascot activity |
| IDEA-016 | Dear John Breakdown | Occasional isolated letter-reading/distress scene with compatible peer responses. | Later wellbeing/social |
| IDEA-017 | Realistic Weather Adaptations | Rain-driven shelter seeking, supply protection and compatible clothing/audio reactions. | Later weather-aware routines |
| IDEA-018 | Vehicle Maintenance Realism | Varied repair stages, difficult bolts, grease, dropped tools and tire handling. | v1.2 motor pool |
| IDEA-019 | Mess Hall Rush Hour | Scheduled meal peaks, queues, seat contention, food complaints or dessert trading; no new room construction now. | v1.1 dining |
| IDEA-020 | Imperfect Janitorial Work | Detail-duty cleaning variations and distraction when officers are absent. | v1.1 daily-life enrichment |
| IDEA-021 | Prank Retaliation Loops | Persistent rare prank/consequence chains involving lockers, boots or helmets. | Later rare social events |
| IDEA-022 | Physical Fatigue Scaling | Deployment fatigue influences gait, posture, treatment and sleep needs after verified deployment data integration. | Later wellbeing/deployment integration |
| IDEA-023 | Scared Straight Guard | Player catches a slacker; startling response and a bounded period of heightened vigilance. | Later guard variation |
| IDEA-024 | Black Market Trade | Rare concealed contraband exchange interrupted by an officer/player; related to Contraband Trading. | Later bounded social events |
| IDEA-025 | Post-Traumatic Nightmares | Rare night rest disturbances. Barracks placement stays dependent on later usable spaces. | Later wellbeing/rest |
| IDEA-026 | Hyper-Reactive Stink Radius | Stronger foul-odor reactions: gagging, collar cover and safe stepping aside; related to Stink Repulsion. | Later player/social reactions |
| IDEA-027 | Overzealous Rookie | New-recruit gear checks, salute rehearsal and stiff marching where compatible. | Later recruit development |
| IDEA-028 | Dynamic Workout Failures | Occasional workout error and spotter response; requires safe paired actions and suitable equipment. | Later workout variation |
| IDEA-029 | Radio Chatter Realism | Patrol humming/whistling/radio-check and mundane dialogue variations; related to Radio Banter Boredom. | v1.5 watch duty and later dialogue |
| IDEA-030 | Base drones | Visible drone/UAV base activity with a supported flight circuit, loiter/return and staff/operator or maintenance integration where compatible. | v1.5 drones |
| IDEA-031 | Soldiers operating Walker Gears | Staff approach, mount, operate, park and dismount Walker Gears for supported training or duty, then resume their routines. | v1.3 Walker Gear |
| IDEA-032 | Soldier-driven vehicles | Staff drive compatible vehicles for base work, transport or training with boarding, route/stops, parking, exit and duty return. | v1.2 vehicle use |
| IDEA-033 | Helicopter and crew routines | Supported helicopter approach, landing, service/loading, departure and standby with crew rotations and ground-crew coordination. | v1.4 aviation |
| IDEA-034 | Base security cameras and watch duty | Security/CCTV camera entities, placements, orientations, supported scan/observation and associated operator/watch routines. | v1.5 security cameras |
