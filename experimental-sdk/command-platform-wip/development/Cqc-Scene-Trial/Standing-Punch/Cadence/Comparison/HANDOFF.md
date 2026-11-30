# Standing punch callback cadence — closed offline candidate

Only `NativeCqcTraining.lua` changes among the existing 21 Lua payloads. The physical final file is `candidate-r3/core/GameDir/mod/nlab/NativeCqcTraining.lua`, SHA-256 **8e6c775c7a4378c2ba42fbd4b003020743724422b085c24efd8c5c1aa3ca4d8b**. Its three additions wake the normal poll after accepted punch setup/full callbacks and drain expired zero-rest through the existing regular update. The kick fast path and original terminal lines retain their indentation. No callback dispatches a motion; the ordinary update retains household/muster ordering and all existing identity/readiness/lease/command/deadline checks.

The ten cases pass on both original scene.18 and final R3: normal; wrong/stale/cross-actor and immediate/delayed duplicate callbacks with a delayed actor; missing full callback; missing setup callback; on-time receipt processed after the deadline; walked off-mark recovery; foreign native ownership; foreign logical ownership; replaced staff; muster. Exact accepted end timestamps equal the first matching delivery, including duplicates and late processing. The replacement fixture preserves ordinary Core duty writes with their Lua stacks and separately rejects any CQC-origin write or falsely complete cleanup. Both fixture errors and failed authoring anchor are retained as history.

| Measured simulated timing | Scene.18 | R3 |
|---|---:|---:|
| Full callback → next real matched hold, all 12 internal actor handoffs | 1.35 s | 0.35 s |
| Hold callback → full action, all 16 actor entries | 0.30 s | 0.05 s |
| Last required full callback → cleanup | 0.35 s | 0.10 s |
| Four-round punch class | 47.50 s | 43.25 s |

The full JSON comparison includes every actual request, nominal end, first matching callback and next-request timestamp, plus class clocks and physical source hashes. The 4.25 s reduction leaves other class relative durations and 1200 s class spacing unchanged. The original four-actor punch barrier is preserved. No new independent-pair behavior, between-update fast path or relaxed guard is claimed.

Maintainable authored files: `Build-Punch-Cadence-r3.py`, `NativeCqcTraining-r3.diff`, `Run-Shift-Cqc.py`, `Exercise-Shift-Cqc.lua`, and `Measure-Punch-Cadence.py`. Reproduce in a fresh sibling copy, preserving this frozen packet: retain its pinned `baseline/core/GameDir/mod`, build R3, then run the driver on each baseline and candidate with explicit cases:

```text
normal punch_callbacks punch_missing_full punch_missing_hold punch_late_processing punch_walked_recovery punch_foreign_native punch_foreign_logical punch_replaced_staff punch_muster
```

Driver CLI: `python -B Run-Shift-Cqc.py --mod <mod> --out <fresh-json> --expected-controller-sha <pin> --cases <cases-above>`. The closed comparison reuses first-three `*-focus-r2.PRIVATE.json` reports and final-seven `*-focus-r4.PRIVATE.json` reports, with exact fixture revisions recorded separately. `Measure-Punch-Cadence.py` independently binds real terminal ends to delivered callback ledger entries. Normal source templates are the exact `imb-cqc-facing-20261118/Test-Cqc-Facing.lua` prefix and scene.17 `NativeCqcTraining.lua` profile, with Lua 5.1 from the authorized read-only workspace/python-libs path. All dependency paths and hashes appear in the closure; no new deployment targets.

This is actual Lua source exercised through a simulated engine, routes and clock (50 ms delivery steps; 250 ms ordinary update). It is not native timing, skeletal contact, blending, transform or visual continuity proof. Root owns independent acceptance, staging and native testing. No assets, archive, installed files, canonical documents or Git were changed here.
