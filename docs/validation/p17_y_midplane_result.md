# Fixed P/17 y-midplane three-case development result

**Indeterminate before the first reference.** The weight custodian exited 1 while verifying the historical B1 issuer. It attempted to open `docs/planning/p17_m2_content_verified_custody_proposal.json` in its pinned historical checkout. The open returned `FileNotFoundError`. The controller recorded the exception and exited 1, and its caller received the complete terminal record. Custody stopped before checkpoint transfer or lease acquisition. Uniform remains the default.

## Ordered exposed cases

| Case | Fresh uniform dispatched | Candidate dispatched | Independently verified first-attempt ratio |
| --- | ---: | ---: | --- |
| `55c1b3e6` | 0 | 0 | Unmeasured |
| `033f380c` | 0 | 0 | Unmeasured |
| `838e2ccc` | 0 | 0 | Unmeasured |

The cutoff was 1.001, with any fallback also sufficient for rejection. The experiment produced zero quality or fallback decisions. Both the custodian and the outer controller had a caller-observed peak RSS of 50,397,184 bytes. No process exceeded 4 GiB. Formal B/C calls and new-sample opens were both zero.

## Public gate and independent release

On native M2, one full/half pair from the same symmetric design completed 40 p=3 updates per arm. Full-grid time was 8.645950541 seconds and half-grid time was 5.670948416 seconds, including the extra full-grid terminal solve. The independent full-domain audit accepted all 41 paired states. The 34.4092% saving cleared the 30% public cutoff. Quality on exposed cases and complete end-to-end speed remain unmeasured for this candidate. [Public protocol and results](p17_y_midplane_public.md)

PR #278 and the protected merge `c3e6ca4c4b4112498107bf8ea558e94c9835bf8f` each passed all four CI jobs. The reviewer verified three expected refusals and three role-isolation probes on that merge. Those public probes exercised the reference, candidate and audit entries. The historical issuer checkout was first accessed during the subsequent custody command. [Implementation PR](https://github.com/keith1117/TopoLab/pull/278) · [PR CI](https://github.com/keith1117/TopoLab/actions/runs/46635710026) · [Main CI](https://github.com/keith1117/TopoLab/actions/runs/46642205596)

## Closed accounts

| Account | Cap (s) | Charged (s) | Unused closed (s) |
| --- | ---: | ---: | ---: |
| Public | 240 | 154.579730 | 85.420270 |
| Production | 600 | 10.264158 | 589.735842 |
| Independent case audit | 240 | 0.000000 | 240.000000 |
| Shared control and paired archive, FULL | 120 | 120.000000 | 0.000000 |
| **Total** | **1,200** | **284.843887** | **915.156113** |

The public charge includes 40.270613 seconds for the numerical pair and audit, 46.570878 for four software probes and 67.738238 for exact-merge admission. Production includes the 10-second custody dispatch fee and 0.264158 seconds of account wall time. The known cumulative floor is 466,943.843887 charged seconds plus historical unpriced costs. No new weight lease was acquired.

## Original returns and archive

The primary and backup directories are `p17-y-midplane-20261201-a1` and `p17-y-midplane-20261201-a1-backup` in the external evidence store. The two copies contain 143 files each, including the final verification receipt. Archive verification compared physical identity, length and SHA-256.

| Evidence relative to either copy | SHA-256 |
| --- | --- |
| `cases/weight-custody/stderr.txt` | `1e5d7c6b17a259192be48ab462a3d9eb65397272e4fbe144a9b922c7ac91f95b` |
| `cases/weight-custody/exit.json` | `8f424faffff214fca5ea057f85c24fd3a3715ddb9dade9fc0a0afd6b39735e3f` |
| `cases/terminal.json` and `caller/science.stdout` | `76526f7d851b1028255d278635aeabbb5caf5934fcaa468ca399828cfdfa0b87` |
| `independent-terminal-signoff.json` | `af37bb4611038f19e7c7598e9634d8c336539d0b314b1831c9af1621ef055329` |
| `archive-index.json` | `00cd321f3022ebf16d930e95a172e9936d056a351c366eb05d6f4ad9313971b1` |
| `final-ledger.json` | `54ad2518aa312f3f8702e74220a291d87f123b2edca7241ddd3a155a7b2a593b` |
