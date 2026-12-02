# Fixed P/17 y-midplane reference-audit retry and exposed-case result

**The independent full-domain audit rejected the fixed P/17 y-midplane candidate on `55c1b3e6`. Its first-attempt compliance ratio was 1.002155096442052, above 1.001.** The controller dispatched 1 fresh uniform reference and 1 candidate. The independent reviewer accepted 1 reference and completed 1 case decision. Uniform remains the default.

A3's first uniform production completed. Its independent reviewer encountered a denied software read while loading `p17_m2_source_acquisition_independent.py`. A3 ended before the first candidate. A4 granted the reviewer read access to the three software dependencies imported by the frozen R5 checker. Its scientific reference review used the case problem, the freshly produced row, the case manifest and the matched R5 comparator. The new contract required a fresh uniform reference for every dispatched case. [A3 terminal evidence](p17_y_midplane_replay_chain_result.md) · [A4 contract](../planning/p17_y_midplane_reference_retry_contract.json)

## Ordered quality evidence

| Case | Reference exits, producer / reviewer | Relative drift against R5 | Candidate exits, producer / reviewer | Verified first-attempt ratio | Fallback | Last independent decision or observed step |
| --- | --- | ---: | --- | ---: | --- | --- |
| `55c1b3e6` | 0 / 0 | 0 | 0 / 2 | 1.002155096442052 | false | REJECT_FIRST_ATTEMPT_QUALITY |
| `033f380c` | — / — | — | — / — | — | — | No dispatch |
| `838e2ccc` | — / — | — | — / — | — | — | No dispatch |

Case `55c1b3e6` had independently recomputed reference compliance 0.030963692930112752 and registered R5 compliance 0.030963692930112752. The fresh uniform reference completed 128 updates and returned `PASS_INDEPENDENT_REFERENCE`. The y-midplane candidate reached its first physical stop at update 44. The independent full-domain audit measured candidate compliance 0.03103042267457923 and absolute volume error 5.191548746452668e-9. Each audit used 12 full-domain FEM evaluations.

The reference tolerance was 1e-9 relative to the registered R5 value. Candidate acceptance used its first attempt, the original convergence and volume criteria, an independent full-domain terminal solve, a compliance ratio at most 1.001 and zero fallback. The v2 end-to-end speed gate remains open.

## Published software, public controls and custody

The protected scientific merge was `a9d814ba1ef42eb1fa103fe6491aa14bf5d976e2`. [Implementation PR CI](https://github.com/keith1117/TopoLab/actions/runs/46948207488) · [Merge CI](https://github.com/keith1117/TopoLab/actions/runs/46956432972)

The public reference check used a fully dense, axially loaded unit cube. The positive arm used the registered analytical compliance of 1. The drift control changed that comparator to 1.00001. Both arms used the isolated scientific reference-review entry.

| Public role | Raw exit | Peak RSS (bytes) | Original decision | Relative drift |
| --- | ---: | ---: | --- | ---: |
| Uniform producer | 0 | 260849664 | TERMINAL_FOR_INDEPENDENT_REVIEW | — |
| Positive review | 0 | 276119552 | PASS_INDEPENDENT_REFERENCE | 0 |
| Drift review | 1 | 279642112 | INDETERMINATE_REFERENCE_DRIFT | 9.9999000010655003e-06 |

The independent public reference signature returned `PASS_PUBLIC_REFERENCE_PATH_INDEPENDENT`.

The applicability reviewer returned `PASS_PUBLIC_APPLICABILITY`. The full and half arms of the archived 40-step pair took 8.645950541 and 5.670948416 seconds. The 34.4092% saving applies to the public fixture. A4 repeated zero pairs.

| Custody control | Raw exit | Peak RSS (bytes) |
| --- | ---: | ---: |
| missing | 1 | 83935232 |
| wrong-digest | 1 | 83427328 |
| wrong-commit | 1 | 84770816 |
| positive | 0 | 208093184 |

The independently checked custody stdout had SHA-256 `f45fb8e6826557b98135254b375c82ae5db6b7b357ddf0b8283c5cce37ef9a3e`. It was bound to B1 plan `d26d69bb62ff1488e12a52f2872f07ce00eac92eb4bd30413b53925411d4f739`, restricted version `94e1ccdd7629cfbb697797da4235351c1fdefbcde8c40085dd0876ab3b6b23a7` and the singleton P/17 weight permission.

The independent release was `PASS_EXACT_MERGE_REAL_ENTRY` on `a9d814ba1ef42eb1fa103fe6491aa14bf5d976e2`.

The independent terminal review confirmed one weight delivery. The A4 reader lease ended `RELEASED`.
The recipient acknowledged digest `4473bedccc8cdacb5e9a4c61ff071125bf006f81fe6ba9b715d8926d7e0cef4e`.

The external caller recorded controller exit 2 and peak RSS 432,029,696 bytes.

## Closed accounts and archive

| Account | Cap (s) | Charged (s) | Unused closed (s) |
| --- | ---: | ---: | ---: |
| Public validation | 240 | 142.283142 | 97.716858 |
| Three-case production | 600 | 94.198602 | 505.801398 |
| Independent case audits | 240 | 33.594002 | 206.405998 |
| Shared control and paired archive, FULL | 120 | 120.000000 | 0.000000 |

The new charge was 390.075746 seconds. The unused 809.924254 seconds closed within the four accounts. The cumulative known floor rose from 467,603.857893 to 467,993.933640 charged seconds plus historical unpriced costs. A4 recorded 0 formal B/C calls and zero new sample opens.

At scientific closure the recorded labor was 7,741 engineering and 825 independent-review person-seconds. The publication supplement accounts for the subsequent review and filing.

The primary and backup evidence folders are `p17-y-midplane-20261202-a4` and `p17-y-midplane-20261202-a4-backup`. Each contained 180 files at terminal verification, including 175 indexed originals. The following paths are relative to either copy.

| Control or raw return | SHA-256 |
| --- | --- |
| `contract.json` | `1dafaab702d40b301fdb1fef68d0a0952c5861efd9721cd8edfbc716ff9b0bf8` |
| `final-ledger.json` | `fc803e0c3ba93f065faad1e0e3df7f0c579aae1f88b6ae1208755121a91d820b` |
| `independent-terminal-signoff.json` | `fd9d23456a72eaa6f8de05213c0815c5df7c38003d0c314249b0c86076f1357b` |
| `archive-verified.json` | `a700e7839e1efa4f5c79ae9b444601288c0d3446368152aafcf15826248087ef` |
| `archive-index.json` | `adfd6bd16093956c82cef591f6bd817d6af9e8134e0e36b614d6fb1ad40dea66` |
| `cases/case-1/produce-reference/exit.json` | `ae8601f1a2e77d17906b6f0162a41f8060f21cd8c62cf60ab848f827d067b70c` |
| `cases/case-1/produce-reference/stdout.json` | `ae4bd55c3b720db0d2f7006ca0e10bf83bd5b90e66d3c2acdca3329b397a9abc` |
| `cases/case-1/review-reference/exit.json` | `45899fe00c5994f0ee3cf12260a8fd50203a22c5b94359183b2c8f32d19e9a15` |
| `cases/case-1/review-reference/stdout.json` | `abd816736473c9b05aa15bbb8036c42b0d4d898ab06d8c8f6c00be870caa1f6a` |
| `cases/case-1/produce-candidate/exit.json` | `97618e9d62efb1e5fd2d67f5322f5b118e6e459fb4564f04cd8678ec506b6a60` |
| `cases/case-1/produce-candidate/stdout.json` | `e48cb3dc70d14f4dba30939751ccda7422bfbf2c641aa501d61385ec7189ddd8` |
| `cases/case-1/review-candidate/exit.json` | `8ee9c4c5bf85dfd6e46765636d8793822a2450b6b7fd04d81008be2f8d44134e` |
| `cases/case-1/review-candidate/stdout.json` | `d9a567ad295d7c645b3d8050796a1a9ca9d9f03cda9b6930d09b6df6fbda0e9b` |
| `cases/case-1/reference/row.json` | `946b4aaf51ae7f2fc6d18a079f551d5b17ba4f2e2c0ab216160836a4e4232a85` |
| `cases/case-1/decision.json` | `3d3788ed1c100a068e105b91a905eddd8b5ca5dd70d27ec5a9a6bcd6154ff3df` |
| `pr-checks.json` | `41c18b51bf72a84c3dd39c6a1f284a4a5a9bb733bdb87ac6ce510d18a9d46879` |
| `main-checks.json` | `1c9842428920bec0e5fd404e2ff4f46f90e7872074623ffe5e6622de30e8f2dc` |
| `engineering/reference-failure-census.json` | `439bd817b2143bc84e9dc83662c99fec7ace0a047eaa184a953e2886c53fac2f` |
| `public-reference/produce-reference/exit.json` | `b0b204dac98199e663a62af9817bba3518c9afcad7035fd624adc3efecc5621b` |
| `public-reference/produce-reference/stdout.json` | `5f847668db61e9b150dd702f90e5dc84ebba9919fe8c839d934c61694d7872d9` |
| `public-reference/positive/review-reference/exit.json` | `59773a1cde951127ef833f841102af8b8c35937e9481c4d723452befbb0401e5` |
| `public-reference/positive/review-reference/stdout.json` | `a758ea7973fd95d6d856b4c882031dee431706102a5dba72034b000bdd4218a8` |
| `public-reference/drift/review-reference/exit.json` | `e219337f7cc9f1b2952f6e27383a3f88bf0f3710c127784c9cb67000111ace17` |
| `public-reference/drift/review-reference/stdout.json` | `6919ff3f204a775d3ef57051ecdf11c88d32805d2818694e49072efe624ba5c8` |
| `public-reference-signoff.json` | `a15c31be9ae4aa5492f4cff42ccf63446cb685cc554b5b29efeabcaef3b9ba33` |
| `public-repair/reference-path.exit.json` | `f939e3a9b384599eb2ee1dc1ed71feccc960f5afa169f838746051370ef117fa` |
| `public-repair/reference-path.stdout` | `f937043a7137ed788ca3a46eb3d579f2ee7ba18741b3fc6579c7d2f89967b431` |
| `public-applicability.json` | `257850d1ea230dba59b19d2869627a50298a785d8229815bbc404d36781ed49e` |
| `custody-preflight/missing.exit.json` | `21ac4b75da0372e7b846a0347f3fcf0148550839d083a44e52f31dd3339cb28f` |
| `custody-preflight/missing.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `custody-preflight/wrong-digest.exit.json` | `dc9af6fd50321a98c43b50d89fcc3b79d896dd652380ebf54324e4456bbfe9c3` |
| `custody-preflight/wrong-digest.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `custody-preflight/wrong-commit.exit.json` | `5b187010cf0e21e0708cd62735ad26d3b3501c68090a6d055e5f03431aa83f01` |
| `custody-preflight/wrong-commit.stdout` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `custody-preflight/positive.exit.json` | `99436024ea8817c3bcab5c206a072d9bee1a6c4b8020bcf1ffd57b99a881cb84` |
| `custody-preflight/positive.stdout` | `f45fb8e6826557b98135254b375c82ae5db6b7b357ddf0b8283c5cce37ef9a3e` |
| `exact-merge-signoff.json` | `c2b4bf490f1ab73b6066103589792f7a151027c4a5dc755998242f5791216bbd` |
| `custody-preflight-signoff.json` | `30c1f9c7282e82d2740d32fe2cd46b1844aa0e17341dbd3c461e0b74f46ef89c` |
| `release.json` | `7a0b44aca6ed07fb456ca12d86d56786e1bcd372d3fb6ef3e1013a921a0130f0` |
| `caller/return.json` | `ebf84fb34d274a6cab575726fc8d8f57ef58b16911b5d8f998af1b71220eeab7` |
| `cases/terminal.json` | `44ef239a40890b8d4b751b07afb137e8e0fad7bdfe4fa88edf89b01078e92d2a` |
| `weight-read-release.json` | `631450ba87459fbfe763491751d97d1669161aa664381eac215479b92886c2f1` |
| `cases/weight-custody/exit.json` | `cc3d03f704e6addedeec43dd8909dc61458210aa38d412d6a43a75272f53b4bf` |
| `cases/weight-custody/stdout.json` | `706d4395b68aef06b9b1817fc6a5c7ec88057a0e3568154072b1b499215f33a6` |
| `cases/weight-receiver/exit.json` | `abe428ea581be5335e93093726a438c0f2346274e4a3f859be184b55161aaf5a` |
| `cases/weight-receiver/stdout.json` | `0c1bc72b6b89e942f549409c3fbb859b9041d7a903443faf1035e2e65a4fd753` |
| `weight-read-lease.json` | `5c9936f8a3d4dafd8165d969f1080d31df4b4cf79d72dc1750f50317fd746bee` |
| `personnel-close.json` | `c80f650a079985b8fb66ff3c21a7006e29173f0151067806fc92fd2f66ef4ec8` |
