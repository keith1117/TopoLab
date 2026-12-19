# Public editions and historical verification

Public edition 1 changes four pieces of conversation metadata. The paths,
JSON schemas, execution identities, authorization limits, decisions and
reported results are unchanged. The edition labels identify these editorial
changes only. They grant no permission to resume any work.

## Checking an earlier record

Each original below is identified by its Git revision and SHA-256 digest.
When checking a historical manifest, read the files from its recorded
revision. The edited copies have different digests. Keep the original digest
checks in place. A shallow clone may need additional history.

To verify a file without writing it to the working tree, set `revision`
to the recorded commit and `path` to the repository-relative path.
Compare the output with the original SHA-256 below.

```sh
git show "$revision:$path" | shasum -a 256
```

## Public edition 1

### M2 source stability export

[p17_m2_source_stability_export_protocol.json](planning/p17_m2_source_stability_export_protocol.json)

Paraphrased the delegation in `/owner_grant/custodian_delegation`.

- Original revision `6654ca228fe9d34174de1684facd138b10377f3b`
- Original SHA-256 `75aec4d48529ac7c2eec08d0ca21c1ca3fc1bde750454e2796450fc7c495f7bf`
- Public edition 1 SHA-256 `2c2f053d8fcc0bbc6ef6428a50c1c1eb97160a367bfacce295b7b78e6235adef`

### M2 source acquisition

[p17_m2_source_acquisition_execution_protocol.json](planning/p17_m2_source_acquisition_execution_protocol.json)

Withheld the thread ID in `/owner_approval_reference`.

- Original revision `e890cb792c02cf48c5558965040c731bd0c4d001`
- Original SHA-256 `a741defb22c33f39f571a1585a55e813132a2a3593648e00230b0093d2642763`
- Public edition 1 SHA-256 `789f30af3190ff4c574830090e0db30cb97d90a83039d9a43d4db2f7db6086f2`

### R1 delivery plan

[r1_v2_delivery_execution_plan.md](validation/r1_v2_delivery_execution_plan.md)

Withheld the previous chat ID in the handoff.

- Original revision `42a6fdae96229fba0d53df252c4da89c03ca2775`
- Original SHA-256 `50f8a5b19facd7a9c4a6b299f309b13f2711096bf02acc17324420a67510dea6`
- Public edition 1 SHA-256 `0c895fdca2f2ab6b34bc401249c01e772c0eb23dd9022ec73f5d9142ac96579a`

### B4.40 witness report

[b4_40_constructed_witness_limitations_real_representation.md](validation/b4_40_constructed_witness_limitations_real_representation.md)

Withheld the previous chat ID in the handoff.

- Original revision `b4a1ed231abafadcdea46876a15d25e47e607b30`
- Original SHA-256 `545bbabfab121475c0b7de27d1ff633c3be876728d4dad16cfa5c2886be983e4`
- Public edition 1 SHA-256 `f1a2815a963fa0278c9a81f3ec01e0b0c451dcdd7af70a06b484c0b0c3c29c6e`

## Source snapshots

For M2, the following publication revisions reproduce the source hashes
recorded in each manifest. The three later manifests bind the original
acquisition protocol. For B4, use each contract's `starting_main` for
the files in `source_inputs_at_starting_main_sha256`.

| M2 manifest | Revision for source verification |
| --- | --- |
| [p17_m2_source_acquisition_execution_protocol.json](planning/p17_m2_source_acquisition_execution_protocol.json) | `e890cb792c02cf48c5558965040c731bd0c4d001` |
| [p17_m2_funded_acquisition_protocol.json](planning/p17_m2_funded_acquisition_protocol.json) | `f36b74b4913c31728c7c8c6cbe1c8cb3df7d1369` |
| [p17_m2_funded_acquisition_remedy2_protocol.json](planning/p17_m2_funded_acquisition_remedy2_protocol.json) | `1f41011cbb17a3fee18ab0815ad414a5ddc754b5` |
| [p17_m2_new_source_acquisition_protocol.json](planning/p17_m2_new_source_acquisition_protocol.json) | `20640851ed2b5c86c19707f2f150cc37cab776f1` |
