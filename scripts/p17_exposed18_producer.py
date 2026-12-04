"""Stream the frozen E1 panel through the R5 controls and isolated, answer-blind A5 arms."""

import hashlib
import json
from pathlib import Path
from time import monotonic, perf_counter

import p17_m2_scientific_control as legacy
from p17_exposed18_arm import METHODS, SCHEMA, UNIFORM_SCHEMA


def arm_checkpoint_view(assets, method):
    if method in ("uniform", "uniform-y-midplane"):
        return None
    seed = int(method.split("/")[1])
    identity = assets.identities[("P", seed)]
    name = f"checkpoints/P-{seed}.safetensors"
    raw = assets.row_buffers[name]
    if identity["family"] != "P" or identity["seed"] != seed:
        raise PermissionError("E1 checkpoint is not the fixed P arm")
    if hashlib.sha256(raw).hexdigest() != identity["checkpoint_sha256"]:
        raise ValueError("E1 row-selected buffer changed")
    return raw, identity.copy()


def arm_packet(case, expected, ordinal, assets, run_candidate, role_root):
    method = expected["method"]
    view = arm_checkpoint_view(assets, method)
    observed = run_candidate(case, method, view, role_root / "rows" / "arms" / f"{ordinal:03d}")
    raw = observed["packet"]
    need = legacy.need
    schema = UNIFORM_SCHEMA if method == "uniform" else SCHEMA
    need(
        raw["schema"] == schema and raw["method"] == method and raw["case_id"] == case.case_id,
        "actual isolated arm returned a different row",
    )
    receipt = observed["receipt"]
    bindings = {
        "arm_runtime": receipt,
        "arm_packet_file": observed["packet_file"],
        "arm_sidecar_file": observed["sidecar_file"],
        "cold_start_seconds": raw["worker_ready_monotonic_seconds"] - receipt["start"],
    }
    if method == "uniform":
        need(
            raw["weight_loads"] == 0
            and raw["selected_weight_identity"] is None
            and raw["route"] == "baseline"
            and raw["dispatched_method"] == "uniform"
            and raw["fallback"] is None
            and observed["sidecar_file"] is None,
            "full uniform worker used a different method, weight, sidecar or fallback",
        )
        return {
            **raw,
            **bindings,
            "worker_wall_seconds": raw["wall_seconds"],
            "worker_charged_seconds": raw["charged_seconds"],
        }
    need(
        raw["outcome"] in ("TERMINAL_FOR_INDEPENDENT_REVIEW", "FALLBACK_TRIGGERED")
        and raw["fallback_triggered"] is (raw["fallback"] is not None)
        and raw["fallback_triggered"] is (raw["outcome"] == "FALLBACK_TRIGGERED"),
        "isolated arm returned incomplete first attempt or fallback",
    )
    route = "half" if raw["branch"] == "y_midplane" else "full"
    need(
        route == expected["expected_route"]
        and (route == "half" or raw["branch"] == f"P-keep/{raw['seed']}"),
        "actual physical route differs from preregistration",
    )
    identity = None if view is None else view[1]
    need(
        raw["selected_weight_identity"] == identity
        and raw["seed"] == (identity["seed"] if identity is not None else None)
        and raw["weight_loads"] == int(view is not None),
        "selected weight/loads differ",
    )
    setup = {
        "checkpoint_decodes": raw["weight_loads"],
        "selected_buffers": []
        if view is None
        else [
            {
                "path": f"checkpoints/P-{identity['seed']}.safetensors",
                "sha256": identity["checkpoint_sha256"],
            }
        ],
    }
    sidecar = observed["sidecar_file"]
    if route == "half":
        desc = raw["raw_reduced"]
        need(
            sidecar
            and sidecar["byte_size"] == desc["bytes"]
            and sidecar["sha256"] == desc["sha256"]
            and Path(sidecar["path"]).name == desc["path"],
            "arm sidecar changed",
        )
    else:
        need(sidecar is None and raw.get("raw_reduced") is None, "unexpected full-route sidecar")
    return {
        **raw,
        "row_input_setup": setup,
        **bindings,
    }


def _stream(
    cases,
    table,
    assets,
    old_scalars,
    *,
    contract,
    contract_sha256,
    checkpoint,
    writer,
    role_root,
    run_candidate,
    started,
):
    from topolab.b3_queries import QueryResourceExceeded

    rows, references = [], {}
    attempted = new_weight_decodes = 0
    charge = 0.0
    added_ops = dict(half_FEM=0, full_FEM=0, OC_updates=0)
    current = None

    def budget():
        checkpoint()
        if max(charge, perf_counter() - started + attempted + 10) > 12960:
            raise QueryResourceExceeded("E1 12960-second producer limit")

    measured = legacy.MeasuredQueries(
        assets.models, None, checkpoint=budget, model_identities=assets.identities
    )
    try:
        for current in table:
            budget()
            row_start = monotonic()
            attempted += 1
            phase, method = current["kind"], current["method"]
            cid, global_ordinal = current["case_id"], current["ordinal"]
            ordinal = global_ordinal if phase == "reference" else global_ordinal - 18
            case = cases[cid]
            compatibility = True
            if method in METHODS:
                pkt = arm_packet(case, current, ordinal, assets, run_candidate, role_root)
                result = pkt["legacy_witness"]["result"]
                success, fallback = not pkt["fallback_triggered"], pkt["fallback"] is not None
                for name in added_ops:
                    added_ops[name] += pkt["measured_operations"][name]
                new_weight_decodes += pkt["weight_loads"]
                legacy.need(
                    added_ops["half_FEM"] + added_ops["full_FEM"] <= 59 * 726,
                    "E1 incremental FEM ceiling exceeded",
                )
            else:
                measured.models, measured.neighbors, setup = assets.load_for_row(case, method)
                if phase == "query" and method == "uniform":
                    legacy.need(
                        measured.totals["FEM"] + 362 <= measured.fem_cap,
                        "R5 FEM capacity insufficient for isolated uniform query",
                    )
                    pkt = arm_packet(case, current, ordinal, assets, run_candidate, role_root)
                    for name in measured.totals:
                        measured.totals[name] += pkt["measured_operations"][name]
                else:
                    pkt = measured.evaluate(case, method, references.get(cid), phase=phase)
                pkt["row_input_setup"] = setup
                attempt = pkt["attempt"]
                result = legacy._terminal(attempt)
                success = attempt is not None and attempt["succeeded"]
                fallback = pkt["fallback"] is not None
                if phase == "query" and method == "uniform":
                    ref = references[cid]
                    compatibility = bool(
                        success
                        and not fallback
                        and result is not None
                        and abs(result["compliance"] - ref) <= 1e-9 * abs(ref)
                    )
                    pkt["uniform_query_reference_check"] = {
                        "query_compliance": None if result is None else result["compliance"],
                        "fresh_reference_compliance": ref,
                        "rtol": 1e-9,
                        "atol": 0,
                        "passed": compatibility,
                    }
                if phase == "reference":
                    if success and not fallback and result is not None:
                        new = result["compliance"]
                        if old_scalars is None:
                            legacy.need(
                                contract["public_fixture_only"], "formal reference source missing"
                            )
                        else:
                            old = old_scalars[cid]
                            compatibility = abs(new - old) <= 1e-9 * abs(old)
                            pkt["uniform_reference_compatibility"] = {
                                "new_compliance": new,
                                "approved_old_scalar": old,
                                "rtol": 1e-9,
                                "atol": 0,
                                "passed": compatibility,
                            }
                        references[cid] = new
                    else:
                        compatibility = False
            pkt.update(
                scientific_contract_sha256=contract_sha256,
                execution_identity=contract["execution_identity"],
                phase=phase,
                ordinal=ordinal,
                panel_ordinal=global_ordinal,
                software_only=contract["public_fixture_only"],
                row_start_monotonic_seconds=row_start,
                wall_seconds=monotonic() - row_start,
                recording_allowance_seconds=1,
            )
            pkt["charged_seconds"] = pkt["wall_seconds"] + 1
            folder = "references" if phase == "reference" else "queries"
            rel = f"{folder}/{ordinal:03}-{cid}-{method.replace('/', '-')}.json"
            raw = legacy._file(writer, rel, pkt)
            returned = monotonic()
            inclusive = returned - row_start
            if "arm_runtime" in pkt:
                legacy.need(
                    row_start
                    <= pkt["arm_runtime"]["start"]
                    <= pkt["arm_runtime"]["end"]
                    <= returned,
                    "isolated query outside its registered row clock",
                )
            cost = {
                "schema": "topolab.v2.m2-scientific-row-cost.v1",
                "phase": phase,
                "ordinal": ordinal,
                "panel_ordinal": global_ordinal,
                "case_id": cid,
                "method": method,
                "packet_sha256": raw["sha256"],
                "row_start_monotonic_seconds": row_start,
                "packet_writer_return_monotonic_seconds": returned,
                "writer_receipt": raw,
                "cold_start_seconds": pkt.get("cold_start_seconds"),
                "through_actual_packet_writer_return_seconds": inclusive,
                "recording_allowance_seconds": 1,
                "charged_seconds": inclusive + 1,
                "own_closure_and_outer_exit": "IN_WHOLE_NATIVE_ROLE_PENDING_EXIT",
            }
            cost_desc = legacy._file(writer, f"row-costs/{phase}-{ordinal:03}.json", cost)
            rows.append(
                {
                    "phase": phase,
                    "ordinal": ordinal,
                    "panel_ordinal": global_ordinal,
                    "case_id": cid,
                    "method": method,
                    "packet": raw,
                    "cost": cost_desc,
                    "charged_seconds": cost["charged_seconds"],
                    "attempt_succeeded": success,
                    "fallback_occurred": fallback,
                    "final_compliance": None if result is None else result["compliance"],
                }
            )
            charge += cost["charged_seconds"]
            if not compatibility:
                raise ValueError("STOP_ROUTE_NOT_ISOLATED: uniform reference or scalar drift")
            budget()
        elapsed = perf_counter() - started
        summary = {
            "schema": "topolab.p17-y-midplane.exposed18-producer.v1",
            "status": "PRODUCER_PANEL_COMPLETE_PENDING_INDEPENDENT_AUDIT",
            "execution_identity": contract["execution_identity"],
            "scientific_contract_sha256": contract_sha256,
            "software_only": contract["public_fixture_only"],
            "attempted_rows": attempted,
            "rows": rows,
            "new_references": references,
            "input_load": assets.metadata,
            "measured_operations": dict(measured.totals),
            "new_arm_operations": added_ops,
            "new_weight_decodes": new_weight_decodes,
            "query_input_setup_operations": dict(assets.row_setup_counts),
            "internal_row_charge_seconds": charge,
            "through_summary_preparation_wall_seconds": elapsed,
            "known_role_charge_lower_bound_seconds": max(charge, elapsed + attempted + 10),
            "resource_and_actual_exit": "PENDING_INDEPENDENT_NATIVE_OUTER_RETURN",
        }
        summary["summary_packet"] = legacy._file(writer, "producer-summary.json", summary)
        return summary
    except BaseException as error:
        failure = {
            "schema": "topolab.p17-y-midplane.exposed18-producer-stop.v1",
            "status": "STOP_NO_RETRY",
            "scientific_contract_sha256": contract_sha256,
            "error_type": type(error).__name__,
            "reason": str(error),
            "attempted_rows": attempted,
            "completed_rows": rows,
            "current_row": current,
            "unattempted_rows": len(table) - attempted,
            "current_query_failure": measured.failure,
            "measured_operations": dict(measured.totals),
            "new_arm_operations": added_ops,
            "internal_row_charge_seconds": charge,
            "known_role_charge_lower_bound_seconds": max(
                charge, perf_counter() - started + attempted + 10
            ),
            "secondary_errors": [],
        }
        error.scientific_failure = failure
        try:
            legacy._file(writer, "producer-failure.json", failure)
        except Exception as secondary:
            failure["secondary_errors"].append(
                {"type": type(secondary).__name__, "reason": str(secondary)}
            )
        raise


def produce(contract, consumer, *, contract_sha256, checkpoint, writer, role_root, run_candidate):
    from topolab.experiment import ExperimentCase

    started = perf_counter()
    frozen = (legacy.REPO / "docs/planning/p17_y_midplane_exposed18_e2_contract.json").read_bytes()
    legacy.need(json.loads(frozen) == contract, "E1 contract differs from released bytes")
    identity = hashlib.sha256(frozen).hexdigest()
    legacy.need(
        contract["schema"] == "topolab.p17-exposed18.contract.v1" and contract_sha256 == identity,
        "wrong frozen E1 contract",
    )
    public = contract["public_fixture_only"]
    binding = legacy._scientific_binding(consumer, contract_sha256, public_fixture_only=public)
    legacy.need(
        contract["acquisition"]["version_id"] == binding["version_id"],
        "E1 acquisition version differs",
    )
    table = contract["panel_rows"]
    legacy.need(
        len(table) == 419
        and [x["ordinal"] for x in table] == list(range(1, 420))
        and [x["kind"] for x in table] == ["reference"] * 18 + ["query"] * 401
        and sum(x["method"] in METHODS for x in table) == 59,
        "E1 scientific row table differs",
    )
    cases = [ExperimentCase.model_validate(x) for x in contract["case_definitions"]]
    ids = [x.case_id for x in cases]
    legacy.need(
        ids == [x["case_id"] for x in table[:18]] == sorted(set(ids)), "E1 case order differs"
    )
    checkpoint()
    assets = legacy.load_assets(consumer, contract_sha256, public_fixture_only=public)
    scalars = legacy.load_references(consumer, contract_sha256, ids, public_fixture_only=public)
    summary = _stream(
        {x.case_id: x for x in cases},
        table,
        assets,
        scalars,
        contract=contract,
        contract_sha256=contract_sha256,
        checkpoint=checkpoint,
        writer=writer,
        role_root=Path(role_root),
        run_candidate=run_candidate,
        started=started,
    )
    return {"result": summary, "reader_pending": consumer.lease.pending_return()}
