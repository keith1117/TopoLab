"""Public audit of registered synthetic arms and negative receipt/metric controls."""

import json
import math
import time
from copy import deepcopy
from pathlib import Path

import p17_exposed18_independent as audit
import p17_exposed18_metrics as metrics
import p17_m2_scientific_independent as r5

require = metrics.require


def _refused(call):
    try:
        call()
    except (KeyError, ValueError) as exc:
        return {"rejected": True, "exception": type(exc).__name__, "reason": str(exc)}
    raise AssertionError("public invalid record was accepted")


def public_matrix():
    """Use the production audit functions on public numbers; no scientific inputs or FEM."""
    contract = json.loads(
        (r5.REPO / "docs/planning/p17_y_midplane_exposed18_e2_contract.json").read_bytes()
    )
    proposal = json.loads(
        (r5.REPO / "docs/planning/p17_m2_native_homotopy_proposal.json").read_bytes()
    )
    table = contract["panel_rows"]
    metadata = {}
    for c in contract["case_definitions"]:
        p = c["problem"]
        scale = tuple(p["mesh"]["element_counts"])
        directions = p["loads"][0]["direction"]
        half = any(r["case_id"] == c["case_id"] and r["expected_route"] == "half" for r in table)
        metadata[c["case_id"]] = {
            "scale": scale,
            "direction": directions,
            "volume": p["optimization"]["volume_fraction"],
            "half": half,
        }
    historical = contract["historical_accepted_P_units"]
    results = {}
    boundaries = [
        (1.001, "original"),
        (math.nextafter(1.001, math.inf), "engineering_band"),
        (1.0025, "engineering_band"),
        (math.nextafter(1.0025, math.inf), "failed"),
    ]
    for value, predicted in boundaries:
        actual = metrics.physical_quality(value, 1.0, True, 0.005)
        require(actual == (value, predicted), "unrounded binary64 boundary")
    rows = []
    negatives = set(proposal["acceptance"]["negative_control_case_ids"])
    for row in table:
        if row["kind"] != "query":
            continue
        i, m = row["case_id"], row["method"]
        fallback = (m == "plain-P/17" and i.startswith("tlcase-v1-55c1b3e6")) or (
            i in negatives and m in ("plain-P/29", "H/29")
        )
        sec = (
            100.0
            if m == "uniform"
            else (70.0 if m.startswith("Y/") else (80.0 if m == "uniform-y-midplane" else 110.0))
        )
        rows.append(
            {
                "case_id": i,
                "method": m,
                "physical_tier": "original" if not fallback else "engineering_band",
                "terminal_compliance": 1.0 if not fallback else 1.002,
                "first_ratio": 1.0 if not fallback else 1.002,
                "charged_seconds": sec,
                "fallback_occurred": fallback,
                "fallback_seconds": 1.0 if fallback else 0.0,
                "fallback_origin": "legacy_reference_gate" if fallback else "none",
                "attempt_accepted": not fallback,
                "common_accepted": True,
            }
        )

    def evaluate(data):
        return metrics.assess_panel(proposal, metadata, data, historical)

    for fixed, gain in ((True, True), (True, False), (False, True), (False, False)):
        scenario = deepcopy(rows)
        for r in scenario:
            if not gain and r["method"] == "uniform-y-midplane":
                r["charged_seconds"] = 70.0
            if not fixed and r["method"] == "Y/17" and not metadata[r["case_id"]]["half"]:
                r["charged_seconds"] = 200.0
        decision = evaluate(scenario)
        require(
            (decision["complete_method_passed"], decision["learned_half_gain_passed"])
            == (fixed, gain),
            "independent two-way gate outcomes differ",
        )
        results[f"full{int(fixed)}_learned{int(gain)}"] = {"full": fixed, "learned": gain}
    ratios = metrics.paired(
        {
            (1, "y"): {"charged_seconds": 1.2},
            (1, "u"): {"charged_seconds": 1.0},
            (2, "y"): {"charged_seconds": 85.0},
            (2, "u"): {"charged_seconds": 100.0},
        },
        [1, 2],
        "y",
        "u",
    )
    require(ratios["mean_ratio"] > 1 > ratios["sum_ratio"], "means are not independent")
    expected = dict(case_id="public", kind="query", method="uniform", ordinal=19)
    desc = dict(
        case_id="public",
        phase="query",
        method="uniform",
        ordinal=1,
        panel_ordinal=19,
        charged_seconds=3.0,
        packet={"path": "queries/001-public-uniform.json", "sha256": "a" * 64},
        cost={"path": "row-costs/query-001.json"},
    )
    packet = dict(
        case_id="public",
        phase="query",
        method="uniform",
        ordinal=1,
        panel_ordinal=19,
        scientific_contract_sha256="b" * 64,
        wall_seconds=1.5,
        charged_seconds=2.5,
    )
    cost = dict(
        case_id="public",
        phase="query",
        method="uniform",
        ordinal=1,
        panel_ordinal=19,
        charged_seconds=3.0,
        through_actual_packet_writer_return_seconds=2.0,
        recording_allowance_seconds=1,
        packet_sha256="a" * 64,
        writer_receipt=desc["packet"],
    )

    def check(d=desc, p=packet, c=cost):
        return audit.check_cost(expected, d, p, c, "b" * 64)

    require(check() == 3, "valid charged query rejected")
    errors = {
        "wrong_contract": _refused(
            lambda: check(p=dict(packet, scientific_contract_sha256="c" * 64))
        ),
        "reference_as_query": _refused(
            lambda: check(
                d=dict(
                    desc, packet={"path": "references/001-public-uniform.json", "sha256": "a" * 64}
                )
            )
        ),
        "earlier_query_as_denominator": _refused(lambda: check(c=dict(cost, case_id="prior-case"))),
        "wrong_packet_digest": _refused(lambda: check(c=dict(cost, packet_sha256="f" * 64))),
        "incomplete_writeback": _refused(
            lambda: check(c=dict(cost, through_actual_packet_writer_return_seconds=1.0))
        ),
        "absent_denominator": _refused(
            lambda: evaluate([r for r in rows if r["method"] != "uniform"])
        ),
        "zero_denominator": _refused(
            lambda: metrics.paired(
                {(1, "a"): {"charged_seconds": 1}, (1, "b"): {"charged_seconds": 0}}, [1], "a", "b"
            )
        ),
    }
    clock_row = dict(
        packet,
        row_start_monotonic_seconds=100.0,
        worker_ready_monotonic_seconds=100.5,
        cold_start_seconds=0.25,
    )
    clock_cost = dict(
        cost,
        row_start_monotonic_seconds=100.0,
        packet_writer_return_monotonic_seconds=102.0,
        cold_start_seconds=0.25,
    )
    native = dict(
        pid=200,
        observer_pid=100,
        start=100.25,
        end=101.75,
        exit=0,
        wait_status=0,
        worker_ready_monotonic_seconds=100.5,
        worker_result_ready_monotonic_seconds=101.375,
        wait4_return_monotonic_seconds=101.5,
    )

    def timing(r=clock_row, c=clock_cost, w=native, previous_end=99.0):
        return audit.checked_row_clock(
            r,
            c,
            previous_end=previous_end,
            role_start=98.0,
            role_end=103.0,
            observer_pid=100,
            worker=w,
        )

    clock_proof = timing()
    require(
        clock_proof["cold_start_seconds"] == 0.25
        and clock_proof["result_to_observed_exit_seconds"] == 0.125,
        "unreconciled public startup or wait4 fee",
    )
    clock_errors = {
        "omitted_startup": _refused(
            lambda: timing(
                r=dict(clock_row, row_start_monotonic_seconds=100.5),
                c=dict(
                    clock_cost,
                    row_start_monotonic_seconds=100.5,
                    through_actual_packet_writer_return_seconds=1.5,
                    charged_seconds=2.5,
                ),
            )
        ),
        "omitted_worker_exit": _refused(
            lambda: timing(
                c=dict(
                    clock_cost,
                    packet_writer_return_monotonic_seconds=101.0,
                    through_actual_packet_writer_return_seconds=1.0,
                    charged_seconds=2.0,
                )
            )
        ),
        "overlapping_rows": _refused(lambda: timing(previous_end=100.01)),
        "foreign_observer": _refused(lambda: timing(w=dict(native, observer_pid=999))),
        "missing_worker": _refused(lambda: timing(w=None)),
    }
    failed = deepcopy(rows)
    rejected = next(r for r in failed if r["method"] == "Y/17" and metadata[r["case_id"]]["half"])
    rejected.update(fallback_occurred=True, attempt_accepted=False, common_accepted=False)
    rejected_decision = evaluate(failed)
    require(
        not rejected_decision["complete_method_passed"]
        and not rejected_decision["learned_half_gain_passed"],
        "fallback did not close both quality gates",
    )
    return {
        "boundary_cases": boundaries,
        "independent_outcomes": results,
        "unequal_ratio_example": ratios,
        "fallback_refused": True,
        "clock_positive": clock_proof,
        "clock_negative": clock_errors,
        "invalid_denominators_and_cost_receipts": errors,
        "native_scientific_dispatches": 0,
    }


def review_public_rows(*, role_root, producer_summary, contract_sha256, commit, checkpoint):
    """Audit two real public cases and five timed arms via the same per-row functions as C."""
    import torch
    from p17_exposed18_public_producer import fixture
    from safetensors.torch import load

    from topolab.b2_12_context_cnn import ContextCNN

    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 8:
        torch.set_num_interop_threads(8)
    cases, table, weight, identity = fixture()
    require(r5.digest(weight) == identity["checkpoint_sha256"], "public fixture weight hash")
    model = ContextCNN()
    model.load_state_dict(load(weight), strict=True)
    assets = {
        "models": {("P", 17): model},
        "identities": {("P", 17): identity},
        "neighbors": {},
        "member_hashes": {"checkpoints/P-17.safetensors": identity["checkpoint_sha256"]},
    }
    root = Path(role_root) / "rows"
    io = r5.helper("p17_m2_input_export")
    parser = r5.helper("p17_m2_input_export_independent")
    reader = io.Reader(root, execution_identity=io.LOCAL_IDENTITY, source_identity_checks=True)
    raw_summary = parser.parse(
        audit._read(reader, producer_summary["summary_packet"]), canonical_required=True
    )
    require(
        dict(raw_summary, summary_packet=producer_summary["summary_packet"]) == producer_summary
        and len(table) == len(raw_summary["rows"]) == 7,
        "bound seven public rows required",
    )
    from p17_exposed18_writer import scientific_writer

    auditor_root = Path(role_root).with_name("auditor-output")
    auditor_root.mkdir(mode=0o700)
    contract = json.loads(
        (r5.REPO / "docs/planning/p17_y_midplane_exposed18_e2_contract.json").read_bytes()
    )
    writer = scientific_writer(
        auditor_root, "scientific-auditor", contract["output_caps"]["scientific-auditor"]
    )
    own_reader = io.Reader(
        auditor_root / "rows", execution_identity=io.LOCAL_IDENTITY, source_identity_checks=True
    )
    rows_by_case = {c.case_id: c for c in cases}
    refs, output = {}, []
    old_budget = r5.AuditBudget(checkpoint)
    import p17_exposed18_native as native

    producer_native = native.audit_observation(Path(role_root).parent / "producer")
    previous_end = producer_native["start"]
    for expected, desc in zip(table, raw_summary["rows"], strict=True):
        checkpoint()
        started = time.perf_counter()
        phase, cid, method, global_ordinal = (
            expected["kind"],
            expected["case_id"],
            expected["method"],
            expected["ordinal"],
        )
        ordinal = global_ordinal if phase == "reference" else global_ordinal - 18
        r5.checked_output_reference(desc, phase, dict(case_id=cid, method=method, ordinal=ordinal))
        row = parser.parse(audit._read(reader, desc["packet"]), canonical_required=True)
        cost = parser.parse(audit._read(reader, desc["cost"]), canonical_required=True)
        charge = audit.check_cost(expected, desc, row, cost, contract_sha256)
        case = rows_by_case[cid]
        reference = (
            row["attempt"]["legacy_witness"]["result"]["compliance"]
            if phase == "reference"
            else refs[cid]
        )
        if method in metrics.NEW_METHODS:
            result = audit.replay_arm(
                case,
                row,
                reference,
                assets,
                audit.NewRowBudget(checkpoint),
                source_reader=reader,
                root=root,
                commit=commit,
                contract_sha256=contract_sha256,
                expected_route=expected["expected_route"],
            )
        else:
            result, _ = audit.audit_old(case, row, reference, assets, old_budget, public=True)
            audit.check_uniform(result, reference)
        worker = result.get("arm_runtime")
        if phase == "query" and method == "uniform":
            worker, _ = audit.read_worker(case, row, reader, root, commit, contract_sha256)
        timing = audit.checked_row_clock(
            row,
            cost,
            previous_end=previous_end,
            role_start=producer_native["start"],
            role_end=producer_native["end"],
            observer_pid=producer_native["pid"],
            worker=worker,
        )
        previous_end = timing["writer_return"]
        result["row_clock"] = timing
        if phase == "reference":
            refs[cid] = result["terminal_compliance"]
        result.update(
            panel_ordinal=global_ordinal,
            charged_seconds=charge,
            packet=desc["packet"],
            cost=desc["cost"],
            scientific_contract_sha256=contract_sha256,
            science_commit=commit,
        )
        review, audit_fee = audit.write_audited_row(
            writer, own_reader, result, phase, ordinal, started
        )
        output.append(
            {
                "audit": review,
                "audit_charged_seconds": audit_fee,
                "row_clock": timing,
                "phase": phase,
                "ordinal": ordinal,
                "case_id": cid,
                "method": method,
                "charge": charge,
                "physical_tier": result["physical_tier"],
                "ratio": result["first_ratio"],
                "packet": desc["packet"],
                "cost": desc["cost"],
            }
        )
    lookup = {
        (r["case_id"], r["method"]): {"charged_seconds": r["charge"]}
        for r in output
        if r["phase"] == "query"
    }
    ids = [c.case_id for c in cases]
    hits = [c.case_id for c in cases if metrics.half_problem(c.problem)]
    times = {
        "full_uniform_query_pair": metrics.paired(lookup, ids, "Y/17", "uniform"),
        "same_half_uniform_query_pair": metrics.paired(lookup, hits, "Y/17", "uniform-y-midplane"),
    }
    drift = _refused(
        lambda: audit.check_uniform(
            dict(attempt_accepted=True, fallback_occurred=False, terminal_compliance=1.00000001),
            1.0,
        )
    )
    return {
        "contract_sha256": contract_sha256,
        "commit": commit,
        "public_rows": output,
        "public_query_time_pairs": times,
        "known_drift_negative": drift,
    }
