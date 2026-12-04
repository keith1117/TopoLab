"""Control-flow checks for the E1 producer; no model, scientific data or FEM is used."""

import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from time import monotonic, perf_counter
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import p17_exposed18_arm as arm
    import p17_exposed18_producer as producer

    return arm, producer


def test_public_weight_isolation_and_fresh_fallback(modules, monkeypatch, tmp_path):
    arm, _ = modules
    calls = []

    def fake_compute(problem, packet, progress, *, role, seed, load_model, output):
        calls.append((role, seed, load_model))
        packet["outcome"] = (
            "FALLBACK_TRIGGERED" if len(calls) == 1 else "TERMINAL_FOR_INDEPENDENT_REVIEW"
        )
        packet["fallback_triggered"] = len(calls) == 1

    monkeypatch.setattr(arm, "compute_first", fake_compute)
    monkeypatch.setattr(arm, "count_operations", lambda *_: nullcontext())
    case = SimpleNamespace(case_id="public", problem=object())
    with pytest.raises(PermissionError):
        arm.evaluate_arm(case, "uniform-y-midplane", object(), tmp_path, lambda: None)
    with pytest.raises(PermissionError):
        arm.evaluate_arm(case, "Y/17", None, tmp_path, lambda: None)
    packet = arm.evaluate_arm(case, "uniform-y-midplane", None, tmp_path, lambda: None)
    assert calls == [("half-uniform", None, None), ("reference", None, None)]
    assert packet["weight_loads"] == 0
    assert packet["fallback"]["outcome"] == "TERMINAL_FOR_INDEPENDENT_REVIEW"
    assert packet["first_attempt_seconds"] > 0 and packet["fallback_seconds"] > 0


def test_all_registered_rows_billed_once_through_write(modules, monkeypatch, tmp_path):
    _, producer = modules
    c = json.loads((ROOT / "docs/planning/p17_y_midplane_exposed18_e2_contract.json").read_bytes())
    rows = c["panel_rows"]
    cases = {r["case_id"]: SimpleNamespace(case_id=r["case_id"]) for r in rows}
    assets = SimpleNamespace(
        models={},
        identities={},
        metadata={},
        row_setup_counts={},
        load_for_row=lambda *_: ({}, None, {}),
    )

    class Query:
        def __init__(self, *_, **kwargs):
            self.totals = {"FEM": 0}
            self.fem_cap = 254808
            self.failure = None

        def evaluate(self, case, method, reference, *, phase):
            assert (phase == "query") == (reference == 1)
            return {
                "attempt": {
                    "succeeded": True,
                    "phase_witness": None,
                    "legacy_witness": {"result": {"compliance": 1}},
                },
                "fallback": None,
                "phase": phase,
                "case_id": case.case_id,
                "method": method,
            }

    monkeypatch.setattr(producer.legacy, "MeasuredQueries", Query)
    isolated = []

    def fake_arm(case, expected, *_):
        method = expected["method"]
        isolated.append((case.case_id, method))
        start = monotonic()
        if method == "uniform":
            packet = Query().evaluate(case, method, 1.0, phase="query")
            packet["measured_operations"] = {"FEM": 1}
        else:
            packet = {
                "legacy_witness": {"result": {"compliance": 1}},
                "fallback_triggered": False,
                "fallback": None,
                "measured_operations": {"half_FEM": 0, "full_FEM": 0, "OC_updates": 0},
                "weight_loads": 0,
            }
        packet.update(arm_runtime={"start": start, "end": monotonic()}, cold_start_seconds=0.0)
        return packet

    monkeypatch.setattr(producer, "arm_packet", fake_arm)
    outputs = {}

    def writer(key, value):
        assert key not in outputs
        raw = producer.legacy.canonical(value)
        outputs[key] = json.loads(raw)
        return {"path": key, "byte_size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    result = producer._stream(
        cases,
        rows,
        assets,
        dict.fromkeys(cases, 1),
        contract=c,
        contract_sha256="f" * 64,
        checkpoint=lambda: None,
        writer=writer,
        role_root=tmp_path,
        run_candidate=None,
        started=perf_counter(),
    )
    assert result["attempted_rows"] == len(result["rows"]) == 419
    assert len(isolated) == 77 and sum(method == "uniform" for _, method in isolated) == 18
    assert result["measured_operations"]["FEM"] == 18
    previous = 0.0
    for want, actual in zip(rows, result["rows"], strict=True):
        cost = outputs[actual["cost"]["path"]]
        assert cost["writer_receipt"] == actual["packet"]
        assert (
            previous
            <= cost["row_start_monotonic_seconds"]
            <= cost["packet_writer_return_monotonic_seconds"]
        )
        previous = cost["packet_writer_return_monotonic_seconds"]
        assert want["ordinal"] == actual["panel_ordinal"] == cost["panel_ordinal"]
        assert (want["kind"], want["case_id"], want["method"]) == (
            actual["phase"],
            actual["case_id"],
            actual["method"],
        )
        assert cost["charged_seconds"] == cost["through_actual_packet_writer_return_seconds"] + 1
    assert result["internal_row_charge_seconds"] == sum(
        r["charged_seconds"] for r in result["rows"]
    )


def test_selected_view_checks_bytes_and_does_not_substitute_specialist(modules):
    _, producer = modules
    p = {"family": "P", "seed": 43, "checkpoint_sha256": hashlib.sha256(b"frozen").hexdigest()}
    assets = SimpleNamespace(
        identities={("P", 43): p, ("S", 43): {}},
        row_buffers={"checkpoints/P-43.safetensors": b"frozen"},
    )
    assert producer.arm_checkpoint_view(assets, "Y/43") == (b"frozen", p)
    assert producer.arm_checkpoint_view(None, "uniform-y-midplane") is None
    assets.row_buffers["checkpoints/P-43.safetensors"] += b"x"
    with pytest.raises(ValueError, match="buffer changed"):
        producer.arm_checkpoint_view(assets, "Y/43")


def test_optimized_full_uniform_receives_only_current_problem(modules, tmp_path):
    arm, producer = modules
    case = SimpleNamespace(case_id="synthetic-case")
    received = []

    def runner(problem, method, view, directory):
        received.append((problem, method, view, directory))
        return {
            "packet": {
                "schema": arm.UNIFORM_SCHEMA,
                "case_id": problem.case_id,
                "method": method,
                "route": "baseline",
                "dispatched_method": "uniform",
                "weight_loads": 0,
                "fallback": None,
                "selected_weight_identity": None,
                "wall_seconds": 1.0,
                "charged_seconds": 2.0,
                "worker_ready_monotonic_seconds": 11.0,
            },
            "sidecar_file": None,
            "packet_file": {"sha256": "a" * 64},
            "receipt": {"start": 10.0, "end": 13.0},
        }

    row = producer.arm_packet(
        case, {"method": "uniform", "expected_route": "legacy"}, 1, None, runner, tmp_path
    )
    assert received == [(case, "uniform", None, tmp_path / "rows/arms/001")]
    assert row["cold_start_seconds"] == row["worker_wall_seconds"] == 1.0
    assert row["worker_charged_seconds"] == 2.0


def test_worker_keeps_existing_lower_file_limit(modules, monkeypatch):
    arm, _ = modules
    imposed = []
    monkeypatch.setattr(arm.resource, "getrlimit", lambda _: (1234, arm.resource.RLIM_INFINITY))
    monkeypatch.setattr(arm.resource, "setrlimit", lambda _, bounds: imposed.append(bounds))
    with pytest.raises(SystemExit):
        arm.main(["--help"])
    assert imposed == [(1234, 16 * 1024**2)]
