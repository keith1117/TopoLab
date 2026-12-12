# E5-A public runtime results for fixed P/17

**Independent decision to proceed to E5-I.** The isolated runtime changes did not establish all required learning margins. The separate initialization study is authorized.

The [earlier formal panel](p17_y_midplane_exposed18_e3_result.md) is still the scientific baseline for this decision. Read the [prospective design](../planning/p17_runtime_e5_a_protocol.md) and [E4 result](p17_y_midplane_cold_e4_result.md) for the comparison boundaries. All E5-A measurements used synthetic public parameters. The table below transfers measured engineering costs onto E3 work without claiming fresh quality, speed, trained-weight equivalence or product acceleration.

## Repricing the exposed workload

| Group | E3 mean / pooled | E5-A central | Full new model debit |
| --- | --- | --- | --- |
| target | 0.851612 / 0.832693 | 0.850974 / 0.832228 | 0.851903 / 0.833128 |
| small | 0.956171 / 0.953795 | 0.841490 / 0.841267 | 0.846986 / 0.846754 |
| large | 0.813145 / 0.779355 | 0.811176 / 0.776029 | 0.812054 / 0.776861 |
| all | 0.836983 / 0.784168 | 0.816228 / 0.777516 | 0.817876 / 0.778455 |
| small-y | 0.956852 / 0.956852 | 0.828172 / 0.828172 | 0.833898 / 0.833898 |
| small-z | 0.955831 / 0.952377 | 0.848148 / 0.847415 | 0.853530 / 0.852790 |
| large-y | 0.840389 / 0.820089 | 0.839346 / 0.818919 | 0.840253 / 0.819793 |
| large-z | 0.431726 / 0.431726 | 0.416784 / 0.416784 | 0.417268 / 0.417268 |
| Five learning pairs | 0.952399 / 0.912377 | 0.967912 / 0.922903 | 0.969437 / 0.924402 |

At the central estimate the small total has 0.459841 s of headroom to 0.90 after repricing uniform. The 18-case fixed-17 mean is 0.816228.

| Control | E3 mean | E5-A mean | Fixed 17 minus control |
| --- | --- | --- | --- |
| physics_heuristic | 0.819428 | 0.875078 | -0.058850 |
| nearest_neighbor | 1.648115 | 1.745349 | -0.929121 |
| C/17 | 0.989007 | 1.053100 | -0.236872 |
| uniform-homotopy | 0.975604 | 1.037926 | -0.221698 |
| W/17 | 0.729498 | 0.778862 | +0.037366 |

The original W/17 reliability option remains in effect. W/17 is faster at these prices. Neither common nor method-specific quality failures are removed. The complete 401-row fee table, original failure and retention counts, 49 historical cells, seven combinations and paired plain-P and P-keep checks are in the external analysis.

## Paired cold-process clocks

| Arm | Pre-launch | Cold | Model | Solve | Other | Exit | Close | Write | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| s C Y/17 | 0.101284 | 0.705824 | 0.249371 | 0.749218 | 0.036053 | 0.100338 | 0.001173 | 0.126840 | 3.070101 |
| s D Y/17 | 0.008112 | 0.707689 | 0.015634 | 0.758245 | 0.036027 | 0.029444 | 0.001142 | 0.043213 | 2.599505 |
| s C uniform | 0.092568 | 0.704553 | 0.000000 | 0.508769 | 0.028476 | 0.032060 | 0.001141 | 0.108700 | 2.476268 |
| s D uniform | 0.008594 | 0.719455 | 0.000000 | 0.507061 | 0.028248 | 0.030498 | 0.001165 | 0.020519 | 2.315540 |
| l C Y/17 | 0.102866 | 0.833516 | 0.287850 | 35.393337 | 0.258054 | 0.210027 | 0.003854 | 0.379635 | 38.469138 |
| l D Y/17 | 0.016430 | 0.856900 | 0.018426 | 32.859405 | 0.241490 | 0.046023 | 0.002919 | 0.271072 | 35.312666 |
| l C uniform | 0.118623 | 0.873784 | 0.000000 | 15.905597 | 0.183218 | 0.046125 | 0.002544 | 0.212559 | 18.342451 |
| l D uniform | 0.014123 | 0.881215 | 0.000000 | 19.004152 | 0.189740 | 0.058193 | 0.002815 | 0.120495 | 21.270733 |
| h C Y/17 | 0.110130 | 0.778697 | 0.287475 | 9.675132 | 0.182303 | 0.158465 | 0.002147 | 0.217791 | 12.412140 |
| h D Y/17 | 0.012833 | 0.964371 | 0.022838 | 10.149250 | 0.206875 | 0.047421 | 0.002402 | 0.147510 | 12.553501 |
| h C uniform | 0.098817 | 0.784867 | 0.000000 | 14.513878 | 0.175966 | 0.044929 | 0.002261 | 0.195475 | 16.816193 |
| h D uniform | 0.014724 | 0.814855 | 0.000000 | 14.140840 | 0.168432 | 0.039261 | 0.002290 | 0.106854 | 16.287256 |
| h C uniform-y-midplane | 0.094730 | 0.779535 | 0.000000 | 9.548035 | 0.177950 | 0.037221 | 0.001872 | 0.245960 | 11.885301 |
| h D uniform-y-midplane | 0.013112 | 0.807596 | 0.000000 | 9.533857 | 0.180128 | 0.035805 | 0.001959 | 0.139339 | 11.711796 |

Entries are means in seconds. The s, l and h routes are small, large full and large half. Each charged total includes one second for recording. After readiness, library opening is included once within model time. Its small-grid means are 0.223848 s for C and 0.001155 s for D. A shared fixed source list replaces repeated scans on both isolated arms. The in-role physics control kept its original call path. No imported module, weight or required cleanup was moved to an untimed process.

Across all 24 small pairs Y saved 0.470596 s and uniform 0.160728 s per pair. The resulting mean effective saving was 0.325940 s, range 0.025612–0.725601 s. The signed saving for in-role physics was -0.003314 s. The directly measured public ratios reflect untrained work. They are distinct from historical repricing.

Direct public D versus full uniform means and pooled ratios were 1.127553 / 1.122635 on small grids, 1.773779 / 1.660153 on large full, and 0.771173 / 0.770756 on large half. Mean effective savings versus C were +5.791926 s on large full and −0.617404 s on large half. The full-route median was +1.243821 s. Neither the large positive shifts from slow uniform runs nor the public model’s own update counts are transferred to the trained solver as speed improvements.

The three small exploratory pairs saved 0.473998, 0.389783 and 0.548850 effective seconds. The two exploratory large pairs recorded −30.734892 and −0.788702 s. They motivated adjacent crossing by method on fresh cases. The s2 integration checks recorded 0.264844 and 0.248115 s. All estimates below use only the separately approved confirmation.

## Sensitivity and adverse cases

| Scenario | Small mean upper | Small pooled upper | 43 small mean upper | 17 minus physics upper | Learning mean upper | Learning pooled upper | Joint draws meeting criteria |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sensitivity-central | 0.864848 | 0.864581 | 0.867605 | -0.053841 | 0.986830 | 0.941381 | 9997/10000 |
| sensitivity-model_upper | 0.870585 | 0.870318 | 0.873320 | -0.052109 | 0.988689 | 0.943249 | 9993/10000 |
| sensitivity-write_floor | 0.868332 | 0.867446 | 0.870948 | -0.042773 | 0.986948 | 0.942148 | 9997/10000 |
| sensitivity-write_delta | 0.868332 | 0.867446 | 0.870948 | -0.042773 | 0.986948 | 0.942148 | 9997/10000 |
| sensitivity-physics_observed | 0.864848 | 0.864581 | 0.867605 | -0.052713 | 0.986830 | 0.941381 | 9997/10000 |
| sensitivity-joint_pressure | 0.868332 | 0.867446 | 0.870948 | -0.041687 | 0.986948 | 0.942148 | 9997/10000 |
| sensitivity-control_guard | 0.870731 | 0.870459 | 0.873487 | -0.052093 | 0.989085 | 0.943523 | 9993/10000 |
| balanced-model_upper | 0.865219 | 0.864956 | 0.867993 | -0.052902 | 0.982734 | 0.937401 | 10000/10000 |
| clusters-model_upper | 0.856877 | 0.856626 | 0.859637 | -0.051726 | 0.982469 | 0.937401 | 432/432 |
| batch-model_upper | 0.871894 | 0.871622 | 0.874638 | -0.051583 | 0.988582 | 0.942981 | 9990/10000 |
| pressure-model_upper | 0.870474 | 0.870197 | 0.873258 | -0.052085 | 0.989376 | 0.944005 | 9983/10000 |
| solve-upper-model_upper | 0.872626 | 0.872355 | 0.875416 | -0.035389 | 1.076135 | 1.026287 | 4078/10000 |
| solve-both-model_upper | 0.873686 | 0.873437 | 0.876507 | -0.036339 | 1.083114 | 1.032868 | 3741/10000 |
| sensitivity-stacked_extreme | 0.914340 | 0.913992 | 0.917130 | -0.033255 | 0.996392 | 0.950753 | 6728/10000 |

These are upper endpoints of central 95% empirical sensitivity intervals. Frequencies refer only to the frozen synthetic observations. Each confirmation block remained in the analysis. All 40 blocks were observed at elevated pressure. No comparisons across pressure levels are available. The deliberately stacked scenario combines different one-sided extremes and has no sole veto. The crossed D-first and learned-first cell under full model cost yields 0.901425 / 0.901087 for 17 and a small mean of 0.904253 for 43. The separate version-order and method-order estimates are below their cutoffs. Timing variability persists despite identical per-pair operations.

The half-domain learned solve took 4.9004% longer in aggregate with D. D was slower in six of eight pairs. Both version orders show the increase. The last pair included 102,819 system swapins and 95,776 swapouts during the D learned arm. These are host counters. They do not prove a cause. The uniform half solve changed by -0.1485%.

Applying both adverse changes to the entire historical inner interval gives a point estimate of 1.010399 / 0.963237 with 2.600255 s net savings. At this uniform cost, the strict mean requires learned drift below 3.6180%, or equal additional savings above 0.144698 s per case. The upper sensitivity endpoints for both ratios exceed one. Stress results include the full observed slow cases. Whole-worker CPU is distinct from isolated solve CPU.

A separate explanatory check added the signed mean paired solve-time differences in seconds. This avoids scaling the historical compute clock and retains both accelerations and slowdowns. It gives learning means of 1.003003 under central pricing and 1.004529 under full model cost. The corresponding adverse endpoints are 1.065766 and 1.067479. This check was added after measurement and changes no gate. At the registered two-sided upper stress, restoring both learning conditions would require more than 1.144053 s of equal additional savings per case.

## Per-case costs and quality

| Case | E3 R for 17 | E3 first / total OC | E3 Y / U | E5-A Y seconds | E5-A U seconds | E5-A Y / U | E3 R for 29 | E3 R for 43 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `033f380c` | 0.999898773 | 77 / 97 | 0.820340 | 21.732089 | 25.989365 | 0.836192 | 1.000780245 | 1.000761911 |
| `080d09f0` | 1.000074699 | 144 / 144 | 1.122302 | 20.613496 | 18.300121 | 1.126413 | 1.000249762 | 0.999776130 |
| `3ed877d1` | 0.999476460 | 135 / 135 | 1.068105 | 19.516383 | 18.103585 | 1.078040 | 0.999616581 | 0.999437521 |
| `53c7cbca` | 1.000105635 | 43 / 43 | 0.884138 | 2.272454 | 2.751659 | 0.825849 | 1.009677811 | 1.000060113 |
| `55c1b3e6` | 1.002155096 | 44 / 44 | 0.319938 | 8.135437 | 25.855137 | 0.314655 | 1.001863549 | 1.001906976 |
| `81172985` | 0.998195721 | 135 / 135 | 1.444998 | 27.309640 | 18.865059 | 1.447631 | 0.998979666 | 0.999435711 |
| `838e2ccc` | 0.999709713 | 92 / 92 | 0.790789 | 19.895648 | 25.298361 | 0.786440 | 1.000793219 | 1.000541507 |
| `999b36e8` | 0.999279896 | 95 / 95 | 0.813257 | 20.593873 | 25.202063 | 0.817150 | 0.999437735 | 0.999855754 |
| `a4c6c5ac` | 0.999962046 | 20 / 20 | 0.956852 | 2.071536 | 2.501334 | 0.828172 | 1.000177072 | 1.000114047 |
| `a7c58bac` | 0.999820124 | 57 / 57 | 0.855292 | 13.618088 | 16.419817 | 0.829369 | 0.999564471 | 0.999622372 |
| `aa6771f4` | 0.999486536 | 66 / 66 | 0.431726 | 14.916782 | 35.790185 | 0.416784 | 0.985707830 | 1.000000626 |
| `c38b3eb1` | 0.999773030 | 70 / 70 | 0.964489 | 15.804138 | 16.380404 | 0.964820 | 0.999577970 | 0.999559775 |
| `c84504f4` | 1.001514760 | 90 / 90 | 0.694501 | 19.061831 | 27.698879 | 0.688181 | 1.000481139 | 1.000838614 |
| `d69efc62` | 0.998805287 | 92 / 92 | 1.074810 | 20.269234 | 18.619330 | 1.088612 | 0.999596725 | 0.999530610 |
| `d9431c14` | 1.000145034 | 38 / 38 | 1.027524 | 2.242595 | 2.576369 | 0.870448 | 1.009613822 | 1.000205374 |
| `d9dc3124` | 1.000951315 | 44 / 44 | 0.447079 | 8.123469 | 18.905340 | 0.429692 | 1.000642438 | 1.000700389 |
| `f3e84b1e` | 0.999276152 | 104 / 104 | 0.871929 | 21.846970 | 24.907339 | 0.877130 | 0.999393187 | 0.999584896 |
| `fae8094b` | 1.000236462 | 51 / 51 | 0.477622 | 8.971788 | 19.231106 | 0.466525 | 0.999926415 | 1.000270158 |

The first count is the archived first-update field. The total is the measured OC count, including continuation. On 033f380c, Y/17 used 77 first and 97 total updates, 100 full FEM operations and no fallback. The pricing model carries the complete compute clock for all 401 queries. No update count or terminal choice changes in this projection. Fixed 17 retains 16 original and two engineering-band first successes, worst R 1.002155096442052 and worst absolute volume error 9.72e-9. Seed 43 retains 17 original and one band success. Both pass their central regression checks. None of the 54 candidate rows used a fallback.

Seed 29 retains two small-z quality failures on `53c7cbca` and `d9431c14` after 18 updates each. Their excesses over 1.0025 are 0.717781 and 0.711382 percentage points. The historical large-z, small-z, scale and fixed-control failures remain recorded. Central repricing leaves a large-z mean of 1.028042 and the failure-count gate remains unmet. Changing load time cannot alter compliance.

## Half-domain attribution

| Case | E3 net learning seconds | Path contribution | Learning contribution | Full model with both solve changes |
| --- | --- | --- | --- | --- |
| `080d09f0` | -7.775778 | +5.388776 | -7.702150 | -8.641813 |
| `3ed877d1` | -6.671831 | +5.352208 | -6.765006 | -7.650669 |
| `55c1b3e6` | +10.149998 | +7.793845 | +9.925856 | +9.590018 |
| `d9dc3124` | +6.116881 | +5.305636 | +5.476236 | +5.147610 |
| `fae8094b` | +4.803697 | +5.734164 | +4.525154 | +4.155109 |

The central full-to-half path saves 29.574629 s. Holding the half solver fixed adds 5.460089 s or 7.709740% under unchanged numerical work. The two prior losing pairs remain losses. The first two learned starts used 144 and 135 updates versus 86 and 84 for half uniform. The three winning starts used 44, 44 and 51 versus 128, 89 and 91. These are existing audited E3 counts.

## Execution record

Scalar exponential evaluation differed in 77 of 5,832 float32 words. The revised vector sigmoid and CPU implementation matched 11,664 traced and 46,656 untraced output words. The seven-problem oracle matched 7,560 further words. The repeated in-process bridge test stopped with exit 1. All measured model workers are single-use. The archive serializer fault, guard on a repeated physics row, administrative voids and the first interrupted confirmation remain charged or recorded as applicable. No pilot or interrupted measurement supplies a confirmation outcome.

The first confirmation stopped on attempted row 32 after 31 writes. The first 16 samples identified a live worker. Sample 17 did not find it. The original monitor attempted cleanup and then collected a native status of zero. The producer and platform returned 1. Retain 567.569 s including 4.033 s for additional process checks. The repair requires joint birth, kernel exit event, raw wait4 and tree evidence. The ordinary, active cancellation and exit-window controls returned 0/0, 23/−9 and 0/0. A new s2 integration and an independent design review preceded a new 40-block confirmation.

The complete confirmation recorded 296 rows including 40 new references and zero reported public first failures or fallbacks. All 184 nested exits and eight outer returns were zero. Six direct terminal windows passed the additional checks. Peak conservative nested RSS was 926,777,344 bytes. System-counter instrumentation consumed 0.268190449 s inside the measured rows. The eight complete batches cost 4,706.359 s. The whole A phase charged 7,018.943 of 7,800 s including the 240 s evidence account. The known cumulative lower bound is 495,593.3607508311 s plus historical unpriced costs.

Independent analysis reproduced the paired selections, timing gaps and seven flags on 180,864 recorded draws across 20 series. Two first reader checks exited 1. One expected total OC in the first-update field, and one expected zero-valued counts to be materialized in a sparse counter. The corrected readers exited 0 on unchanged original data. All 80,000 supplemental rows record a zero flag for seed 29. Both earlier returns remain in the archive.

| External evidence | SHA-256 |
| --- | --- |
| `plans/confirmation-01.json` | `49e71e91f7f11bf116a6b61155611b18d3375d1ee79a8fa2b9084e3386ee1494` |
| `plans/confirmation-02.json` | `caa590987075c274cab64b60568b607897f185f0360477c831e493fd50dc5e59` |
| `review/confirm-02.json` | `3a1024880f9c6097f79fcdd2437da12eb80a8fdb1d47eaa99e14d925a4f40673` |
| `setup/confirmation-02-source.zip` | `9c926eb5b3078fbcc22c80910dca77a89a80af07990fac4b5651194adfcde9df` |
| `analysis/public-02/verification.json` | `80a3401b2abc1a34071a61dd33b1d467bd94ee8c409e7266c8a289ffdf872389` |
| `analysis/confirmed/queries.csv` | `3c7f00accd2629b952b77b8213eebca2c3495434526d844dcc229d245ef5e1f9` |
| `analysis/e3-operation-counts.csv` | `322291da3528bf2fb6d4556e1ec027eee8b0482b125bd1b35e7bebda28fe0b32` |
| `analysis/confirmed/analysis.json` | `e825a90839872dab3fdbb570b5c69596bfab50258bd5c0e2d6f5ebbe5bc6e674` |
| `analysis/solve-readback.json` | `4b474824576a5fd934214199c113b9ec0ee3c5ff1d61b39954f946cd8b2620af` |
| `analysis/charges-terminal.json` | `5272a3abd70169f8e975cbdc67e43b12dd876c113537702998bde5a71135651e` |
| `review/review-07-drift-result.json` | `3736ac8c3a5de3cd8f5fd8d3e1eafe6f89d87a893748355b4886e153715e22a5` |
| `review/outcome.json` | `b8eb2f270ff10184e8260a3af9fae46f14f2991d767abec08c3825b46652cdfc` |
