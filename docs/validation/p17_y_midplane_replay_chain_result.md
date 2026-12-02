# Fixed P/17 y-midplane historical replay chain and ordered exposed-case result

**The custody replay passed. Candidate quality remains undetermined.** The caller delivered the single certified P/17 weight. The producer completed one fresh uniform reference for the first case. Its independent reviewer stopped on a software read-permission error before issuing a reference acceptance. Candidate dispatches and independent case decisions both totalled zero. Uniform remains the default.

## Ordered quality evidence

| Case | Reference dispatched | Candidate dispatched | First-attempt compliance / fresh uniform | Fallback | Independent decision or last observed step |
| --- | ---: | ---: | ---: | --- | --- |
| `55c1b3e6` | 1 | 0 | — | — | review-reference exit 1, case decision unavailable |
| `033f380c` | 0 | 0 | — | — | No row dispatched |
| `838e2ccc` | 0 | 0 | — | — | No row dispatched |

**Engineering stop.** The retained first error is quoted below. The relative evidence path is `cases/case-1/review-reference/stderr.txt`.

```text
PermissionError: [Errno 1] Operation not permitted: '/private/tmp/topolab-y-replay-dev-a3/scripts/p17_m2_source_acquisition_independent.py'
```

The R5 terminal checker attempted to load this helper inside the reference reviewer's restricted process. The native reviewer returned exit 1 (wait status 256), with peak RSS 273,678,336 bytes. The controller then reported an incomplete reference-review return and exited 1. The producer's original exit was 0. Its filed reference row records compliance 0.03096369293011275, 128 iterations and physical volume error 5.7976357048517e-9. The independent drift decision and candidate ratio remain unmeasured.

An independently accepted reference-drift check was required before each candidate, with a relative tolerance of 1e-9. The fixed candidate's first-attempt limit was 1.001, with the original convergence window, volume tolerance and independent full-domain terminal solve. The v2 end-to-end speed gate remains open.

## Custody and public admission

The B1 checkout matched all 137 registered files. The nested public replay registered 74 files in its plan and 305 in its software freeze, with 306 unique paths. All 306 were missing from its original checkout and were recovered from the authenticated Git commit without replacing an existing file. The independent inventory identified 78 paired external controls and six historical role returns. [Dependency and custody repair](p17_y_midplane_replay_chain_repair.md)

The exact-merge reviewer returned `PASS_PUBLIC_APPLICABILITY` and reused the original public pair. The full and half arms took 8.645950541 and 5.670948416 seconds. The 34.4092% saving applies to that fixture only. No new timing pair was run.

| Custody call | Raw exit | Peak RSS (bytes) |
| --- | ---: | ---: |
| missing | 1 | 84688896 |
| wrong-digest | 1 | 63586304 |
| wrong-commit | 1 | 63930368 |
| positive | 0 | 191774720 |

The independent reviewer bound the complete positive stdout `af94fc441152d31b7c7d529b30b0b407f42129a03e9cc67870fb7f55bc99bbff` to the B1 plan `d26d69bb62ff1488e12a52f2872f07ce00eac92eb4bd30413b53925411d4f739`, restricted version `94e1ccdd7629cfbb697797da4235351c1fdefbcde8c40085dd0876ab3b6b23a7` and single P/17 reader permission. The positive process returned 15,068 bytes on stdout and exited 0. The independent reviewer returned 11,473 bytes and exited 0. Both originals and their signed component records were filed before the case controller ran.

The protected repair merge was `fce2a315add4c0c25244c88cc9d72c3f8e507c55`. [Implementation PR CI](https://github.com/keith1117/TopoLab/actions/runs/46813095605) · [Merge CI](https://github.com/keith1117/TopoLab/actions/runs/46817963282)

The independent exact-merge signature returned `PASS_EXACT_MERGE_REAL_ENTRY`. The weight custodian and the receiver both exited 0. The single A3 reader lease closed after acknowledgement of the issued member's digest.

The external caller observed controller exit `1` and peak RSS 452853760 bytes.

[Repair and prior stop](p17_y_midplane_replay_chain_repair.md) · [A2 terminal result](p17_y_midplane_custody_retry_result.md) · [A3 contract](../planning/p17_y_midplane_replay_chain_contract.json)

## Closed accounts and archive

| Account | Cap (s) | Charged (s) | Unused closed (s) |
| --- | ---: | ---: | ---: |
| Public validation | 240 | 211.701290 | 28.298710 |
| Three-case production | 600 | 68.423525 | 531.576475 |
| Independent case audits | 240 | 13.038513 | 226.961487 |
| Shared control and paired archive, FULL | 120 | 120.000000 | 0.000000 |

The new charge was 413.163327 seconds. Unused reservations of 786.836673 seconds were closed in their original accounts. The public ledger includes conservative wall-time bounds for short control inspections, including four later-reported checks charged 42 seconds. At scientific closure the recorded personnel totals were 9,999 engineering seconds and 1,587 independent-review seconds. The publication supplement closes the remaining personnel account. The prior known floor was 467,190.694566. The cumulative known floor is 467,603.857893 charged seconds plus historical unpriced costs. The A3 reader lease ended `RELEASED`. The experiment made 0 formal B/C calls and opened zero new samples.

The primary and backup evidence folders are `p17-y-midplane-20261202-a3` and `p17-y-midplane-20261202-a3-backup`. Each contains 122 files including the final verification receipt. The following paths are relative to either copy.

| Original or signed control | SHA-256 |
| --- | --- |
| `cases/case-1/produce-reference/exit.json` | `a373770a53557a6d507d18f9a3b094992927ec396ba56fd063343fac69d185da` |
| `cases/case-1/reference/row.json` | `b2e89a5c3a331de5cb4c2ed1971c8a133ea0e607655aecce7bd62343eb0d7a9c` |
| `cases/case-1/review-reference/stdout.json` | `6cc7157f188b6520443d69ab4864423ebbf8a05477df8c50e9f583e4fa18f4b1` |
| `cases/weight-custody/exit.json` | `58f1362a05d6339b6075099b4eb8a72717ddeda17a062abe068b7bfd575c00d2` |
| `cases/weight-receiver/exit.json` | `8a78faa7ba953d8a9db3e542baf8566fd928aecf8b5f8ade7b3847b618be9fb3` |
| `weight-read-release.json` | `0882336ffdae63cd2845821d7c685ffa511fa825f0bcef832a5064a8bdbe104b` |
| `contract.json` | `5bd7a46a9b740a78e175f593f23820d46e230d592d053cc1e1211da57e0396ae` |
| `cases/case-1/review-reference/exit.json` | `494b3b8b339a9f5880e636ca1c6506dd18af95d1a16d7640104a33a70fe688b6` |
| `cases/case-1/review-reference/stderr.txt` | `3b9d5fa04bb4686273bd9ec844af2fd0fbd55af544f5f8dcb57e97b21cb5af64` |
| `engineering/as-found-source-census.json` | `78e818b4e109fbbf452a6748c13d4139733dfeca002e4961c41c910d190c79dd` |
| `engineering/inner-role-controls.json` | `1b8a54aac3db565164fc66c187878b0d24d8a8ca62f8e5b6d439afa32afb4e5e` |
| `engineering/custody-call-chain.json` | `833dece879c8ee920fc658f646502a81179a71edf5c62f678fc205f4de08090d` |
| `engineering/recovery-return.json` | `3c4c0105af5b29572943b114c4e53a94a50ecd81d153572d11a8b6be22682c9c` |
| `public-applicability.json` | `f5f2c1f1ec1b3844b23270f748febdda035d76e81201015ac7e725220f24d7cb` |
| `custody-preflight/missing.exit.json` | `6a11a15f55b86bcb947ea6d984e8633bc246c3a6b248cf5c3f550cbea920a500` |
| `custody-preflight/missing.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `custody-preflight/missing.stderr` | `0780f0f9bb68e4937b40c6cba2a0832a7539aef72dc25a992ac166e71535da61` |
| `custody-preflight/wrong-digest.exit.json` | `2ff28d27e68ebcaa042c61f6c193afad3fd88b8ec020c9e6c6cdade57f71eca0` |
| `custody-preflight/wrong-digest.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `custody-preflight/wrong-digest.stderr` | `10dc37411d155b40b245a0a64d767cd4eb16c9773e8c612fc74746868c003313` |
| `custody-preflight/wrong-commit.exit.json` | `444f81c32fd75ade27cd33b4034e598b4d0e1a99076b50c7cf5bddf522cec0f9` |
| `custody-preflight/wrong-commit.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `custody-preflight/wrong-commit.stderr` | `ab100a204478cd291d05296a9d9aeb241e272cff50b46eb70e22a12c360e4577` |
| `custody-preflight/positive.exit.json` | `f913f6ff34bf703c95530c8fbaa612a12e8d1afef841ff1b69f103dcd1086962` |
| `custody-preflight/positive.stdout` | `af94fc441152d31b7c7d529b30b0b407f42129a03e9cc67870fb7f55bc99bbff` |
| `custody-preflight/positive.stderr` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `public-repair/independent-sign.stdout` | `7d36a34738946f758cccdd5a60b3f306837dfb5b034e1a7e1bcc8e524fe328f2` |
| `public-repair/independent-sign.exit.json` | `9ef97d58967a4037a0ffcaaac1443786f1c86ce024c38d9bb4c2ffb5a178b9cb` |
| `custody-preflight-signoff.json` | `e39b49fb84c50152c40cfbb9ea6b05f89d80340e350649cf69dda9a4c1e66fb7` |
| `pr-checks.json` | `fa462e8574c89e501b545f8283158240fda55908feb3ae0856c70fcf36dcd352` |
| `main-checks.json` | `42ab818af2bc8fc95776c56e823607d408ef4871bf4809cc2e029331ca52e2c7` |
| `exact-merge-signoff.json` | `9f29aa46382e46049fbfcef31b95327379c9837270a7315ee623f90efc69a050` |
| `release.json` | `00bab2861214fbf9e470ce055e8a2115ef8b0691e0545c7f73844c7f8eca3db9` |
| `cases/terminal.json` | `aacfe4951eee0b5c324dbb8c941fe134503bdedd6179358f8d867853672a31b1` |
| `caller/return.json` | `f8a37a3ec242bf7feec97677dba9b048903f82fe8488fee903a3dce42bca6a50` |
| `independent-terminal-signoff.json` | `6d1f65f84256d69e74d52ce96d9a7e1d8eab52f3023066ba4b73e3b1a0c8faa5` |
| `final-ledger.json` | `23f887ae13c365186c4cf4781ba38d82ab3c9a949ef27833a291d46b0d6b630f` |
| `archive-index.json` | `bd931a9cb9fe9bb375661403787830177201490fd298de825771456a5c32f850` |
| `archive-verified.json` | `6719b9fe5438eb2d0c4242b7acd067e3bf75753de9456b00d29f3f32b5c1507e` |
