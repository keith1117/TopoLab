# Fixed P/17 y-midplane custody retry and ordered exposed-case result

**The fixed P/17 y-midplane custody retry closed indeterminate.** The caller dispatched 0 fresh uniform references and 0 candidates. The independent auditor completed 0 case decisions. Uniform remains the default.

## Ordered quality evidence

| Case | Reference dispatched | Candidate dispatched | First-attempt compliance / fresh uniform | Fallback | Independent decision or last observed step |
| --- | ---: | ---: | ---: | --- | --- |
| `55c1b3e6` | 0 | 0 | — | — | No row dispatched |
| `033f380c` | 0 | 0 | — | — | No row dispatched |
| `838e2ccc` | 0 | 0 | — | — | No row dispatched |

**Engineering stop during B1 verification.** The first missing-file control reached the original issuer checkout and reproduced A1's exit 1. Recovery added the missing files from the genuine `d30c33b1` checkout without overwriting existing files. All 137 registered source digests matched. In the positive preflight the custody code opened and compared the proposal, then called the historical certificate verifier. That verifier replayed an earlier public run associated with `259766db`. Its second fixed checkout, `/private/tmp/topolab-staged-input-20261121`, was also missing the proposal. The failing positive returned exit 1 with an empty stdout. Its last stderr line is reproduced below from `custody-preflight/positive.stderr`.

```text
FileNotFoundError: [Errno 2] No such file or directory: 'p17_m2_content_verified_custody_proposal.json'
```

Independent inspection found the same 8,804-byte Git blob (`49decfa10d1539daf156e2670f5d12dd4a050e16`) in both historical revisions. The reviewer opened the recovered issuer file and obtained SHA-256 `8fa602f3d86be03da0c336f7569a35a68ce31052517249e0bf32b35f098aa7e0`. Opening the same relative path in the earlier public working copy returned ENOENT. The registered wrong-digest software regression passed before publication. The on-site wrong-digest command was scheduled after the positive and had zero dispatches. The previous B1 certificate and A1 archive remain sealed.

An independently accepted reference-drift check was required before each candidate, with a relative tolerance of 1e-9. The fixed candidate's first-attempt limit was 1.001, with the original convergence window, volume tolerance and independent full-domain terminal solve. This exposed-case protocol does not establish complete end-to-end acceleration.

## Custody and public admission

The public applicability review recorded `REUSE_A1` and 0 new paired timings. The reviewer matched 89 frozen inputs, the original native returns, five single-thread settings, numerical dependencies and timing scope. The one original pair completed 40 p=3 updates per arm, taking 8.645950541 seconds full-domain and 5.670948416 seconds half-domain, including the extra full-domain terminal solve. The measured 34.4092% saving applies to that fixture.

| Custody preflight | Native exit | Peak RSS (bytes) |
| --- | ---: | ---: |
| missing | 1 | 54329344 |
| positive | 1 | 137773056 |
| wrong-binding | No dispatch after stop | — |

The protected repair merge was `e578c37e7f1f537843f1d349943c5c70bec74cc1`. [Implementation PR CI](https://github.com/keith1117/TopoLab/actions/runs/46755296407) · [Merge CI](https://github.com/keith1117/TopoLab/actions/runs/46762338371)

The experiment closed before a complete exact-merge scientific admission was filed.

[Repair and prior stop](p17_y_midplane_custody_repair.md) · [A1 terminal result](p17_y_midplane_result.md) · [A2 contract](../planning/p17_y_midplane_custody_retry_contract.json)

## Closed accounts and archive

| Account | Cap (s) | Charged (s) | Unused closed (s) |
| --- | ---: | ---: | ---: |
| Public validation | 240 | 126.850679 | 113.149321 |
| Three-case production | 600 | 0.000000 | 600.000000 |
| Independent case audits | 240 | 0.000000 | 240.000000 |
| Shared control and paired archive, FULL | 120 | 120.000000 | 0.000000 |

The new charge was 246.850679 seconds. Unused reservations of 953.149321 seconds were closed in their original accounts. The prior known floor was 466,943.843887. The cumulative known floor is 467,190.694566 charged seconds plus historical unpriced costs. The A2 reader lease ended `NONE`. The experiment made 0 formal B/C calls and opened zero new samples.

The primary and backup evidence folders are `p17-y-midplane-20261201-a2` and `p17-y-midplane-20261201-a2-backup`. Each contains 57 files including the final verification receipt. The following paths are relative to either copy.

| Original or signed control | SHA-256 |
| --- | --- |
| `contract.json` | `0ffd7e1ff988ceea689f63210e7512a20bc797c5d21e17c09292a7b192069c0f` |
| `custody-preflight/positive.stderr` | `88a25b9eefc426fbdc30b5ca3f3955c6d5ae7d3cde89044f4b362d90506f205e` |
| `public-applicability.json` | `0fd6225260ee3351c09258e96c1f59d2316eeff784582624408c315216e42d05` |
| `custody-preflight/missing.exit.json` | `353e24579df28f794b5ca2772c7c91336aa6863ad79a6874c5fa3f419193804f` |
| `custody-preflight/missing.stderr` | `1749b436249dd94544481f810fe6f50e50a443a5d62cfdb5f3bd862a0b431d1c` |
| `custody-preflight/positive.exit.json` | `f8caf8b660af4d90dce4ada4066279282bbfc01f1a3cc802059f6fa2e605d76e` |
| `custody-preflight/positive.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `pr-checks.json` | `50fa4ba021ab3428d4d7472c8caa3db0408e68cf1d47e4028fd19d3bf54dc99c` |
| `main-checks.json` | `b993d35749e45dd8c376815d6f51da9ea3cd8f68ddfbf78335743a1ee585ea52` |
| `independent-nested-stop.json` | `d45316c106d3525a48c19884fc19efc2f6b6a841de9b2b898de81072ff12eddb` |
| `independent-terminal-signoff.json` | `b5cabe2d646de115856459c86db8d173098e3400a828dd0b7e9f5ac80c634443` |
| `final-ledger.json` | `61dec96e9113d666088f32fe3c32568ea40d9ac2e9b10734f914b93d08402d0f` |
| `archive-index.json` | `7a0050031284b0a2bd6094c6954497d059c25ee4ba00690c17b8fa1d00515efb` |
| `archive-verified.json` | `65830e3c03463378e15932b63da68814aeb4acab04d7c3824470fdaec309d161` |
