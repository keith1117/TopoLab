# Fixed P/17 y-midplane acceptance under the A5 engineering tolerance

**The fixed P/17 y-midplane candidate passed the amended A5 quality gate on all three exposed cases.** Both mirror cases met the original target. The historical first case used the engineering band. The worst observed compliance increase was 0.2155096442052029%.

The owner registered the 0.25% maximum total compliance increase after the A4 first-case outcome was known. A5 uses the unrounded independently recomputed candidate-to-uniform compliance ratio. Values through 1.001 meet the original target. Values above 1.001 through 1.0025 enter the engineering band. A ratio above 1.0025 or a verified fallback ends the sequence. The frozen weights, candidate paths, reference drift, volume, convergence, update limits and full-domain checks apply throughout. [A5 contract](../planning/p17_y_midplane_band_contract.json) · [A4 result](p17_y_midplane_reference_retry_result.md)

## Case decisions

| Case | Evidence | First-attempt ratio | Fallback | Classification | A5 reference exits, producer / reviewer | A5 candidate exits, producer / reviewer |
| --- | --- | ---: | --- | --- | --- | --- |
| `55c1b3e6` | A4 historical re-review | 1.002155096442052 | false | ENGINEERING_BAND | — / — | — / — |
| `033f380c` | A5 fresh measurement | 0.9998987727123478 | false | ORIGINAL_TARGET | 0 / 0 | 0 / 0 |
| `838e2ccc` | A5 fresh measurement | 0.9997097134968337 | false | ORIGINAL_TARGET | 0 / 0 | 0 / 0 |

The centered load in `55c1b3e6` selected the y-midplane half-domain solve. Both off-center mirror loads selected the frozen full-domain P-keep/17 path.

The independent A5 reviewer read the complete A4 matched pair for `55c1b3e6`. A4 recorded producer and reviewer exits 0 and 0 for the reference and 0 and 2 for the candidate. A4 retains its rejection at 1.001. A5 issued zero new solves for this case.

For `033f380c` the independent reviewer measured reference compliance 0.040470168079864886 and first-attempt candidate compliance 0.04046607139451933. Reference drift was 0.0.

For `838e2ccc` the independent reviewer measured reference compliance 0.04047016807985832 and first-attempt candidate compliance 0.04045842013628387. Reference drift was 0.0.

## Release and accounts

The real isolated audit process used the scientific classifier on the registered controls. Its original exit was 0.

| Public control | Unrounded ratio | Result |
| --- | ---: | --- |
| below_original | 1.0009999999999997 | ORIGINAL_TARGET |
| at_original | 1.001 | ORIGINAL_TARGET |
| above_original | 1.0010000000000001 | ENGINEERING_BAND |
| at_engineering | 1.0025 | ENGINEERING_BAND |
| above_engineering | 1.0025000000000002 | ABOVE_LIMIT |
| fallback | 1.0 | FALLBACK |
| volume_fallback | 1.0 | FALLBACK |
| inconsistent_fallback | — | INDETERMINATE |
| zero_reference | — | INDETERMINATE |

The independent historical review returned `PASS_HISTORICAL_PAIR_REVIEW`. This review charged 11.498386 seconds to the independent account.

The archived 40-step public fixture saved 34.4092%. A5 ran zero new timing pairs. The v2 same-quality end-to-end speed gate remains open.

The protected scientific merge was `3cadce4eea077a955f859828dd985a3457f0241d`. [PR CI](https://github.com/keith1117/TopoLab/actions/runs/47009417362) · [Exact merge CI](https://github.com/keith1117/TopoLab/actions/runs/47014662598)

The external case caller observed raw exit 0. The terminal evidence reviewer exited 0. The run used the frozen native Apple M2 configuration. The largest recorded peak RSS was 445,087,744 bytes, below the 4 GiB limit. A5 dispatched two fresh uniform solves and two candidates. Each reference passed independent drift review before its candidate started.

| Account | Cap (s) | Charged (s) | Unused closed (s) |
| --- | ---: | ---: | ---: |
| public | 240 | 152.279836 | 87.720164 |
| production | 600 | 176.755876 | 423.244124 |
| independent | 240 | 81.626400 | 158.373600 |
| shared_FULL | 120 | 120.000000 | 0.000000 |

The total charge was 530.662111 seconds. The remaining 669.337889 seconds closed within their original accounts. At scientific closure, the ledger recorded 7,480 engineering and 1,963 independent-review person-seconds. The publication supplement closes the remaining labor. The cumulative known floor is 468524.595751 seconds plus historical unpriced costs. The A5 reader lease ended `RELEASED`. Formal B/C launches and new sample opens both totalled zero.

Both archives `p17-y-midplane-20261203-a5` and `p17-y-midplane-20261203-a5-backup` contain 238 verified files each. The following originals identify the terminal evidence.

| Original | SHA-256 |
| --- | --- |
| `final-ledger.json` | `39b4effade26ea5896c15617250d7fc64030f5a267be479a9a04adfa1c73c13a` |
| `archive-verified.json` | `41c0ddddb1c1f25db5b92c13a203372edd3d753714a08fa5c0de3de6b8e6c9e8` |
| `independent-terminal-signoff.json` | `ca6fdb038f02fe5a28610bb3485153c13065b9ef34f46321242055d29276a676` |
| `contract.json` | `58b02d33635618baff518195081edd2d28450596b8a51b8e58d024ad35b7562d` |
| `release.json` | `b1b706a376568b6a4b31a133d5e1901cf857cd5d0241a35efbb4fd5080525887` |
| `public-applicability.json` | `47f461d0a4e5b342fa75aeb37102407d1a84418234ac16e58bece8550b62c2f2` |
| `quality-band-review.json` | `e15e5af5baa686dc77e9a9e98d703125ab9223d615cdc20ed4f2a9e225859deb` |
| `caller/return.json` | `dc85a06226734faf2af51c7d8caece9bc1e4f3b907f1681e34ede51c69a6e5f6` |
| `cases/terminal.json` | `bebad5a5b22370d308896e383286049ab788987f6a9c2b639c09056b55fef86a` |
| `history-review.json` | `e098b1c3895ef7a0f9b713028ec590a7a06d880e1cfc91b480a14092a4708564` |
| `cases/case-2/review-reference/stdout.json` | `a00ac8eebaa3e359084d95cabb444d6922e224b4fa693b7e62e19a0d23da416b` |
| `cases/case-2/produce-reference/exit.json` | `ecc2b5ea3a6b4a04f1d8f25a4ef2368a0ef9035249a72b41e3fb6731e31eb4bb` |
| `cases/case-2/review-reference/exit.json` | `1d231a72889f1d3169085186aab2ccc6029b92f839280de8ab941b5bfcea4c4a` |
| `cases/case-2/produce-candidate/exit.json` | `3cd4aa5f8102c96ee28317af9100599aacc7f4a9d3ce01e1c6fe15504f57020f` |
| `cases/case-2/review-candidate/exit.json` | `79b8b5c827d5cba0a6b4359f2e34cef370563d9246372130ec397b812ea27662` |
| `cases/case-2/review-candidate/stdout.json` | `f25f29d348377d2a1e527e908b76c4cddd297d8d80ab7e50e4e35522e6c48716` |
| `cases/case-3/review-reference/stdout.json` | `a65f8fff6e66872ff2c40e980bf810467d0fcddcd62687de552d1614fdd0ff05` |
| `cases/case-3/produce-reference/exit.json` | `9967abcecf1f895957278568a385f3c0a4dfb4636c79e85180140915faf1687c` |
| `cases/case-3/review-reference/exit.json` | `58ad06400e70dbb95826b0d32b51f78926fa172c7a5576c53b3668a36e60cb32` |
| `cases/case-3/produce-candidate/exit.json` | `c285ac0acaa02e818c191daaec4f595c93e1f590a8fcd57eb3eff9ab418337d5` |
| `cases/case-3/review-candidate/exit.json` | `9c0e7393fd4626145308147d618652e50fa51844c88ee817ad9de6c65fbe3089` |
| `cases/case-3/review-candidate/stdout.json` | `38118242e3a944eca4d6d3207c11368ec0d5dc74d55e0b1ba9666e940eedeae0` |
| `public-reference/quality-boundaries/stdout.json` | `00c0b3033beb28467f3c424c8c5dc72de5508dd115f3eb3a3d31f809e4b90c96` |
| `public-reference/quality-boundaries/exit.json` | `94ecfac999391dd65731683fdf9058583b0098355a677ba972f14f0bccdff019` |
| `pr-checks.json` | `f4d71a1fefd58f0718bc3d02eb1d40926d2886b93cd3ec2071f51ffc07c2ccb2` |
| `main-checks.json` | `d73c7fea0efb574df46498225142e1dbd6532a2f8b3efa783528ced29f86a392` |
| `terminal-review/terminal.exit.json` | `3166cbaabeb08c5e11ebe0c9b62813233c4d8823e3834227696e4ed8bfa26ad8` |
| `independent-budget/history-review.return.json` | `9ae598d3ad7e55c8d10c2981dfe812de15b09ce48b1c98377f152bd54207cf9d` |
| `custody-preflight-signoff.json` | `2dc500290b74072fa31b2e457e31e28420e7b2e62b700311650e336e605bd0aa` |
| `exact-merge-signoff.json` | `963ec4aaee2ce2e3d9c614a2b165945fa30902851eb5a83aa5bbcfc66847abc8` |
| `archive-index.json` | `f843393c0983b3f508dc1dbf607aa883c77421735e75c6c7692ce03059cd5994` |
