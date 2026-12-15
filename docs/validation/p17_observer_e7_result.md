# Fixed P/17 · E7 stopped during repeated host admission

**The ordinary-user census passed its two controlled acceptance batches. Independent review stopped H on a missing birth in the outer RSS record.** One complete sequence missed the host conditions. A second sequence ended in a process error. The other two never ran. E7 issued no admission and measured no scientific outcome.

[中文主报告](p17_observer_e7_result.zh.md) · [Case and control tables](p17_observer_e7_appendix.zh.md) · [Frozen design](../planning/p17_observer_e7_protocol.md) · [Latest formal panel](p17_y_midplane_exposed18_e3_result.md)

## What changed after E6

In [E6](p17_admission_e6_result.md) the added observation tool failed before the first window. Its separate process-list command lacked a verifiable birth after a permission error. E7 removed that command. The collector checked the kernel and libproc inventories, candidate entry identities and the project register in process. It used the original ordinary user on the same native M2. The underlying cause of the E6 denial is still unknown.

The first test matrix was rejected before activation. The revision retained cooperative cancellation, one owner for reaping, per-launch records and independent outer checks. One implementation ran a probe and two consecutive batches in opposite orders. Across the latter two the parent established truth independently, 12 of 12 positives were found and none of four distractors was flagged. All initial and final empty checks passed. The intentional module exit was 17 with raw status 4,352. The unrelated process exited by signal 15 with raw status 15. All 12 internal commands across the three batches finished in under 125 ms. The largest combined RSS bound was 112,820,224 bytes. The nine development windows were excluded from H.

Review signed `PASS_T_TO_H` for registration only. The slower acceptance mean cycle was 4.050986428 seconds. With the 15 ms allowance this stayed below the 4.08-second planning value. The 240-window projection with reserves was 1,005.2 of 1,012 native seconds.

## Where H stopped

| Scheduled UTC on 2026-12-15 | Complete windows | Outcome | Platform seconds | Billed seconds |
| --- | ---: | --- | ---: | ---: |
| 09:10 | 240 | Exhausted, exit 75 | 976.958 | 996.958 |
| 09:35 | 42 | Interrupted, exit 1 | 181.355 | 201.355 |
| 10:20 and 10:45 | — | Never dispatched | — | 0 |

In the first sequence 26 of 237 rolling four-window groups passed the non-memory conditions. None passed memory. Every group had pageouts, 211 also missed idle, and 14 failed only on pageouts. All 60 disjoint groups failed. Windows 153–156 missed only by one pageout. They spanned 16.120287 seconds with at least 77.552257% idle, no swapouts and 2,266 swapins. The observed counts give no attribution to a particular application. E5 had already seen zero eligible groups in 885 rolling and 225 aligned groups on its exact revision. Admission required three qualified sequences in four positions, at least one in each block and two within 120 windows. No qualifying sequence was recorded.

In sequence two the collector recorded the suspended image, birth, resident size and successful wait of the last thermal helper. The independent supervisor encountered that helper at sample 1,302. Both process queries returned size zero with `ESRCH`. It had no matching earlier member. The marker lacked a birth and failed verification. Serialization of creation, snapshots and reaping leaves an interval in which the helper can exit naturally. The available clocks cannot identify an exact kernel transition.

All 44 helpers had raw status zero. The collector observed cancellation and exited 1 with raw status 256. The controller rejected the unmatched disappearance and the platform returned 1. The last native tree was empty. The subsequent group and child checks, complete combined peak, normal controller end and observation entry clock remain missing. No evidence establishes a 4 GiB overrun. Independent review allowed only closure on the actual receipts. The 42 windows and their 39 rolling groups are descriptive. They supply no admission decision.

The second native elapsed time is bounded above by 176,116,292,875 ns from boot to a monotonic reading after the platform return and synchronization. Even rounded up, this is below the complete 181,355 ms platform interval. The two launches add 20 seconds. No failed work was discounted. The independent decision was `STOP_H_PROCESS_TO_R`.

## Scientific boundary

The E3 complete method passed all 18 first attempts without fallback, including two in the engineering band. It missed small-grid mean and sum thresholds by 0.056171 and 0.053795 and trailed the physics heuristic by 0.017555 on mean normalized cost. Learning initialization separately saved 6.622967 seconds or 8.762282% over five same-half uniform starts. Only seed 43 passed the family test. Seed 29's two small-z quality failures remain. The frozen material-slack rule would affect only two large half-domain cases. It leaves every small case unchanged.

P did not recalibrate the old lower bounds or write costs. Q performed none of its 54 historical replays. There was no F preflight, B receipt, formal C or new scientific review. No B1, prediction field, new sample, full B4 or B5 was opened. No new acceleration claim follows. Uniform remains the default.

## Accounts and evidence

T cost 531.884 seconds and H cost 1,438.313 seconds, including separate 240-second archives. The known floor after H was 503,243.4117508311 seconds plus unpriced history. P, Q and F closed 29,580 seconds unactivated. The [Chinese account](p17_observer_e7_result.zh.md) distinguishes the R reporting cutoff from the later protected-release and fiscal supplement. Review retained every fatal exit, the partial administrative display, metadata changes and separate recovery records. Copies are on one host without offsite redundancy.

A future proposal should test an independent snapshot while each helper is still suspended. Persist and acknowledge that observation before release, outside the snapshot lock while waiting. Keep the regular sampling, cancellation, single reaping owner and strict disappearance test. Record the exit checks and end clocks even if acceptance fails. The planning slack permits about 28.216 ms per internal command on average if all other allowances hold. Host page activity remains an independent obstacle. This proposal authorizes no further call.
