# Fixed P/17 development replay stopped before historical access

**Independent review closed E5-Q at host readiness.** The public candidate completed its three pairs. The protected build passed the software checks and obtained permission for public calibration. It never reached workload dispatch. The proposed initialization therefore has no measured historical quality or speed result. The E5-F panel remains unmeasured. Uniform remains the default.

## Why the exact check did not start

The [protocol](../planning/p17_runtime_e5_q_protocol.md) requires four consecutive four-second windows on the same native M2. Each must show at least 72% CPU idle, stable permitted memory pressure, acceptable one- and five-minute loads, no thermal warning and no competing registered job. Across the four windows, pageouts and swapouts must both be zero and swapins at most 3,000. No group crosses a series boundary. The groups overlap, so they are not independent replications.

| Series | Exit | Windows | Basic pass | Four-window groups | All four basic | Memory pass | Eligible |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 001 | 75 | 180 | 67 | 177 | 20 | 0 | 0 |
| 002 | 75 | 180 | 46 | 177 | 7 | 3 | 0 |
| 003 | 75 | 180 | 63 | 177 | 18 | 3 | 0 |
| 004 | 75 | 180 | 37 | 177 | 24 | 0 | 0 |
| 005 | 75 | 180 | 45 | 177 | 8 | 2 | 0 |
| Total |  | 900 | 258 | 885 | 77 | 8 | 0 |

All 5 administrative checks returned 75. The observation intervals sum to 3,604.987988 s before intent. They count toward continuous engineering time. There was no exact-build workload exit to report.

Of 885 groups, 874 had pageouts, 393 had swapouts, 251 exceeded the swapin limit, 805 missed the idle requirement and 132 exceeded a load limit. Several conditions can fail together. Pageouts alone excluded 53 groups. The smallest such miss was one pageout. Among the 8 groups that met the memory conditions, the best minimum CPU idle fraction was 71.1329%. None of the last 20 individual windows passed the basic checks. No threshold changed. The evidence does not identify a responsible process or establish a 4 GiB violation.

The Q engineering account includes continuous attendance from 06:02:27 UTC and 1,335.001110 s of parallel engineering. Its 25,200 s ceiling fixes the end at 12:40:11.998890 UTC on December 12. The remaining four platform intervals could require 3,116 s before adding administrative work. A prospective schedule allowed 720 s for two reviews, 150 s of administration, three further 60 s readiness allowances and the original 3,000 s closing reserve. That put the last supported exact intent near 10:40:46 UTC. Allowing 300 s for administration moves it to 10:38:16. These are planning estimates. Another 180 windows would take at least 720 s if all were needed. No evidence supported relying on the following three roles qualifying in 60 s each. The two observed local test durations plus the PR and main workflow durations imply 5,540 to 6,063 s for those three sequential steps alone.

## What remains unmeasured

The [software study](p17_runtime_e5_q_software.md) and public receipts establish the protected build and candidate checks. The exact check ran 0 of 3 planned pairs. The separate resource check ran 0 of 1. No historical read grant was issued. Q production and numerical review completed 0 of 54 each. There is no six-pair calibration or Q deployment forecast. Both 10,000-draw Q designs are unmeasured on real replay work. Synthetic software tests carry no scientific credit.

Formal E5-F B, its empirical receipt, 18 new references, 401 new timed queries, 419 audits, the five same-half contrasts and the 29/43 regressions are all unmeasured. No B1 read, training, new case, full B4 or B5 occurred. There is no basis for a product acceleration claim or a fresh-sample confirmation.

## Protected software and calibration evidence

[PR #293](https://github.com/keith1117/TopoLab/pull/293) used reviewed head `b1f7b0e29fb44dfdddc0b227327aa6207bee5a12` and merged at `a84276e6e7914177a61ddfa3bc94140e5902baac`. Both trees were `b2bc1f5c860471467734f8a9ccc9d8888e41c4da`. Quality, frontend, clean-linux-smoke and i1-native-software succeeded on the [PR](https://github.com/keith1117/TopoLab/actions/runs/48951868942) and the [exact protected revision](https://github.com/keith1117/TopoLab/actions/runs/48955397201). Both local regression sequences included locked sync, Ruff, mypy, the entire pytest population and the whitespace check. The second returned 4,903 passing tests and one platform skip. The two independent code reviews covered specification and repository standards. Each review initially reported three issues, including an overlapping calibration defect. Re-review found no remaining repository blockers and retained five maintainability suggestions. The external timeout reporting issue was fixed and tested before the public freeze.

The public candidate and exact revision used separate clean builds of the same 516 files. The 49 signed controls, installed dependency versions, native library and numerical identity matched. Each public measurement worker had an isolated interpreter on native Apple M2 arm64, Python 3.12.10, five single-thread settings, cold inputs, read restrictions, full exit accounting and a 4 GiB process-tree limit. The model path used only public synthetic weights. The replay path received only the corresponding synthetic prediction. It cannot supply a deployment query time.

The first 180-window host check for the candidate returned 75 before intent. Its next series met admission on window 29. All three candidate pairs agreed on raw predictions, numerical packet identity, updates and FEM counts. The independent terminal review completed 36 FEM solves. There were no fallbacks. The observed peak was 563,986,432 bytes. All eight child waits and the platform exit were zero.

| Fixture | Order | First R | OC | Full / half FEM | Full model s | Replay s |
| --- | --- | --- | --- | --- | --- | --- |
| s0 | YR | 1.000019114 | 43 | 45 / 0 | 2.396111 | 2.084511 |
| h2 | RY | 1.000000351 | 82 | 1 / 83 | 12.272415 | 12.260285 |
| h4 | YR | 0.999993821 | 116 | 1 / 117 | 15.969205 | 16.020364 |

Y runs the complete model. R is the separate development replay. Each time includes one second for recording. For s0 the complete path spent 0.008665 s in preparation, 0.779575 s in cold launch, 0.000272 s in input, 0.076809 s in the model, 0.006720 s in projection, 0.449818 s in the solve and verification, 0.029257 s in emission and other work, 0.031527 s in exit, 0.001155 s in supervision and 0.012313 s in final writing. All clocks are retained to source precision. A single pair per fixture cannot estimate within-fixture variance.

## Where the time went

The [E3 formal result](p17_y_midplane_exposed18_e3_result.md) sets the comparison. Cold time was higher than uniform by 0.167166, 0.275279 and 0.418718 s on the three small cases. Those clocks stop at worker readiness, before model loading. They cannot assign an exact number of seconds to individual imports. Removing only the three differences would yield small-grid ratios of 0.868042 and 0.867013. The overall mean would still be 0.822295 against 0.819428 for physics. At unchanged denominators, each small case would need to save more than about 56.748 additional milliseconds.

[E4](p17_y_midplane_cold_e4_result.md) showed that even the sign of the public cold gap changes with order. Deferring unrelated imports in R1 left both small ratios above 0.90. R2 used a direct CPU bridge and removed unused imports on the controls. This left a 0.179304 s pooled gap, including the changed denominators. Only 2,931 of 10,000 paired draws met the joint requirements.

[E5-A](p17_runtime_e5_a_result.md) reduced learned-arm library loading from 0.223848 to 0.001155 s and exit from 0.100338 to 0.029444 s in the small public pairs. Both processes got the shared preparation and write changes. The candidate saved 0.470596 s and uniform saved 0.160728 s. The effective mean saving toward the 0.90 threshold was 0.325940 s. These 24 public pairs used synthetic weights. Their actual ratios were 1.127553 and 1.122635. The estimates below instead keep E3 numerical work. Each uses its own same-case uniform denominator.

| Comparison | Target mean / pooled | Large mean / pooled | Small mean / pooled | All mean | Physics mean |
| --- | --- | --- | --- | --- | --- |
| E3 formal | 0.851612 / 0.832693 | 0.813145 / 0.779355 | 0.956171 / 0.953795 | 0.836983 | 0.819428 |
| E4 R1 estimate | 0.851612 / 0.832693 | 0.813145 / 0.779355 | 0.911319 / 0.910965 | 0.829508 | 0.781734 |
| E4 R2 estimate | 0.867081 / 0.849376 | 0.828446 / 0.794901 | 0.923353 / 0.922005 | 0.844264 | 0.863578 |
| E5-A central estimate | 0.850974 / 0.832228 | 0.811176 / 0.776029 | 0.841490 / 0.841267 | 0.816228 | 0.875078 |

In the E5-A central scenario, 9,997 of 10,000 block resamples supported all conditions. When the new version and the learned arm both ran first, the full model cost scenario reached 0.901425 for 17 and 0.904253 for 43 on small grids. The study also observed slower learned solves in six of eight half-domain blocks. Under the measured two-sided drift, the five learning ratios were 1.010399 and 0.963237, with adverse endpoints of 1.083114 and 1.032868. The mean must be strictly below one. With equal reductions the stressed point requires over 0.144698 s per pair and the adverse endpoint over 1.144053 s. The independent review declined a direct formal launch.

## The initial state and the unresolved numerical question

[E5-I](p17_runtime_e5_i_result.md) froze one physical rule. On eligible y-symmetric problems with less than two move limits of material above the density floor, it contracts the projected deviation from uniform to at most one quarter of a move limit. Other cases keep the E5-A worker. The same rule applies to all seeds. It targets the excess work on `080d09f0` and `3ed877d1`. P/17 took 144 and 135 updates there in E3. Uniform on the same half solver took 86 and 84. P/43 took just 85 and 82. A change that benefits 17 could cost 43.

All 31 public confirmation records met the original ratio threshold without fallback. Independent review finished the interrupted check using the eight outstanding originals, for 293 independent full-domain FEM solves overall. On the four active synthetic pairs, P/17 and half-domain uniform both took 82 or 91 updates. P/17 lost three pairs and took 3.628005 s longer overall. Its mean and pooled ratios were 1.052368 and 1.057513. A direct comparison of old and new initializations on the completed h2 pilot reduced R from 1.000005208 to 1.000000351 with 82 updates on each side. The h3 pilot did not complete.

E3 remains the formal decision on this exposed population.

- **Complete method.** Fixed P/17 passed 18 first attempts with 16 at the original target and two in the engineering band. The worst R was 1.002155096442052 and the largest volume error was 9.719207216818404e-9. No fallback occurred. The small mean exceeded 0.90 by 0.056171. The pooled miss was 0.053795, or 0.533824 s. The 18-case mean exceeded physics by 0.017555.
- **Learning contribution.** On the five matched cases, full uniform minus half uniform saved 29.274854 s. The learned start saved another 6.622967 s, or 8.762282%, winning three cases. The two learning ratios were 0.952399 and 0.912377.
- **Family.** Only 43 passed. Seed 29 failed quality at `53c7cbca` and `d9431c14` with R of 1.009677811 and 1.009613822. The new physical rule leaves those small z cases untouched. Its large-z, small-z and small means were 1.058916, 1.092312 and 1.035428. Its overall 0.897723 missed physics. Faster startup does not repair the compliance failures. The required pair must include 17.

The external comparison retains all 401 rows across seven scenarios, all three seed groups, each control under both quality rules and all five half-domain pairs. Isolated clocks exist for 77 E3 rows. Separate full and half FEM counts exist for 59. Other rows retain the available aggregate counts. No missing breakdown is assigned a zero.

## Accounts and evidence

The candidate check cost 81.913 platform seconds including all polls, 90 s for nine launches, 12 s for six production and six audit records, and no unresolved tail. Add the two-copy FULL 240. No readiness wait changed a query price. All unused balances close within their own accounts.

| Account | Authorized s | Charged s | Unused s |
| --- | --- | --- | --- |
| E5-A | 7,800 | 7,018.943 | 781.057 |
| E5-I | 4,800 | 4,702.033 | 97.967 |
| E5-Q | 4,800 | 423.913 | 4,376.087 |
| E5-F, inactive | 18,300 | 0 | 18,300 |
| E5 total | 35,700 | 12,144.889 | 23,555.111 |

Unused Q balances were 116.087 s for the candidate and 300 s for the exact check. The resource, production, audit and shared accounts remained inactive at 180, 2,400, 1,080 and 300 s. E4 had previously charged 2,351.200 s above the E3 known floor of 486,223.2177508311 s. The cumulative known floor is now **500,719.3067508311 billed seconds** plus unpriced historical costs. E4 retains the missing worker exit and the two reservation shortfalls. All E5-A and E5-I failed, interrupted and unlaunched work remains recorded.

The Q software publication used 6,053 measured CI job seconds, including parallel jobs. A skipped job on the feature branch had an inverted one-second raw interval. Its time is unavailable. Both required Linux smoke checks ran and passed. The evidence retains the original metadata checker exit 1, three intermediate CI snapshots initially missing from the backup and a reporting omission of 46.454783209 software seconds. The three files were copied and verified byte for byte. The revised closure reconciles staff times with the separate primary software log. No experimental charge changed.

At 2026-12-12T10:41:56.956733+00:00 the Q ledger contained 18104.957843 engineering seconds, 2646.148657 independent person-seconds and 4250.051651795 separate software seconds. This snapshot precedes publication of this report and terminal review. Their final times belong to the external closing ledger.

The two evidence roots are the owner-local p17-runtime-20261212-e5/Q directory and the Q directory under its sibling ending in -backup. They reside on one machine. Raw clocks, identities, failed checks, handoffs and independent decisions stay outside Git. The final local evidence must pass independent archive review and a separate two-copy readback.

| Evidence | SHA-256 |
| --- | --- |
| Authorization | `76ebcd7f0b90ce964d7a7e7c22c122af628d2ea949dfbbd81ef294d50252274b` |
| Q contract | `e6845e06d76a1eec0e655405c7e4ec0c53af3ef3a48ccb132a82706f341777f1` |
| Numerical core | `0674cd898c772fc424d37e5ca221cf633d0356ce65fb6f692366a447ce76a864` |
| Native library | `0b4447a355201c024d428b4d687632976375a89664ea9d7e5e485029d6f18c35` |
| Candidate settlement | `2a9f76a1ac0c2c4b7554916eda793637694b862f27fd9ad972be9c36b1587c4a` |
| Candidate calibration | `b835aa5fc982a9c7b47798aa1ac090dd9dbbdbaf3bd61c792da3960d425a6fac` |
| Protected release verification | `fb17f2ce3d0217670a79e75524bdb0533c30478012094ca64ce81ef3b2b32ac5` |
| Exact binding | `46e8520523dfecea9cfb2ae857f8d96ea11e1a9ab5f4895fea966a4ce9333f5c` |
| Exact public permit | `6ab559b935c6fbd70aef13a29c5c4d279cd2f97c75610825c9adf92bbff84060` |
| Independent feasibility | `ebb371f8cfc38aa62cc53eab74de9ef40da7f9b330f044e7d39bc0b59618c543` |
| Host summary | `03dcf4c93f088944a789f4d35ad512b349d7d02ce7cdf476f556a77113c969f5` |
| Independent host review | `715533b028b1a90bca9cd700d2ff10f96162c29949a3460338bba3d7ffcafda7` |
| Cancellation before intent | `e24b740b876000fa70064cf935c54e1aeadc22c4e65150376c198698d8372cc3` |
| Independent decision | `9ebbd3d16a65b908d84a9352e46424e5205fd753c963d90994fbe0af72d998e4` |
| Historical comparison manifest | `b0c1a17c08956a3570baab9c8d9b630b9c09ac874be5d774616454971e23dd00` |

## Next decision

Any new study would require separate authorization. First measure the availability of quiet periods on the native M2 before reserving a scientific run. Apply the unchanged four-window rule at several scheduled starts and preserve every rejected series. Reserve time for role admission and publication from observed durations. Only with sufficient capacity should a future study test this frozen rule across the exposed panel. The main numerical question is whether it removes the 109 excess P/17 updates on the two active cases without losing the P/43 advantage or the five-case gain. No change to the primary seed, physical solver or quality criteria follows from this stop.
