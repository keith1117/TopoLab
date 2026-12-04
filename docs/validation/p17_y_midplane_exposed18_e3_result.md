# Fixed P/17 y-midplane candidate on the 18 exposed cases

**The complete method failed the registered speed requirement. Learning initialization passed the separate same-half-domain comparison.** Independent review completed all 18 fresh references and 401 measured queries. The fixed seed met the 0.25% compliance limit on all 18 first attempts with zero fallback. The small grid missed both speed cutoffs, and the physics heuristic beat the candidate on the fixed-control mean. On the five eligible cases, the learned initialization saved 6.622967 s in total with the half-domain solver held fixed.

## First-attempt quality

The run used seed 17 for the sole primary candidate. Five cases satisfied the preregistered y-midplane symmetry condition before solving. The remaining 13 took full-domain P-keep/17. Each first-attempt compliance came from independent full-domain reanalysis and was divided by that case's fresh full-domain uniform reference. Every fixed-17 case met the volume, convergence and update requirements. Sixteen met the original ceiling of 1.001. Two fell in the engineering band through 1.0025. The worst increase was **0.2155096442052029%** on `55c1b3e6`. The second band case was `c84504f4`.

The table gives the ratios used for classification. The rightmost column is the independently timed full-domain uniform **query** used for speed. Times are displayed to six decimal places. All decisions use unrounded values.

| Case | Route | First compliance ratio | Terminal tier | Fallback | Candidate (s) | Timed full uniform query (s) |
| --- | --- | --- | --- | --- | --- | --- |
| 033f380c | full | 0.9998987727123478 | original | No | 22.835671 | 27.836844 |
| 080d09f0 | half | 1.0000746994156913 | original | No | 21.784945 | 19.410944 |
| 3ed877d1 | half | 0.9994764601167968 | original | No | 20.210976 | 18.922268 |
| 53c7cbca | full | 1.000105635206712 | original | No | 3.140964 | 3.552572 |
| 55c1b3e6 | half | 1.002155096442052 | engineering band | No | 8.527459 | 26.653484 |
| 81172985 | full | 0.9981957207442457 | original | No | 28.079288 | 19.432054 |
| 838e2ccc | full | 0.9997097134968337 | original | No | 20.583559 | 26.029154 |
| 999b36e8 | full | 0.9992798963907518 | original | No | 21.806500 | 26.813772 |
| a4c6c5ac | full | 0.9999620460378009 | original | No | 3.009073 | 3.144763 |
| a7c58bac | full | 0.9998201238962592 | original | No | 14.434090 | 16.876203 |
| aa6771f4 | full | 0.9994865363196889 | original | No | 15.836616 | 36.682106 |
| c38b3eb1 | full | 0.9997730296500741 | original | No | 16.512200 | 17.120149 |
| c84504f4 | full | 1.0015147604375607 | engineering band | No | 19.827743 | 28.549644 |
| d69efc62 | full | 0.9988052866492293 | original | No | 21.123577 | 19.653305 |
| d9431c14 | full | 1.0001450344530096 | original | No | 3.314770 | 3.225979 |
| d9dc3124 | half | 1.0009513148216649 | original | No | 8.865544 | 19.829926 |
| f3e84b1e | full | 0.9992761520176974 | original | No | 22.558738 | 25.872220 |
| fae8094b | half | 1.0002364616113955 | original | No | 9.573066 | 20.043189 |

## End-to-end speed of the complete method

Both timings cover the registered query from routing through durable row return, including applicable model loading and inference, projection, updates, terminal reanalysis, writeback and failure or fallback costs. Each candidate uses its own same-machine, same-case optimized full-domain uniform query as the timing denominator. The arithmetic mean gives each case equal weight. The ratio of sums divides the total candidate time by the total control time. The target, size and direction subsets overlap and are evaluated separately.

| Group | Cases | Mean of per-case ratios | Ratio of summed times | Frozen test | Verdict |
| --- | --- | --- | --- | --- | --- |
| all | 18 | 0.8369828850412444 | 0.7841676515551009 | descriptive | — |
| target | 13 | 0.8516116829708783 | 0.8326925014506718 | both ≤ 1.00 | PASS |
| large | 15 | 0.8131452216667607 | 0.7793545465477022 | both ≤ 0.90 | PASS |
| small | 3 | 0.9561712019136629 | 0.9537948899300901 | both ≤ 0.90 | FAIL |
| large-y | 14 | 0.8403894580692376 | 0.8200893463188489 | mean ≤ 1.00 | PASS |
| large-z | 1 | 0.4317259120320852 | 0.4317259120320852 | mean ≤ 1.00 | PASS |
| small-y | 1 | 0.9568519222415347 | 0.9568519222415347 | mean ≤ 1.00 | PASS |
| small-z | 2 | 0.9558308417497269 | 0.9523766452626844 | mean ≤ 1.00 | PASS |

The 13 targets and 15 large-grid cases passed both of their timing tests. The small-grid mean was 0.956171 and its ratio of sums was 0.953795 against a ceiling of 0.90. All four size-by-direction means passed. Across all 18 cases the candidate used 282.024780 s and full-domain uniform used 359.648577 s. This aggregate is descriptive.

The candidate also had to beat each fixed comparator's mean relative to the timed full uniform. Its mean of 0.836983 exceeded the physics heuristic's 0.819428. The other three controls had means of 0.989007 for C/17, 1.648115 for nearest neighbor and 0.975604 for uniform homotopy. The separate W/17 check passed on reliability. W/17 had a faster mean of 0.729498 and recorded three first-attempt failures under its own rule and one under the common rule. The fixed candidate recorded zero under both.

## Learning initialization with the solver held fixed

Each pair used the same half-domain solver, stopping rules, full-domain terminal reanalysis and cost accounting. Both arms passed the first-attempt quality gate with zero fallback in all five cases. A positive difference in the last column gives seconds saved by learning.

| Half-domain case | Learned quality ratio | Uniform-init quality ratio | Learned (s) | Uniform-init (s) | Uniform minus learned (s) |
| --- | --- | --- | --- | --- | --- |
| 080d09f0 | 1.0000746994156913 | 0.9999999999999398 | 21.784945 | 14.009167 | -7.775778 |
| 3ed877d1 | 0.9994764601167968 | 1.000000000000057 | 20.210976 | 13.539145 | -6.671831 |
| 55c1b3e6 | 1.002155096442052 | 1.0000000000001767 | 8.527459 | 18.677457 | +10.149998 |
| d9dc3124 | 1.0009513148216649 | 1.0000000000002338 | 8.865544 | 14.982425 | +6.116881 |
| fae8094b | 1.0002364616113955 | 1.0000000000000742 | 9.573066 | 14.376763 | +4.803697 |

The learned arm used 68.961991 s against 75.584958 s with uniform initialization. The mean of the five ratios was **0.9523989372680036** and the ratio of sums was **0.912377182314203**. Both met the strict threshold of less than one. Learning was faster in three of the five pairs and slower in two. Net savings were **6.622966958093457 s (8.762281768579705%)**. This finding applies to the five exposed, half-domain-eligible cases.

## Seeds and regression controls

Seeds 29 and 43 were prespecified regression checks. Seed 43 passed its gate. Seed 29 had two first-attempt failures. The family condition requiring two passing seeds including 17 failed. The seven preregistered preservation cells, 49 historical cells, matched plain/keep comparisons, fixed plain P/17 counterexample and the two old small-z negative failures were all retained. The complete-method failure leaves the route to fresh confirmation closed. Uniform remains the default. [A4](p17_y_midplane_reference_retry_result.md) · [A5](p17_y_midplane_band_result.md) · [R5](native_c_r5_result.md)

| Seed | Regression | Failures, original method rule | Failures, common rule | Engineering band | Fallbacks | Failed predicates |
| --- | --- | --- | --- | --- | --- | --- |
| 17 | FAIL | 0 | 0 | 2 | 0 | fixed_control_means, small_and_large_means |
| 29 | FAIL | 2 | 2 | 1 | 0 | all_failure_counts, fixed_control_means, scale_direction_means, small_and_large_means |
| 43 | PASS | 0 | 0 | 1 | 0 | — |

## Admission and historical fee repair

E2's independent checker exited 1. It dispatched zero formal roles and closed its ledger at 336,229 ms. E3 reopened both archived copies of the E2 caller clock, launch records and ledger. The exact-commit charge was 49,831 ms of wall time plus 13 launches at 10,000 ms, giving **179,831 ms**. Replaying E2's original binary64 expression also matched its saved `179.83100000000002` bit for bit (`0x1.67a978d4fdf3cp+7`). The new checker rejected ledger values of 179,830 and 179,832 ms. It accepted exactly 240,000 ms for one public stage and rejected 240,001 ms. The separate ceiling across both stages was 480,000 ms. [E2 terminal report](p17_y_midplane_exposed18_e2_public_review_stop.md) · [E3 execution contract](../planning/p17_y_midplane_exposed18_e3_execution.md)

The independent reviewer verified the original positive, oversized-output and permission-denial controls for each E2 stage against their registered software, environment and timing scope. The positive roles exited 0 with two synthetic references and five queries. The oversized-output fixture produced 4,325,376 observed stderr bytes and retained 4,194,304. The denial control preserved the restricted actor's EPERM and its exit 77, followed by the owning parent's raw signal and collection of the target. E3 reused these controls. Its new candidate and exact-commit entry points each returned exit 0 and billed 15,338 and 13,229 ms respectively.

The frozen software was squash-merged at `99c7b4428ebd6e8d80cc9b2227cd312fea5ead97`. The full native suite reported 4,664 passed and two platform-conditioned skips. The PR and its exact protected commit each passed quality, frontend, clean Linux smoke and native-software CI. [Software PR #291](https://github.com/keith1117/TopoLab/pull/291) · [PR CI](https://github.com/keith1117/TopoLab/actions/runs/47276886463) · [Protected-commit CI](https://github.com/keith1117/TopoLab/actions/runs/47281503398)

B ran once on the native Apple M2 after exact-commit public release. All three original exits for the run, verification and caller gate were 0. The caller received `PASS_PREFLIGHT_RSS_EXIT_EMPIRICAL` after 24,009 ms. The measured charge including launch was 34,009 ms, and B booked its FULL 180,000 ms reservation. The highest measured RSS including the fixture roles was 614,694,912 bytes against the 4 GiB limit. The signed B receipt bound the E3 contract, frozen B1 version and software commit before C's first reservation.

## Native roles, fees and custody

C used exactly one producer reservation and one independent numerical-audit reservation. Production and audit each returned exit 0. The registered caller acknowledged each reader's return, and both leases were released. The audit compared each planned branch, independent terminal, cost, timing denominator, memory record and original exit. The 4 GiB ceiling applied separately to each role.

| Role | Rows | Verified peak RSS (bytes) | Measured charge (ms) | Caller original SHA-256 |
| --- | --- | --- | --- | --- |
| producer | 419 | 618381312 | 7757161 | 01f09c272f3cef954acfd2a71efdc71f754b9786855b4ce9752659ca50f12f81 |
| auditor | 419 | 524566528 | 1803510 | 730fc49e6fc27dddb6f60d1115947a3b360cc52b4bdd3f654de1b979c177ba5c |

The role table gives measured charges. The ledger books the frozen FULL reservations. Shared control measured 62,647 ms, and the final return through verified dual archiving took 10,867 ms. The archive command returned exit 0 with `PASS_ARCHIVE`. Both external copies contain the 3,074 indexed run members and 875,023,300 bytes per copy, with distinct physical file identities.

| Account | Cap (s) | Charged (s) | Unused closed (s) |
| --- | --- | --- | --- |
| B_FULL | 180.000 | 180.000 | 0.000 |
| C_archive_FULL | 240.000 | 240.000 | 0.000 |
| C_independent_FULL | 3,600.000 | 3,600.000 | 0.000 |
| C_producer_FULL | 12,960.000 | 12,960.000 | 0.000 |
| C_shared_FULL | 240.000 | 240.000 | 0.000 |
| public_candidate_actual | 240.000 | 15.338 | 224.662 |
| public_exact_actual | 240.000 | 13.229 | 226.771 |

E3 billed **17,248.567 s** of 17,700 s and closed **451.433 s** unused. The known cumulative floor is **486,223.2177508311 s**, plus historical unpriced costs. New samples, full B4 and B5 stayed sealed.

## Original evidence

The external evidence roots are `TopoLab-data/p17-y-midplane-exposed18-20261204-e3` and its sibling ending in `-backup`. The archive retains whole caller returns, native exits and row-level costs. The contract binds the case order, the frozen B1 version, 18 references, the original 342 queries and the additional 59 queries. [Contract](../planning/p17_y_midplane_exposed18_e3_contract.json)

| File | SHA-256 |
| --- | --- |
| `contract.json` | `f46fc0113f4c6857d991599872569f57fff6e5b69f56f2d89d044fbdefb6c36b` |
| `public-exact-original.json` | `0c79b0778e9f7169aec36d77f7a46b23a515e2084879e3963ef11fbcb363c9fe` |
| `independent-public-exact.json` | `dbdc8145cd5fa2e38151c6da0fbc4a7cdda328a63ecf13901e96a411a009ac94` |
| `formal-B-verified.json` | `2c696f7982bb46482a5f51ce8cb663b6fb23872bb07db6f8ea231c833e5961b5` |
| `formal-independent-outcome.json` | `24096b4898b9c235c21ddc0d4302bdd43e840e2894a403b544e71f583a1ab8a0` |
| `formal-closed-ledger.json` | `e6d6abdd949278afa826996b7c322bca1f4b902cce20070a0b83e1cd088acdc3` |
| `formal-archive-complete.original.json` | `c6aeb8e77271acda8f50f3fa93c4b624c8513d43d24030b1d08d49d2679feb73` |
| `run-index.json` | `410dfc6b8b67b3b1b955e74c329f84e574dac13a6c19f99028e0c5a665dbd699` |
| `formal-control-index.json` | `ecd0e94d96d9a7d0a6c168f75b80a913d358573b41aa5644a34716740c2062fc` |
| `prepublication-index.json` | `e2ff7e04b50c3bb653758d606f98c3432f44ad8a5e6ab05454495d266da6be7a` |
| `terminal-review/verification-attempt-1.stdout` | `a7065441cf8e0c366e71316f8a7f4fa09426decfe17330cea972ed8d82cd8c22` |
| `terminal-review/independent-terminal-signoff.json` | `1306f7993d50ec2e7b9238cc5084b364bf1a67757c56c56e152e7c45efe2aa75` |

The independent terminal verifier returned exit 0 on its first invocation with empty stderr. It reopened the prepublication inventory of 3,257 members and 877,324,096 bytes per copy. Counting the two index files, it verified 6,516 distinct physical file identities, the original numerical and fee outcomes, and the two released reader leases.
