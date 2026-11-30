# MGSV navigation: editable data and destination control

Research date: 2026-11-03. Status: source research and proposal only. No installation, extraction, converter execution, game launch, runtime command, native test or resource probe was performed.

## Finding

MGSV navigation is **precomputed data, not inherently immutable**. Public tools can inspect NAV2, alter certain existing fields, and build a new NAV2 from authored geometry. That does **not** establish that a tool is installed here, that a rebuilt Mother Base mesh loads correctly, or that our current NPC controller accepts arbitrary XYZ destinations. The cheapest first step is to improve destination control on existing traversable space, keeping navmesh rebuilding for geometry that actually lacks navigation. [NAV2 format/tool reference](https://github.com/oldbanana12/Nav2/blob/c97659afd9aaf5d9d33353fa9c3afa4f58e45497/README.md), [Obj2Nav2 author workflow](https://github.com/oldbanana12/Obj2Nav2).

“NPCs can walk to arbitrary reachable destinations” is a reasonable development objective. It is **not a verified current capability** of this mod, and “reachable” must include actor type, loaded navigation, connected surfaces and supported traversal.

## The different layers

| Layer | What it supplies | What it does not establish |
|---|---|---|
| Navigation mesh, **`.nav2`** | Walkable geometry and graph information for pathfinding. NAV2 contains vertices/faces and navigation structures, including tile relationships. | A new visible floor or a new command does not automatically supply valid navigation. |
| Collision | Physical support and obstacles. | A collider is not a navigation bake. A walkable-looking mesh may disagree with collision. |
| Authored route set, **`.frt`** | Named paths, nodes and node/edge behavior events. | It is not the whole navigation mesh. A route is also more than a geometric polyline. |
| Traversal actions, **`.nta`** | Entry/exit positions and action hashes for traversal such as StepOn/StepDown. | NAV2 changes alone do not prove ladders, steps or other special transitions work. Ordinary connected stairs and action-based transitions must be distinguished. |
| Destination/controller | Chooses the goal and behavior that should use navigation. | A command belonging to Quiet, a dog or a mech is not automatically a Soldier2 command. |
| Loading and actor/world binding | Makes the appropriate navigation data available to an actor. | Correct data on disk does not prove it is loaded in the relevant platform/mission context. |

The format distinction comes from the primary [NAV2 specification](https://github.com/oldbanana12/Nav2/blob/c97659afd9aaf5d9d33353fa9c3afa4f58e45497/README.md), [FRT documentation](https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/FRT.md), [NTA documentation](https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/NTA.md) and [object-specific command reference](https://mgsvmoddingwiki.github.io/Commands/). Collision/navigation disagreement is an engineering implication; the Obj2Nav2 author explicitly models obstacle cutouts and actor clearance rather than treating rendered/collision geometry as an automatic bake. [Author workflow](https://github.com/oldbanana12/Obj2Nav2).

FoxRE's research describes `NavxNavBlock` fields including world name, NAV2 path, tile and scene; actors bind to a navigation world through their controller. This supports treating world/tile/streaming as a separate check, but its survey is not a new test of our Mother Base build. [FoxRE NAV2 research, revision f14a8a1](https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/formats/nav2.md).

## Tools: what is actually supported

| Tool/source | Inspect | Modify or rebuild | Installation and proof boundary |
|---|---|---|---|
| **OldBanana NAV2 specification + `nav2.bt` / 010 Editor** | Template exposes NAV2 structures. | Author documents editing navigation flags. This is field editing, not an automatic geometry rebuild. | MCP catalog entry is documentation-only, no automated adapter, installed **unknown**. 010 Editor installation was not established. [Pinned specification/template](https://github.com/oldbanana12/Nav2/tree/c97659afd9aaf5d9d33353fa9c3afa4f58e45497), [author flag guide](https://github.com/oldbanana12/Nav2/wiki/Editing-Flags). |
| **BobDoleOwndU/Nav2Parser** | Source-confirmed CLI reads NAV2 and displays header/manifest/NavWorld information. | The inspected entry point supplies no rebuild operation. | MCP: installed unknown, execution unsupported. Do not confuse it with the expanded fork below. [Actual Program.cs, 2ac9236](https://github.com/BobDoleOwndU/Nav2Parser/blob/2ac92368292fbc17f4b88d8412dea3ffc2ea1943/Nav2Parser/Program.cs). |
| **OldBanana/Nav2Parser** | Author documents NAV2 → OBJ and PNG visualization, including geometry and graph views. | Useful for inspecting a rebuilt mesh; exporting OBJ is not proof of lossless NAV2 round-trip. | Public project exists; local installation/build and round-trip were not verified. [Author README](https://github.com/oldbanana12/Nav2Parser). |
| **OldBanana/Obj2Nav2** | Input is authored Wavefront OBJ. | **Rebuild candidate:** converts OBJ to `output.nav2`; it subdivides a deliberately simple, triangulated walkable surface. This is not a one-click bake from the entire collision map. | Author supplies a Cuba example package reported to load the generated NAV2. This is author evidence, not our MB test. No verified local install or adapter. [Author workflow/example](https://github.com/oldbanana12/Obj2Nav2). |
| **FoxKit / FoxLib** | Documented FRT route import. | Documented route creation/export. | Route tooling is relevant to a planner abstraction. Neither having Unity nor having a model editor proves NAV2 generation support. No new installation check or route export was run. [FoxKit](https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/FoxKit.md), [FRT](https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/FRT.md). |
| **FoxRE documentation/library claims** | Documents decoded NAV2 and round-trip claims. | Describes vertex translation/raising with related graph/grid updates. Explicitly excludes topology additions/deletions, tile merging and new worlds in that editing tool. | Public wiki documents private tools; indexing it does not install them. Its described edit was explicitly not tested in game. [Pinned NAV2 research](https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/formats/nav2.md). |

The flag guide's suggested value is exploratory, not a universally safe “enable navigation” setting. Preserve existing flags and understand the actor/mesh class before changing them. [Flag guide, last shown edit 2021-01-05](https://github.com/oldbanana12/Nav2/wiki/Editing-Flags).

The MCP's **actual registered installation inventory**, read through `server_status` version 0.3.1, lists installed GzsTool variants, FoxTool and other converters. It does **not** list a NAV2 converter adapter. GzsTool and FoxTool can support package/DataSet work; their presence is not NAV2 rebuilding support. `get_modding_tool` explicitly returns `installed:null` and `execution_supported:false` for the catalogued NAV2/Nav2Parser entries. This is not a whole-machine absence claim: untracked copies elsewhere were not searched or executed.

FoxRE documents successful byte-identical serialization on its own test collections, but that is not proof that an edited graph loads or that our game/controller uses it correctly. Its separate runtime article still identifies path queries and route following as open work. [Format status](https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/formats/nav2.md), [runtime boundary](https://github.com/WannabeCoderLuc/foxre-wiki/blob/f14a8a1575671e483d66a613b9a8d2c2c42d3d72/docs/explain/routes-and-navmeshes.md).

## What currently blocks destination requests in this project

The canonical **source** confirms a route-based adapter:

- [NpcSoldiers.lua:27](<G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/NpcSoldiers.lua:27>) assigns `SetSneakRoute` with a route name and point. Its `ApplyLifeAction` at lines 74–80 requires `action.target.route`; it does not read target XYZ for the move.
- [NpcCivilians.lua:69](<G:/My Drive/Desktop Files/Documents/ChatGPT/Agentic Game Mods/MGSV-MCP/workspace/motherbase-native/NpcCivilians.lua:69>) uses a Hostage2 flag/route combination. Its move branch at lines 139–151 selects `action.target.route` and calls `walk`, which sends route point zero.
- PROJECT_MEMORY revision 250 already records the ignored-XYZ issue and warns that the historical route builder is append-only, not an authenticated replacement for the currently installed FRT.

Changing coordinates in the planner alone therefore cannot change the destination sent by these source adapters. This is not proof that the engine lacks destination pathfinding. The canonical files were read and hashed; **their equality to a fresh installed E: provider was not authenticated**.

The primary command reference lists **Soldier2 `SetCommandAi`** with `commandType`, `commandIndex`, XYZ and type-dependent parameters, and `RemoveCommandAi`. It does not establish a general-purpose walking commandType or its completion/cancellation contract. **`MoveToPosition` is listed for BuddyQuiet2**, not ordinary soldiers. Names and XYZ fields alone are insufficient evidence for a production go-to function. [Object-specific command table](https://mgsvmoddingwiki.github.io/Commands/).

Routes already support behavior events and messages on arrival. Sneak/caution/alert states select different routes; combat behavior can supersede ordinary patrol. A controller must respect these states rather than continually force a stale life-simulation order. [Route behavior and events](https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/blob/2326cdf753a6fcfefb1867dd66ed97a078d4d114/wiki/Route.md).

## Cheapest practical roadmap

This is a proposed development order, not implementation or runtime authority.

1. **Expose destinations to the planner, retain the native transport internally.** A service/room/meeting point should be the planner's goal. Resolve it to a known route/point, actor class and loaded platform. Users should not manually choose RouteA/B/C. Keep unsupported or unreachable points unavailable instead of moving an actor through walls or faking arrival.
2. **Prove the existing navigation lane first.** With one ordinary actor and existing mesh, verify a same-floor goal, a goal around an obstacle, one floor/stair transition and a deliberately unreachable destination. Record actual arrival, cancellation, ownership and interruption behavior. Position changes alone must not count as safe arrival. This can distinguish a route/controller problem from a missing surface.
3. **If named routes remain the supported API, build a reusable endpoint/connection abstraction.** Reuse verified routes or author destination routes through the supported FRT tooling. The planner can choose those automatically, with arrival events and scoped stop/release behavior. Do not assume a new FRT can be hot-reloaded on every click: mission/quest route loading is a separate documented restriction. This gives destination-oriented behavior without promising arbitrary runtime XYZ.
4. **For genuinely arbitrary goals, establish a Soldier2/Hostage2-specific native contract.** Follow existing command code/evidence to a valid destination operation, then test one controlled move on unchanged navigation before adopting it. Verify commandType, arguments, path-failure status, cancellation, urgency and CP/alert interactions. If no suitable Lua command exists, a narrow native adapter may be needed; this research has not shown one already installed or production-ready.
5. **Rebuild navigation only where needed.** For new floors, widened spaces or a new platform, author the actual walkable surface, preserve coordinate conventions/clearance and holes, generate a new NAV2 in copies, inspect its geometry/graphs, and validate package/block loading, neighbouring connections, collision and traversal actions. Start with one small area. A self-contained Cuba example does not prove multi-level Mother Base/platform interoperability.

Steps 1–4 primarily address controller/interface restrictions on already navigable space. Step 5 addresses changed world geometry. A navigation editor does not automatically solve animation, doors, ladders, streaming, actor-state restrictions or destination ownership.

## Revisions, local provenance and limits

Primary pages were explicitly checked with web browsing on 2026-11-03, and MGSV MCP search/fetch/repository-source were used before claims:

- MGSV wiki cached revision **`2326cdf753a6fcfefb1867dd66ed97a078d4d114`**; live Commands/Unsolved Problems pages were also browsed.
- OldBanana/Nav2 actual repository revision **`c97659afd9aaf5d9d33353fa9c3afa4f58e45497`**. Its README and template inventory were obtained through repository_source.
- BobDoleOwndU/Nav2Parser actual repository revision **`2ac92368292fbc17f4b88d8412dea3ffc2ea1943`**; actual CLI source inspected.
- FoxRE public documentation revision **`f14a8a1575671e483d66a613b9a8d2c2c42d3d72`**. Public docs are research claims, not locally installed private tools.
- Obj2Nav2 and OldBanana/Nav2Parser owner READMEs were browsed on their public `master` pages. **Exact current commit/release was not resolved**: API/source/release requests were inaccessible to the web tool, and Obj2Nav2 is not catalogued by repository_source. No version-specific compatibility beyond the retrieved author documentation is claimed.
- Canonical NpcSoldiers.lua SHA256 **`9ab96eadcc6a5e6c6addaadf177f89bd68e689103113134b201df7c4fc944b97`** (8,391 bytes).
- Canonical NpcCivilians.lua SHA256 **`f6cc50b91fa8927bfc245300d2b8530ddb5c11f70ded8c6492a3dbc6d2817229`** (10,730 bytes).
- Current status read from Development-Plan.md, first 2026-11-03 section, SHA256 **`fb461ff70c1168b82066dcab9fa3924d18845db569360efef76d85cf98c3ac4d`**, and `TASKS.json / MB-CQC-001.currentModStatusReview20261103`. It retains the foundation while walking-service/native repair remains unproved. Source history is not a new installed/runtime observation.

No local NAV2 import/export/round-trip, rebuilt-file load, path query, arbitrary-goal move, stairs/off-mesh test or native gameplay proof was produced here. No raw game/navigation/media bodies were read, no extraction/census was performed, and no game/runtime/config/source was modified. Models remain paused; Unity and downloader remain open. Root owns any later implementation, installation, native test and canonical continuity update.
