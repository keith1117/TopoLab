"""Independent receipt and numerical audit for the contracted 419-row exposed panel."""

import math
import time
from pathlib import Path

import p17_exposed18_metrics as metrics
import p17_m2_scientific_independent as r5

require = metrics.require
SEEDS = metrics.SEEDS
NEW = metrics.NEW_METHODS


class NewRowBudget:
    """A new row may consume at most 48 independent full FEMs, including its fallback."""

    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.solves = 0
        self.operations = {}

    def before(self, partition):
        self.checkpoint()
        require(partition == "terminal_and_windows" and self.solves < 48, "new independent FEM cap")
        self.solves += 1

    def before_operation(self, name):
        self.checkpoint()
        require(
            name in ("model_case_encodings", "model_predictions") and not self.operations.get(name),
            "unexpected repeated new-row independent operation",
        )
        self.operations[name] = 1


def _audit_keep(case, row, reference, budget):
    continuation = row["continuation"]
    first, last = continuation["before"], continuation["after"]
    first_solved = r5.audit_terminal(case, first, reference, accepted=False, budget=budget)
    count = len(first["trace"])
    p = case.problem
    qualifies = (
        tuple(p.mesh.element_counts) == metrics.LARGE
        and p.loads[0].direction == "y"
        and p.optimization.volume_fraction < 0.55
        and first["result"]["converged"]
        and first["trace"][-1]["density_change"] > 0.01
    )
    extra = min(20, 360 - count) if qualifies else 0
    require(
        last["trace"][:count] == first["trace"] and len(last["trace"]) == count + extra,
        "P-keep continuation length or prefix",
    )
    if extra:
        last_solved = r5.audit_terminal(
            case, last, reference, accepted=False, budget=budget, continuation_from=count
        )
    elif qualifies:
        # At an exhausted iteration cap, polish still re-solves and marks the incomplete endpoint.
        last_solved = r5.audit_terminal(
            case, last, reference, accepted=False, budget=budget, continuation_from=count
        )
    else:
        require(last == first, "untriggered continuation changed terminal")
        last_solved = first_solved
    saved = qualifies and extra == 20 and not last["result"]["converged"]
    require(
        continuation["choice"] == ("original" if saved else "endpoint")
        and row["legacy_witness"] == (first if saved else last),
        "independent P-keep terminal selection",
    )
    if saved:
        require(first_solved["volume_error"] <= 0.005, "preserved invalid terminal")
    return first_solved if saved else last_solved


def _measurements(case, row, reference, first, fallback, fallback_seconds, fallback_origin):
    converged = first["converged"]
    ratio, tier = metrics.physical_quality(
        first["compliance"], reference, converged, first["volume_error"]
    )
    return {
        "case_id": case.case_id,
        "method": row["method"],
        "terminal_compliance": first["compliance"],
        "reference_compliance": reference,
        "first_ratio": ratio,
        "physical_tier": tier,
        "first_converged": converged,
        "first_volume_error": first["volume_error"],
        "fallback_occurred": fallback is not None,
        "fallback_seconds": fallback_seconds,
        "fallback_origin": fallback_origin,
        "common_accepted": tier != "failed" and fallback_origin != "own_certificate",
        "measured_operations": row["measured_operations"],
    }


def audit_old(case, row, reference, assets, budget, *, public=False):
    receipts = []
    if public:
        setup = row["row_input_setup"]
        require(
            row["software_only"] is True
            and row["method"] == "uniform"
            and setup
            == {
                "public_synthetic_assets_only": True,
                "checkpoint_decodes": 0,
                "NN_case_reencodes": 0,
                "NN_index_builds": 0,
                "buffer_rehashes": 0,
                "source_file_rereads": 0,
                "selected_buffers": [],
            },
            "unexpected public control setup or restricted assets",
        )
    else:
        require(row["software_only"] is False, "public row in a scientific audit")
        setup = r5.check_row_input_setup(case, row, assets["member_hashes"], assets["neighbors"])
    result = r5.audit_query(
        case,
        row,
        reference,
        models=assets["models"],
        neighbors=assets["neighbors"],
        identities=assets["identities"],
        budget=budget,
        terminal_receipts=receipts,
    )
    fallback = row["fallback"]
    require(
        len(receipts) == (2 if fallback is not None else 1),
        "missing independently solved first terminal",
    )
    first = receipts[0]
    origin = (
        "none"
        if fallback is None
        else "own_certificate"
        if not first["converged"] or first["volume_error"] > 0.005
        else "legacy_reference_gate"
    )
    fallback_seconds = 0 if fallback is None else fallback["wall_seconds"]
    require(0 <= fallback_seconds <= row["wall_seconds"], "legacy fallback charge differs")
    result.update(_measurements(case, row, reference, first, fallback, fallback_seconds, origin))
    result.update(
        route=row["route"],
        homotopy_active=row["homotopy_active"],
        fallback_independent_terminal=receipts[1] if fallback is not None else None,
        first_attempt_seconds=row["attempt"]["wall_seconds"],
    )
    return result, setup


def read_worker(case, row, source_reader, root, commit, contract_sha256):
    """Bind the actual measured process, isolated inputs and immutable output to this query."""
    import p17_exposed18_arm_runtime as arm_runtime

    method = row["method"]
    arm_dir = f"arms/{row['ordinal']:03d}"
    raw_ref = row["arm_packet_file"]
    require(raw_ref["path"] == f"{arm_dir}/output/packet.json", "raw arm path differs")
    parser = r5.helper("p17_m2_input_export_independent")
    raw = parser.parse(_read(source_reader, raw_ref))
    checked = arm_runtime.audit_return(
        root / arm_dir,
        expected_method=method,
        expected_case_id=case.case_id,
        contract_sha256=contract_sha256,
        commit=commit,
    )
    require(checked == row["arm_runtime"], "raw exit/resource receipt differs from returned arm")
    for key, value in raw.items():
        outer_key = (
            f"worker_{key}"
            if method == "uniform" and key in ("wall_seconds", "charged_seconds")
            else key
        )
        require(row.get(outer_key) == value, f"raw arm field differs: {key}")
    require(
        raw["problem_sha256"] == r5.digest(r5.canonical(case.problem.model_dump(mode="json"))),
        "worker physical problem hash differs",
    )
    if method == "uniform":
        require(
            raw["method"] == "uniform"
            and raw["case_id"] == case.case_id
            and raw["weight_loads"] == 0
            and raw.get("weight_sha256") is None
            and raw["selected_weight_identity"] is None
            and row.get("arm_sidecar_file") is None
            and row["phase"] == "query",
            "timed full uniform worker scope differs",
        )
    return checked, raw


def replay_arm(
    case,
    row,
    reference,
    assets,
    budget,
    *,
    source_reader,
    root,
    commit,
    contract_sha256,
    expected_route,
):
    import p17_y_midplane_science_audit as a5

    method = row["method"]
    half = metrics.half_problem(case.problem)
    uniform = method == "uniform-y-midplane"
    require(not uniform or half, "half-uniform called outside the physical branch")
    seed = None if uniform else int(method.split("/")[1])
    require(seed is None or seed in SEEDS, "unexpected learned seed")
    branch = "y_midplane" if half else f"P-keep/{seed}"
    require(
        row["branch"] == branch and expected_route == ("half" if half else "full"),
        "physical route differs",
    )
    require(
        row["schema"] == "topolab.p17-y-midplane.exposed18-query.v1"
        and row["case_id"] == case.case_id
        and row["seed"] == seed
        and row["role"] == ("half-uniform" if uniform else "candidate")
        and row["problem_sha256"] == r5.digest(r5.canonical(case.problem.model_dump(mode="json"))),
        "first attempt schema, role or problem bytes differ",
    )
    checked, raw = read_worker(case, row, source_reader, root, commit, contract_sha256)
    raw_ref = row["arm_packet_file"]
    if uniform:
        require(
            raw.get("weight_sha256") is None
            and raw.get("parameter_sha256") is None
            and raw["selected_weight_identity"] is None
            and raw["weight_loads"] == 0,
            "uniform arm obtained weights",
        )
        expected = None
    else:
        expected, selected = r5._initialization(
            case, method, assets["models"], None, budget, fixed_p=True
        )
        identity = assets["identities"]["P", seed]
        require(
            selected == ("P", seed)
            and identity["family"] == "P"
            and identity["seed"] == seed
            and row["selected_weight_identity"] == identity
            and row["weight_loads"] == 1
            and row["weight_sha256"] == identity["checkpoint_sha256"]
            and row["parameter_sha256"] == identity["parameter_sha256"],
            "frozen fixed-P weight identity differs",
        )
    initial = a5.check_initial(case, row, expected)
    witness = row["legacy_witness"]
    details = {}
    if half:
        side = row["arm_sidecar_file"]
        require(
            row["continuation"] is None
            and side["path"] == raw_ref["path"] + ".density.f64le"
            and side["sha256"] == raw["raw_reduced"]["sha256"],
            "half-domain sidecar or continuation differs",
        )
        raw_side = _read(source_reader, side, 361 * 3 * 1728 * 8)
        details = a5.verify_reduced(
            case, row, root / raw_ref["path"], initial, checked_sidecar=(raw_side, side["sha256"])
        )
        solved = r5.audit_terminal(case, witness, reference, accepted=False, budget=budget)
    else:
        require(
            row.get("arm_sidecar_file") is None and row.get("raw_reduced") is None,
            "unexpected half-domain sidecar",
        )
        solved = _audit_keep(case, row, reference, budget)
    first = dict(solved, converged=witness["result"]["converged"])
    fallback = row["fallback"]
    triggered = not first["converged"] or first["volume_error"] > 0.005
    require(
        row["fallback_triggered"] is triggered and (fallback is not None) is triggered,
        "answer-blind local fallback differs",
    )
    fallback_result = None
    if triggered:
        require(
            fallback["branch"] == "uniform"
            and fallback["continuation"] is None
            and fallback.get("weight_sha256") is None
            and fallback.get("raw_reduced") is None,
            "new fallback must be a full uniform attempt",
        )
        a5.check_initial(case, fallback)
        fallback_result = r5.audit_terminal(
            case, fallback["legacy_witness"], reference, accepted=False, budget=budget
        )
    first_seconds, fallback_seconds = row["first_attempt_seconds"], row["fallback_seconds"]
    require(
        metrics.finite_positive(first_seconds)
        and math.isfinite(fallback_seconds)
        and (fallback_seconds > 0 if triggered else fallback_seconds == 0)
        and first_seconds + fallback_seconds <= row["wall_seconds"],
        "local stage accounting differs",
    )
    info = _measurements(
        case,
        row,
        reference,
        first,
        fallback,
        fallback_seconds,
        "own_certificate" if triggered else "none",
    )
    ops = row["measured_operations"]
    require(
        all(type(v) is int and v >= 0 for v in ops.values())
        and 0 < ops["half_FEM"] + ops["full_FEM"] <= 726
        and ops["OC_updates"] <= 720,
        "new producer operation count out of bounds",
    )
    require((ops["half_FEM"] > 0) is half and ops["full_FEM"] > 0, "wrong producer FEM partition")
    first_ops = row["first_attempt_operations"]
    if half:
        expected = {
            "OC_updates": len(witness["trace"]),
            "half_FEM": len(witness["trace"]) + 1,
            "full_FEM": 1,
        }
    else:
        continuation = row["continuation"]
        before, after = continuation["before"], continuation["after"]
        n = len(after["trace"])
        polished = (
            tuple(case.problem.mesh.element_counts) == metrics.LARGE
            and case.problem.loads[0].direction == "y"
            and case.problem.optimization.volume_fraction < 0.55
            and before["result"]["converged"]
            and before["trace"][-1]["density_change"] > 0.01
        )
        expected = {
            "OC_updates": n,
            "half_FEM": 0,
            "full_FEM": 1 + n + int(polished) + int(not triggered),
        }
    require(
        first_ops == expected, "first-attempt FEM/update census differs from checked trajectory"
    )
    if fallback is not None:
        extra = len(fallback["legacy_witness"]["trace"])
        expected["OC_updates"] += extra
        fallback_converged = fallback["legacy_witness"]["result"]["converged"]
        expected["full_FEM"] += (
            extra + 1 + int(fallback_converged and fallback_result["volume_error"] <= 0.005)
        )
    require(ops == expected, "total measured operations differ from both witnessed trajectories")
    return dict(
        info,
        attempt_accepted=info["common_accepted"],
        independent_FEM=budget.solves,
        branch=branch,
        first_updates=len(witness["trace"]),
        first_attempt_seconds=first_seconds,
        fallback_independent_terminal=fallback_result,
        arm_runtime=checked,
        **details,
    )


def _read(reader, ref, limit=32 * 1024**2):
    return reader.read(
        ref["path"],
        limit,
        expected=ref["sha256"],
        size=ref["byte_size"],
        group="E1-produced-rows",
        total=8 * 1024**3,
    )


def check_uniform(audited, reference):
    require(
        metrics.finite_positive(reference)
        and audited["attempt_accepted"]
        and not audited["fallback_occurred"]
        and abs(audited["terminal_compliance"] - reference) <= 1e-9 * abs(reference),
        "independent full uniform reference or timed query drift",
    )


def checked_row_clock(row, cost, *, previous_end, role_start, role_end, observer_pid, worker):
    start = cost["row_start_monotonic_seconds"]
    end = cost["packet_writer_return_monotonic_seconds"]
    require(
        all(metrics.finite_positive(t) for t in (role_start, previous_end, start, end, role_end))
        and role_start <= previous_end <= start < end <= role_end
        and start == row["row_start_monotonic_seconds"]
        and cost["through_actual_packet_writer_return_seconds"] == end - start,
        "overlapping or out-of-role producer row or wrong write return clock",
    )
    paired = row["phase"] == "query" and row["method"] in (*NEW, "uniform")
    require((worker is not None) == paired, "matched worker missing or extra worker clock")
    if worker is None:
        require(cost["cold_start_seconds"] is None, "unexpected cold-start charge")
        return {"row_start": start, "writer_return": end}
    checkpoints = [
        start,
        worker["start"],
        worker["worker_ready_monotonic_seconds"],
        worker["worker_result_ready_monotonic_seconds"],
        worker["wait4_return_monotonic_seconds"],
        worker["end"],
        end,
    ]
    require(
        all(metrics.finite_positive(t) for t in checkpoints)
        and checkpoints == sorted(checkpoints)
        and worker["observer_pid"] == observer_pid
        and worker["exit"] == 0
        and worker["wait_status"] == 0
        and row["worker_ready_monotonic_seconds"] == checkpoints[2]
        and row["cold_start_seconds"]
        == cost["cold_start_seconds"]
        == checkpoints[2] - checkpoints[1],
        "matched row misses a native startup, result, wait4, or writer-return boundary",
    )
    names = [
        "before_native_launch_seconds",
        "cold_start_seconds",
        "worker_to_result_seconds",
        "result_to_observed_exit_seconds",
        "wait4_to_observer_close_seconds",
        "after_native_return_to_write_seconds",
    ]
    components = {
        k: b - a for k, a, b in zip(names, checkpoints[:-1], checkpoints[1:], strict=True)
    }
    require(
        math.isclose(
            math.fsum(components.values()) + 1, cost["charged_seconds"], abs_tol=1e-9, rel_tol=0
        ),
        "matched query elapsed components and row fee do not close",
    )
    return {
        "row_start": start,
        "writer_return": end,
        "native_start": worker["start"],
        "native_end": worker["end"],
        "worker_ready": checkpoints[2],
        "worker_result_ready": checkpoints[3],
        "wait4_return": checkpoints[4],
        "worker_pid": worker["pid"],
        "observer_pid": observer_pid,
        "recording_allowance_seconds": 1,
        **components,
    }


def check_cost(expected, desc, row, cost, digest):
    phase = expected["kind"]
    global_ordinal = expected["ordinal"]
    ordinal = global_ordinal if phase == "reference" else global_ordinal - 18
    case, method = expected["case_id"], expected["method"]
    r5.checked_output_reference(
        desc, phase, {"case_id": case, "method": method, "ordinal": ordinal}
    )
    require(
        desc["panel_ordinal"] == row["panel_ordinal"] == cost["panel_ordinal"] == global_ordinal,
        "global ordinal mismatch",
    )
    for record in (row, cost):
        require(
            record["phase"] == phase and record["case_id"] == case and record["method"] == method,
            "wrong row/cost identity",
        )
    require(
        cost["ordinal"] == row["ordinal"] == ordinal
        and row["scientific_contract_sha256"] == digest,
        "wrong row contract/ordinal",
    )
    inclusive = cost["through_actual_packet_writer_return_seconds"]
    charged = cost["charged_seconds"]
    require(
        metrics.finite_positive(inclusive)
        and metrics.finite_positive(charged)
        and cost["writer_receipt"] == desc["packet"]
        and cost["packet_sha256"] == desc["packet"]["sha256"]
        and cost["recording_allowance_seconds"] == 1
        and metrics.finite_positive(row["wall_seconds"])
        and row["charged_seconds"] == row["wall_seconds"] + 1
        and row["wall_seconds"] <= inclusive
        and charged == desc["charged_seconds"] == inclusive + 1,
        "unbound or incomplete paired write-through charge",
    )
    return charged


def _history(contract, proposal_raw):
    evidence = contract["historical_accepted_P_evidence"]
    for prefix, path in (
        ("contract", "docs/planning/b4_30_z_reflection_repair_contract.json"),
        ("report", "docs/validation/b4_30_paid_continuation.md"),
    ):
        require(
            evidence[f"{prefix}_path"] == path
            and r5.digest(r5.acquisition.native._software_bytes(r5.REPO / path))
            == evidence[f"{prefix}_sha256"],
            "historical 49 P units evidence differs",
        )
    require(
        contract["proposal_sha256"] == r5.digest(proposal_raw),
        "old controls no longer bound",
    )


def write_audited_row(writer, reader, audited, phase, ordinal, row_started):
    """Close the audit packet first, then bind the observed write return in its cost file."""
    ix = audited["panel_ordinal"]
    record = dict(audited, phase=phase, ordinal=ordinal)
    ref = writer(f"audited/{phase}-{ordinal:03}.json", record)
    measured = time.perf_counter() - row_started
    fee = {
        "panel_ordinal": ix,
        "phase": phase,
        "ordinal": ordinal,
        "case_id": audited["case_id"],
        "method": audited["method"],
        "audited_packet": ref,
        "through_actual_packet_writer_return_seconds": measured,
        "charged_seconds": measured + 1,
    }
    closure = writer(f"audit-costs/{phase}-{ordinal:03}.json", fee)
    require(
        ref["path"] == f"audited/{phase}-{ordinal:03}.json"
        and closure["path"] == f"audit-costs/{phase}-{ordinal:03}.json"
        and _read(reader, ref) == r5.canonical(record)
        and _read(reader, closure) == r5.canonical(fee),
        "independent audit packet / actual write-through cost readback differs",
    )
    return {
        "phase": phase,
        "ordinal": ordinal,
        "case_id": audited["case_id"],
        "method": audited["method"],
        "report": ref,
        "cost": closure,
    }, fee["charged_seconds"]


def audit_panel(
    contract, consumer, *, contract_sha256, checkpoint, writer, producer_root, producer_return
):
    """Consume the checked producer return; report scientific failures without suppressing rows."""
    from p17_exposed18_receipts import CheckedRoleReturn

    from topolab.experiment import ExperimentCase

    require(
        isinstance(producer_return, CheckedRoleReturn)
        and producer_return.role == "scientific-producer"
        and producer_return.contract_sha256 == contract_sha256,
        "actual checked E1 producer return required",
    )
    contract_raw = r5.acquisition.native._software_bytes(
        r5.REPO / "docs/planning/p17_y_midplane_exposed18_e2_contract.json"
    )
    require(
        r5.digest(contract_raw) == contract_sha256
        and r5.helper("p17_m2_input_export_independent").parse(contract_raw) == contract,
        "new contract bytes or binding differs",
    )
    root = Path(contract["roles"]["scientific-producer"]["root"]) / "rows"
    require(Path(producer_root).absolute() == root, "wrong producer rows directory")
    io = r5.helper("p17_m2_input_export")
    parser = r5.helper("p17_m2_input_export_independent")
    reader = io.Reader(root, execution_identity=io.LOCAL_IDENTITY, source_identity_checks=True)
    own_root = Path(contract["roles"]["scientific-auditor"]["root"]) / "rows"
    own_reader = io.Reader(
        own_root, execution_identity=io.LOCAL_IDENTITY, source_identity_checks=True
    )
    started = time.perf_counter()
    attempted, internal, new_fem = 0, 0.0, 0
    completed, current = [], None

    def bounded():
        checkpoint()
        require(
            max(internal, time.perf_counter() - started + attempted + 10) <= 3600,
            "E1 full numerical audit exceeds 3600",
        )

    def write(name, value):
        raw = r5.canonical(value)
        require(len(raw) <= 16 * 1024**2, "independent output member cap exceeded")
        receipt = writer(name, value)
        require(
            receipt == {"path": name, "byte_size": len(raw), "sha256": r5.digest(raw)},
            "independent immutable writer return differs",
        )
        return receipt

    old_budget = r5.AuditBudget(bounded)
    try:
        returned = parser.parse(producer_return.command_log)
        summary_ref = returned["result"]["summary_packet"]
        require(summary_ref["path"] == "producer-summary.json", "wrong producer summary path")
        summary = parser.parse(_read(reader, summary_ref), canonical_required=True)
        plan = contract["panel_rows"]
        require(
            dict(summary, summary_packet=summary_ref) == returned["result"]
            and summary["status"] == "PRODUCER_PANEL_COMPLETE_PENDING_INDEPENDENT_AUDIT"
            and summary["scientific_contract_sha256"] == contract_sha256
            and summary["attempted_rows"] == len(summary["rows"]) == len(plan) == 419,
            "actual producer summary or complete enrollment differs",
        )
        proposal_raw = r5.acquisition.native._software_bytes(
            r5.REPO / "docs/planning/p17_m2_native_homotopy_proposal.json"
        )
        _history(contract, proposal_raw)
        proposal = parser.parse(proposal_raw)
        cases = [ExperimentCase.model_validate(v) for v in contract["case_definitions"]]
        require(
            [c.case_id for c in cases] == proposal["prospective_pilot"]["case_ids"]
            and r5.digest(r5.canonical(contract["case_definitions"]))
            == proposal["prospective_pilot"]["case_definitions_sha256"],
            "18 registered physical definitions differ",
        )
        case_map = {c.case_id: c for c in cases}
        assets = r5.load_audit_assets(consumer, contract_sha256, budget=old_budget)
        refs, queries = {}, []
        old_ops, new_ops, old_setup = {}, {}, {}
        new_decodes = 0
        reference_receipts, query_receipts = {}, {}
        proof = producer_return.proof
        role_start = proof["native_start_monotonic_seconds"]
        role_end = proof["native_end_monotonic_seconds"]
        (producer_pid,) = proof["observed_command_pids"]
        previous_end = role_start
        for ix, (current, desc) in enumerate(zip(plan, summary["rows"], strict=True), 1):
            bounded()
            attempted += 1
            row_started = time.perf_counter()
            case_id, method, phase = current["case_id"], current["method"], current["kind"]
            require(
                current["ordinal"] == ix and phase == ("reference" if ix <= 18 else "query"),
                "frozen reference/query order differs",
            )
            require(ix > 18 or case_id == cases[ix - 1].case_id, "reference sequence differs")
            case = case_map[case_id]
            ordinal = ix if phase == "reference" else ix - 18
            # Verify paths before using even a declared digest to open an output.
            r5.checked_output_reference(
                desc, phase, {"case_id": case_id, "method": method, "ordinal": ordinal}
            )
            row = parser.parse(_read(reader, desc["packet"], 16 * 1024**2), canonical_required=True)
            cost = parser.parse(_read(reader, desc["cost"], 1024**2), canonical_required=True)
            charge = check_cost(current, desc, row, cost, contract_sha256)
            require(
                row["execution_identity"] == contract["execution_identity"],
                "incorrect science execution identity",
            )
            reference = (
                assets["old_uniform_scalars"][case_id] if phase == "reference" else refs[case_id]
            )
            if method in NEW:
                require(phase == "query", "unregistered reference method")
                arm_budget = NewRowBudget(bounded)
                audited = replay_arm(
                    case,
                    row,
                    reference,
                    assets,
                    arm_budget,
                    source_reader=reader,
                    root=root,
                    commit=producer_return.commit,
                    contract_sha256=contract_sha256,
                    expected_route=current["expected_route"],
                )
                new_fem += arm_budget.solves
                setup = row["row_input_setup"]
                k = (
                    []
                    if method == "uniform-y-midplane"
                    else [f"checkpoints/P-{method.split('/')[1]}.safetensors"]
                )
                require(
                    setup["checkpoint_decodes"] == len(k)
                    and setup["selected_buffers"]
                    == [{"path": key, "sha256": assets["member_hashes"][key]} for key in k],
                    "cold fixed P arm setup differs",
                )
                new_decodes += len(k)
                operations = new_ops
            else:
                require(
                    current["expected_route"]
                    == ("reference" if phase == "reference" else "legacy"),
                    "wrong old row route",
                )
                audited, setup = audit_old(case, row, reference, assets, old_budget)
                for key, value in setup.items():
                    old_setup[key] = old_setup.get(key, 0) + value
                operations = old_ops
            worker = audited.get("arm_runtime")
            if phase == "query" and method == "uniform":
                worker, _ = read_worker(
                    case, row, reader, root, producer_return.commit, contract_sha256
                )
            timing = checked_row_clock(
                row,
                cost,
                previous_end=previous_end,
                role_start=role_start,
                role_end=role_end,
                observer_pid=producer_pid,
                worker=worker,
            )
            previous_end = timing["writer_return"]
            audited["row_clock"] = timing
            for key, count in row["measured_operations"].items():
                require(type(count) is int and count >= 0, "invalid operation count")
                operations[key] = operations.get(key, 0) + count
            require(
                old_ops.get("FEM", 0) <= 254808 and new_fem <= 59 * 48,
                "disjoint measured work cap exceeded",
            )
            audited.update(
                charged_seconds=charge, packet=desc["packet"], cost=desc["cost"], panel_ordinal=ix
            )
            if method == "uniform":
                check_uniform(audited, reference)
                if phase == "reference":
                    require(
                        audited["independent_FEM"]["terminal_and_windows"] <= 12,
                        "reference independent FEM cap",
                    )
                    refs[case_id] = audited["terminal_compliance"]
                    reference_receipts[case_id] = {
                        "packet": desc["packet"],
                        "cost": desc["cost"],
                        "relative_drift": audited["first_ratio"] - 1,
                        "charged_seconds": charge,
                    }
                else:
                    query_receipts[case_id] = {"packet": desc["packet"], "cost": desc["cost"]}
            if phase == "query":
                queries.append(audited)
            finished, fee = write_audited_row(
                write, own_reader, audited, phase, ordinal, row_started
            )
            completed.append(finished)
            internal += fee
        bounded()
        require(
            len(refs) == len(query_receipts) == 18
            and math.isclose(
                math.fsum(r["charged_seconds"] for r in summary["rows"]),
                summary["internal_row_charge_seconds"],
                abs_tol=1e-9,
                rel_tol=0,
            ),
            "row charges or reference/query closure differs",
        )
        require(
            old_ops == summary["measured_operations"]
            and new_ops == summary["new_arm_operations"]
            and old_setup == summary["query_input_setup_operations"]
            and new_decodes == summary["new_weight_decodes"] == 54,
            "producer measured-work census differs",
        )
        require(
            old_setup
            == {
                "checkpoint_decodes": 270,
                "NN_case_reencodes": 2736,
                "NN_index_builds": 18,
                "buffer_rehashes": 3006,
            },
            "legacy cold input census differs",
        )
        metadata = {
            c.case_id: {
                "scale": tuple(c.problem.mesh.element_counts),
                "volume": c.problem.optimization.volume_fraction,
                "direction": c.problem.loads[0].direction,
                "half": metrics.half_problem(c.problem),
            }
            for c in cases
        }
        decision = metrics.assess_panel(
            proposal, metadata, queries, contract["historical_accepted_P_units"]
        )
        gates_pass = decision["eligible_to_propose_fresh_confirmation_after_closeout"]
        result = {
            "schema": "topolab.p17-exposed18.auditor-summary.v1",
            "execution_identity": contract["execution_identity"],
            "scientific_contract_sha256": contract_sha256,
            "science_commit": producer_return.commit,
            "input_version": contract["input_version_id"],
            "B1_plan_sha256": contract["acquisition"]["plan_sha256"],
            "status": "SCIENTIFIC_PREDICATES_PASS_PENDING_NATIVE_EXIT"
            if gates_pass
            else "FAIL_SCIENCE_GATE",
            "attempted_rows": attempted,
            "completed_rows": completed,
            "decision": decision,
            "matched_query_stage_totals": metrics.timing_by_method(queries),
            "reference_receipts": reference_receipts,
            "full_uniform_query_receipts": query_receipts,
            "legacy_independent_FEM": old_budget.counts,
            "legacy_independent_operations": old_budget.operations,
            "new_independent_FEM": new_fem,
            "internal_row_charge_seconds": internal,
            "known_role_charge_lower_bound_seconds": max(
                internal, time.perf_counter() - started + attempted + 10
            ),
            "producer_return_verified": producer_return.proof,
            "own_resource_and_actual_exit": "PENDING_INDEPENDENT_NATIVE_OUTER_RETURN",
        }
        result["summary_packet"] = write("auditor-summary.json", result)
        bounded()
        return {"result": result, "reader_pending": consumer.lease.pending_return()}
    except BaseException as exc:
        failure = {
            "schema": "topolab.p17-exposed18.auditor-failure.v1",
            "status": "STOP_NO_RETRY",
            "execution_identity": contract["execution_identity"],
            "scientific_contract_sha256": contract_sha256,
            "error_type": type(exc).__name__,
            "reason": str(exc),
            "current_row": current,
            "attempted_rows": attempted,
            "completed_rows": completed,
            "secondary_errors": [],
            "input_failure": consumer.failure,
            "input_source_failures": consumer.reader.failures,
            "new_output_failures": reader.failures,
            "legacy_independent_FEM": old_budget.counts,
            "new_independent_FEM_completed": new_fem,
            "internal_row_charge_seconds": internal,
            "known_role_charge_lower_bound_seconds": max(
                internal, time.perf_counter() - started + attempted + 10
            ),
            "reader_lease": {
                "path": consumer.lease.path,
                "token": consumer.lease.token,
                "state": consumer.lease.state,
            },
        }
        r5.retain_audit_failure(exc, failure, write)
        raise
