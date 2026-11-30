# Command Platform development snapshot

This is the Immersive Mother Base work in progress as of November 30, 2026. Arsenal-pt directs the project and gameplay requirements. Original implementation and tooling have been developed with OpenAI Codex. Eligible original code uses the repository's GPL-3.0-only terms and existing credits.

## Current source

- `runtime/GameDir/mod` contains the 23 authored runtime and menu/launcher files from the latest Command 1 test build.
- `development` contains the CQC, animation, target-practice and facility builders, placement tools, controller changes and regression fixtures authored during this work. Earlier approaches and experiments retain their original filenames.
- `development/Current-Command1` contains the latest standing-partner orientation and return-walk controller, its exact movement patch, route-entrance builder and focused fixtures.
- [The planner source](../../companion/floor-planner-wip/README.md) contains the current combined planner and live-roster workspace implementation.
- [The full roadmap](ROADMAP.md) retains the requested v1.0 scope across all departments and construction variants.
- [The long-term roadmap](Long-Term-Roadmap.md) retains the earlier ideas, new post-v1.0 plans and version completion criteria.
- [The short WIP video](../../media/showcase/20261130-wip/wip-update.mp4) and [post text](../../media/showcase/20261130-wip/post.txt) show the November gameplay work.

The runtime depends on the existing local scene-resource build, registered walking routes and upstream Infinite Heaven/IHHook. The build scripts read separately owned local resources. Source motion paths and resource hashes are retained so a developer can trace the bindings. Obtain game content from your own installation and follow the builders' input checks. Development tools currently contain the tested workstation paths and private receipt requirements. They need corresponding local inputs and path configuration for another machine. Use [INSTALL.md](../../INSTALL.md) for the published alpha installer.

## Gameplay evidence and limits

On the recorded Command Platform 1 build, **standing strikes, arm checks, grounded counters and weapon-counter animations each completed four rounds and two full role cycles at both independent stations**. All four soldiers were released from each class. Playback uses the individual lead and receiving motions with matched end callbacks. The current standing-strike holds restore the receiver's decoded opening rotation, and the return logic observes the soldiers walking back before the next role.

The latest kick test stopped at its phase deadline. One station completed its first exchange and the other stopped during that exchange. **Repeated kick role cycles remain open.** Facing, foot contact, leaning and sliding require continued review of the complete native footage before v1.0 acceptance. Weapon-counter animation completion does not establish a transferred inventory weapon.

Daily schedules and enrollment of a genuine Command recruit have earlier native evidence. Gatherings, shower entry/exit and sick-call service still need end-to-end acceptance with the latest CQC and planner work. The independent practice-target builder, reset controller and offline fixtures are included. Ordinary soldier shooting, visible hits, four simultaneous lanes and character rotations remain on the roadmap.

## Source verification

`source-manifest.json` lists exact published file sizes and SHA-256 values. The summary in `gameplay-status.json` is derived from saved native terminal records for the source controller. Native results apply to that build and test location. The repository's normal core/companion suites and syntax checks are run for this publication. Development fixtures that require owned game inputs are retained for local use.

## Shared research references

- [MGSV Modding Wiki](https://github.com/mgsvmoddingwiki/mgsvmoddingwiki.github.io/tree/2326cdf753a6fcfefb1867dd66ed97a078d4d114)
- [FoxRE](https://github.com/WannabeCoderLuc/foxre-wiki/tree/f14a8a1575671e483d66a613b9a8d2c2c42d3d72)
- [Infinite Heaven reference revision](https://github.com/TinManTex/InfiniteHeaven/tree/b0bfab4c0cebc7b8945c4efa4481020bedaec696)

Compare their documented behavior with the owned game build and the recorded result for each controller and resource family.
