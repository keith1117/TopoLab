# Public initialization study for fixed P

**Independent review approved one initialization for E5-Q software preparation. Restricted replay, formal B/C and new samples remain unmeasured.**

## What changed

The [design](../planning/p17_runtime_e5_i_protocol.md) tests one new initialization rule, `p17.y-slack.v1`. The measured [E5-A runtime](p17_runtime_e5_a_result.md) remains fixed. A's central engineering estimates of 0.841490 and 0.841267 for the small grid and 0.816228 overall look promising against the repriced physics value of 0.875078. Independent review found that the learning margin across five matched half solves could disappear under observed solve drift. That finding activated this stage.

At the [E3 baseline](p17_y_midplane_exposed18_e3_result.md), two of five half-solves with fixed P/17 used 144 and 135 updates compared with 86 and 84 from matched uniform starts. The learned starts cost an extra 7.776 and 6.672 seconds on those two cases. Three other starts more than offset the losses, yielding a net 6.622967 seconds saved. The two expensive cases have less than two move limits of material above the density floor. The same two conditions took only 85 and 82 updates with seed 43, so reducing initial contrast could also cost that seed work.

On a problem admitted to the original half-domain path the version limits initial contrast only if the volume target exceeds the floor by strictly less than two OC moves. Use the same signed difference from uniform after the E3 projection, scaled by a positive coefficient that bounds its maximum absolute contribution at one quarter of an OC move. The input parameters determine the coefficient. The learned prediction, projection, filter, reflection and actual optimization remain necessary. The threshold itself leaves the field unchanged. No case identity, archived result, control time or other seed is available for dispatch. All three seeds use the same rule.

Based on E3 statistics this acts on two of 18 problems for each seed. Its effect on the relevant development trajectories requires a separate test. Its scope excludes the two small-grid quality losses of seed 29, `53c7cbca` and `d9431c14`. No quality repair or family acceptance follows from changing elapsed time.

## Public evidence before confirmation

1. Eleven synthetic fixtures covered 14,472 binary32 prediction words with bitwise agreement in the registered checks. A second public model and constant, asymmetric and boundary inputs supplied twelve additional signal and rejection checks.
2. The exploratory crossover reached its deadline after 15 of 18 intended rows. The sixteenth query started. Worker 006 received signal 9, with raw wait status 9 and child exit −9. An incomplete density artifact and missing output remained. Both the producer and outer call returned 1. All issued processes were accounted for. All 18 registered row fees and 14 launches remain charged.
3. The separately charged diagnostic check resolved the 15 committed records with 182 full-domain FEM evaluations. This does not complete the crossover. The timing anomaly coincided with memory pressure. The logs do not identify a unique cause. None of those rows earns credit in the confirmation.

The dated recovery supplement supersedes earlier text anticipating a complete two-order pilot and eight separate physical admissions. The first confirmation design called for 24 small-grid blocks, eight full large-grid blocks and eight half large-grid blocks. Within each block generate a new reference and execute Y, full uniform and the physics method. Include matched half uniform V on every eligible half case. A physical wave contains four logical groups of five blocks. The logical groups support a descriptive resampling analysis. The host admissions provide only two separate physical dispatches. The two kinds of replication must be distinguished.

## Interrupted first confirmation

The independent pre-dispatch approval covered 168 production records. All 84 records of wave one closed, with 46 launches, an aggregate RSS upper bound of 761,544,704 bytes and a platform return of 916.416 seconds. Wave two started 24 records and wrote 23. The full uniform process on the exact-threshold fixture stopped on its 75th observation. That inventory took 4.106564 seconds against the two-second limit. Its reported peak including the observer was 412,139,520 bytes. This documents a sampling timeout. The incomplete series provides no successful memory certificate.

The earliest retained trigger predates the missing packet and outer exception. The worker returned wait status 9, exit −9. The producer and the platform both exited 1. Two subsequent process inventories established no remaining tracked process. The 9.652 seconds from platform return to the final verified observation are charged in addition to the 535.633-second platform call and all 544 fixed seconds. The remaining 60 unissued records have no measurements. The 107 written records across both waves remain diagnostic. There is no eight-group bootstrap or complete-panel claim on this prefix.

The new guard, applied retrospectively only as a software check, would have flagged 7 of 84 and 17 of 24 observed starts, including the failed one. Immediately before that uniform call, one-minute load was 11.59 and the preceding half-uniform activity had added 282,464 swap-outs in about 41.3 seconds. A delayed start would change subsequent conditions. These readings cannot establish what the next measurement would have been.

## Which historical workloads can change

Only the historical audit summaries inform this table. It gives E3 first ratios and OC counts, followed by the unchanged formula evaluated on the physical metadata. These are six motivations for the study. None is an input key to the algorithm. A full-domain case such as 81172985 keeps its 135-update issue. The small y case a4c6c5ac used only 20 updates against uniform's 72 but saved little elapsed time. The two failing z cases took 18 updates each with seed 29. Their first ratios exceed the ceiling by about 0.7178 and 0.7114 percentage points. No case has been rerun here.

| E3 prefix | α | 17 R / OC | 29 R / OC | 43 R / OC | U OC | V OC |
| --- | --- | --- | --- | --- | --- | --- |
| 080d09f0 | 0.075221905 | 1.000074699 / 144 | 1.000249762 / 94 | 0.999776130 / 85 | 86 | 86 |
| 3ed877d1 | 0.075517293 | 0.999476460 / 135 | 0.999616581 / 98 | 0.999437521 / 82 | 84 | 84 |
| 53c7cbca | 1.000000000 | 1.000105635 / 43 | 1.009677811 / 18 | 1.000060113 / 44 | 80 | — |
| 81172985 | 1.000000000 | 0.998195721 / 135 | 0.998979666 / 97 | 0.999435711 / 78 | 88 | — |
| a4c6c5ac | 1.000000000 | 0.999962046 / 20 | 1.000177072 / 15 | 1.000114047 / 24 | 72 | — |
| d9431c14 | 1.000000000 | 1.000145034 / 38 | 1.009613822 / 18 | 1.000205374 / 37 | 80 | — |

## Controller and public production

After the sampling stop, each method acquired the same host check inside its own clock. The two-second observation limit, caller and worker exits, one-thread configuration and aggregate 4 GiB limit stayed fixed. The controller admits a worker only on the current physical predicate. The original D process handles inactive cases, U and V. The I process handles active Y. There is no resident inference service. The 40 earlier E5-A comparisons support only components unchanged since that study. A separate prospective independent decision approved these five physical fixtures and seven groups, covering the triggering conditions in both orders, a failed order at exact equality, the small grid and a full large grid.

The producer recorded five blind full references, 26 fresh queries and 19 cold-arm exits with status 0. Its elapsed time through closure was 600.931120 s against 640 s. The sum of the 31 application clocks including their fixed seconds was 625.905077 s. The maximum of the separate production and audit memory bounds was 919,142,400 bytes. The largest observed internal inventory interval among those arms was 0.086326 s. The adverse 684.797 and 790.838 s estimates based on interrupted measurements both exceeded the production window. Future completion cannot be guaranteed.

## Independent verification after the producer closed

ORD007 remains a process failure. Its independent reader hit the separate 126 s deadline after 23 of 31 comparisons. Raw wait 9, reader exit −9, parent and platform exit 1. The pre-audit original set of 266 files and the failed final set of 298 were sealed. The original 19 classes and 244 full-domain FEM checks stand. A second, prospective approval under the audit closeout provision covered only the unresolved h3 entries 23 through 30. ORD008 returned 0 with 49 additional full-domain FEM checks. It had no production or model access. No existing result or measured clock was replaced. The first and supplemental receipts jointly account for 31 comparisons, 23 distinct numerical classes and 293 full-domain evaluations. All eight repeated comparisons required the registered duplicate proof within a class. This public proof does not permit reusing a scientific verification.

## Seven paid comparisons on five problems

All times are seconds. Y is the fixed learning method, U full uniform, V matched half uniform and H physics. A 0 suffix subtracts only the added guard and selection cost from the control. The entire candidate charge remains. Across all 31 rows the checks took 35.199845587 s and selection took 0.000397120 s, included in the original clocks. An em dash indicates an inapplicable route. The pressure check triggered waits on H and one reference. Observed extra time in H cannot count toward any candidate benefit.

| Fixture | Order | Y | U | V | H | Y/U | Y/V | Y/H | Y/U0 | Y/V0 | Y/H0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h4 | V U Y H | 19.482651 | 29.158174 | 20.246158 | 27.487302 | 0.668171 | 0.962289 | 0.708787 | 0.668175 | 0.962305 | 0.708793 |
| s0 | Y U H | 2.501708 | 2.293620 | — | 1.640989 | 1.090725 | — | 1.524512 | 1.090812 | — | 1.524644 |
| h2 | V Y U H | 12.976699 | 38.008582 | 14.436385 | 39.409845 | 0.341415 | 0.898888 | 0.329276 | 0.341418 | 0.898899 | 0.709094 |
| h2 | U Y V H | 15.724410 | 18.050006 | 14.573309 | 19.766719 | 0.871158 | 1.078987 | 0.795499 | 0.871167 | 1.079003 | 0.795531 |
| l2 | U Y H | 31.953509 | 20.597057 | — | 37.157582 | 1.551363 | — | 0.859946 | 1.551381 | — | 1.273490 |
| h3 | U Y V H | 19.411956 | 30.752638 | 17.536998 | 22.382512 | 0.631229 | 1.106914 | 0.867282 | 0.631235 | 1.106961 | 0.867291 |
| h3 | V Y U H | 18.596500 | 26.252659 | 16.534868 | 22.550958 | 0.708366 | 1.124684 | 0.824643 | 0.708386 | 1.124722 | 0.824651 |

Production recorded 2,711 OC updates, 1,849 full-domain and 932 half-domain FEM operations. The work columns give OC updates and total FEM counts. The seven isolated model calls have separate checkpoint and prediction receipts. All 31 first ratios met 1.001 without fallback. R uses each problem's blind reference. The two active problems h2 and h3 have matched Y and V update counts in each order. This is a check on public numerical behavior only. The earlier h2 pilot gave R of 1.000005208 for D and 1.000000351 for I, with 82 updates in each. The h3 D pilot was interrupted. No paired numerical gain can be inferred for h3.

| Fixture | Order | Y work | U work | V work | H work | Y R | U R | V R | H R |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h4 | UY | 116/118 | 114/116 | 114/116 | 126/129 | 0.999993821 | 1.000000000 | 1.000000000 | 0.999991338 |
| s0 | YU | 43/45 | 43/45 | — | 62/65 | 1.000019114 | 1.000000000 | — | 1.000276033 |
| h2 | YU | 82/84 | 82/84 | 82/84 | 84/87 | 1.000000351 | 1.000000000 | 1.000000000 | 1.000036554 |
| h2 | UY | 82/84 | 82/84 | 82/84 | 84/87 | 1.000000351 | 1.000000000 | 1.000000000 | 1.000036554 |
| l2 | UY | 105/108 | 85/87 | — | 92/95 | 0.999754964 | 1.000000000 | — | 1.000110589 |
| h3 | UY | 91/93 | 91/93 | 91/93 | 95/98 | 0.999999062 | 1.000000000 | 1.000000000 | 1.000037325 |
| h3 | YU | 91/93 | 91/93 | 91/93 | 95/98 | 0.999999062 | 1.000000000 | 1.000000000 | 1.000037325 |

| Arm | N | R ≤ 1.001 | Band | First fail | Fallback | Worst R | Max volume error | Waits | Total guard s | Total selector s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ref | 5 | 5 | 0 | 0 | 0 | 1.000000000 | 0.000000008 | 2 | 2.017100 | 0.000002 |
| Y | 7 | 7 | 0 | 0 | 0 | 1.000019114 | 0.000000009 | 0 | 0.001416 | 0.000295 |
| U | 7 | 7 | 0 | 0 | 0 | 1.000000000 | 0.000000008 | 0 | 0.002046 | 0.000039 |
| V | 5 | 5 | 0 | 0 | 0 | 1.000000000 | 0.000000003 | 0 | 0.001985 | 0.000043 |
| H | 7 | 7 | 0 | 0 | 0 | 1.000276033 | 0.000000009 | 33 | 33.177298 | 0.000018 |

Start load across 31 activities ran from 2.95 to 7.93 over one minute. The largest observed swap-out increment in a row was 369,457. Preparation ranged from 0.004446 to 0.027954 s among cold arms. Active coefficients were 0.0740740741, 0.0800000000. Waiting counts, in original order, were h2 physics_heuristic × 21, l2 physics_heuristic × 12, h3 ref × 2. H always followed the cold queries. This order confounds pressure and method.

Three of the four active comparisons lost to the matched half uniform, by 3.628005 s in aggregate. The active mean was 1.052368 and the total ratio 1.057513. The active Y/V mean was 1.011786 in V Y U H order and 1.092951 in U Y V H order. Removing the new control overhead increases the aggregate loss to 3.629699 s. Against full uniform the physical path helped on active rows, but the single small and large full-grid queries had Y/U of 1.090725 and 1.551363. Giving no credit for control admission moves the seven-group mean against physics from 0.844278 to 0.957642 and reverses the large full-grid comparison. **With equal weight per physical problem, Y/H0 is 1.021042.** The 0.957642 group mean and 0.879235 pooled value give extra weight to repeated or long queries and reverse that comparison. The problem-weighted Y/U0 is 0.917294. Neither the synthetic learning result nor this order effect can establish a trained-seed timing margin.

## Raw clocks and sensitivity

These are arithmetic means in seconds. For isolated workers, pre covers admission, selection and staging to the supervisor start. Cold runs to ready. Weights and prediction, solving including polish and verification, and other work partition the interval to result-ready. Exit runs through wait4. Closure runs to the end of supervision. Write covers the rest through the charged boundary. For in-process reference and physics rows, the role time includes the pressure check and any wait. Write is the remaining time. Each charge adds one second. No extra credit for any subcomponent.

| Arm | Pre | Cold | Model | Solve | Other | In role | Exit | Closure | Write etc. | Charged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ref | — | — | — | — | — | 16.217847 | — | — | 0.066410 | 17.284257 |
| Y | 0.014637 | 1.000223 | 0.034041 | 14.584624 | 0.322476 | — | 0.069007 | 0.003978 | 0.206362 | 17.235348 |
| U | 0.014767 | 1.140090 | 0.000000 | 20.990960 | 0.198672 | — | 0.074351 | 0.004835 | 0.163859 | 23.587534 |
| V | 0.016564 | 0.985477 | 0.000000 | 14.248089 | 0.211265 | — | 0.048427 | 0.002364 | 0.153359 | 16.665544 |
| H | — | — | — | — | — | 23.266243 | — | — | 0.076029 | 24.342272 |

The following control repricing leaves Y intact. Each row gives the group mean, pooled ratio, mean giving each distinct problem equal weight, seconds saved and the number of pairs passing common first quality without fallback. Times include all failures. The two active orders have just two fixtures each. These comparisons carry no inference about trained weights or deployment speed.

| Subset | Control | Group mean | Pooled | Physical mean | Saved s | Comparable |
| --- | --- | --- | --- | --- | --- | --- |
| activated | H0 | 0.799142 | 0.803736 | 0.799142 | 16.289799 | 4 |
| activated | U0 | 0.638051 | 0.590024 | 0.638051 | 46.352847 | 4 |
| activated | V0 | 1.052396 | 1.057541 | 1.052396 | -3.629699 | 4 |
| active UY | H0 | 0.831411 | 0.833638 | 0.831411 | 7.011848 | 2 |
| active UY | U0 | 0.751201 | 0.719975 | 0.751201 | 13.665813 | 2 |
| active UY | V0 | 1.092982 | 1.094272 | 1.092982 | -3.027022 | 2 |
| active YU | H0 | 0.766872 | 0.772884 | 0.766872 | 9.277952 | 2 |
| active YU | U0 | 0.524902 | 0.491333 | 0.524902 | 32.687034 | 2 |
| active YU | V0 | 1.011811 | 1.019460 | 1.011811 | -0.602677 | 2 |
| inactive | H0 | 1.168976 | 0.994811 | 1.168976 | 0.281358 | 3 |
| inactive | U0 | 1.103456 | 1.036305 | 1.103456 | -1.889630 | 3 |
| inactive | V0 | 0.962305 | 0.962305 | 0.962305 | 0.763173 | 1 |
| seven | H0 | 0.957642 | 0.879235 | 1.021042 | 16.571157 | 7 |
| seven | U0 | 0.837511 | 0.730707 | 0.917294 | 44.463217 | 7 |
| seven | V0 | 1.034378 | 1.034401 | 1.022366 | -2.866526 | 5 |

| Fixture | Control | Mean | Pooled | Saved s |
| --- | --- | --- | --- | --- |
| h2 | H | 0.562387 | 0.485008 | 30.475455 |
| h2 | U | 0.606287 | 0.511984 | 27.357479 |
| h2 | V | 0.988938 | 0.989363 | 0.308585 |
| h3 | H | 0.845963 | 0.845883 | 6.925014 |
| h3 | U | 0.669798 | 0.666753 | 18.996841 |
| h3 | V | 1.115799 | 1.115538 | -3.936589 |
| h4 | H | 0.708787 | 0.708787 | 8.004651 |
| h4 | U | 0.668171 | 0.668171 | 9.675523 |
| h4 | V | 0.962289 | 0.962289 | 0.763507 |
| l2 | H | 0.859946 | 0.859946 | 5.204072 |
| l2 | U | 1.551363 | 1.551363 | -11.356452 |
| s0 | H | 1.524512 | 1.524512 | -0.860719 |
| s0 | U | 1.090725 | 1.090725 | -0.208089 |

The external tables retain 31 ordered production records. The representative is the first record of an exact numerical class. FEM is the number of full-domain recalculations charged to that record in the signed readback. All raw production and audit clocks, including failed attempts, remain in the two external copies.

Across seven cold Y queries the mean 34.041 ms model interval included 25.630 ms for weights and 8.412 ms for prediction. Opening the library took 1.348 ms within prediction. Projection accounted for 193.440 ms within other work. These components are nested and unavailable for a second deduction.

## Evidence and accounting

| Attempt | Booked rows | Launches booked | Platform s | Tail s | Fixed s | Total s | Platform exit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ORD001 | 11 | 1 | 10.940 | 0.000 | 21.000 | 31.940 | 0 |
| ORD002 | 18 | 14 | 526.780 | 0.000 | 158.000 | 684.780 | 1 |
| ORD003 | 12 | 1 | 15.990 | 0.000 | 22.000 | 37.990 | 0 |
| ORD004 | 15 | 1 | 56.810 | 0.000 | 25.000 | 81.810 | 0 |
| ORD005 | 84 | 46 | 916.416 | 0.000 | 544.000 | 1460.416 | 0 |
| ORD006 | 84 | 46 | 535.633 | 9.652 | 544.000 | 1089.285 | 1 |
| ORD007 | 62 | 22 | 741.180 | 0.000 | 282.000 | 1023.180 | 1 |
| ORD008 | 8 | 2 | 24.632 | 0.000 | 28.000 | 52.632 | 0 |

All reservations, phases and failed platform calls remain charged. Including 240 FULL for the two local copies, this stage charges 4702.033 of 4,800 seconds and closes 97.967 unused. The cumulative known floor rises to 500,295.3937508311 billed seconds plus unpriced history. Software testing has 89.90 recorded seconds and environment setup 1.98 s separately. Thirteen role, permission and simulated fallback checks are supplementary software evidence outside the ORD007 freeze. No real FEM fallback occurred in those checks or the 31 records. Some one-off formatting diagnostics lack an individual stopwatch. No I CI cost was activated. Stage labor closes separately in the terminal receipt. Two sets of file identities on one host do not establish off-site protection.

Confirmation design `76b81792f28a52daba966c4eb1b579eed76e2c5d2641298674f79d353fa9c2a6`. Read-only closeout `b6d735cdb6698d4cc0eb359c889b43f788940c7ce76e4ea46425edbbe103fe19`. Independent decision `9babf926b9af506d6f9b04f7fc80e859b6d6f936c5a2c0dd356e1a3bc068f095`. Ordered timing table `3e9fd6595a630d0cf46eb4afee1c45cb356056f2e842a7864445c202986e5e81`. Receipt ledger `de8fcd96ff4daf7009246e50bb15f3e17c47b2a1c3f37291d250c1c429f37952`.

The only eligible numerical identity is `0674cd898c772fc424d37e5ca221cf633d0356ce65fb6f692366a447ce76a864`. E5-Q still requires independent software review, a protected release, an exact-revision public check, a resource preflight and a separate read grant. The 54 historical fields and B1 weights were unopened in I. E3 remains the latest formal result. Uniform remains the default.
