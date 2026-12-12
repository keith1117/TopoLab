"""Q verifier tests on synthetic packets, fake filters and a counted mock FEM only."""

import hashlib
import math
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

_path = sys.path.copy()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    import p17_q_audit as q
finally:
    sys.path[:] = _path

ORIGINAL_RATIO_LIMIT = 1.001
ENGINEERING_RATIO_LIMIT = 1.0025
VOLUME_LIMIT = 0.005
CONVERGENCE_TOLERANCE = 0.01
REFERENCE_DRIFT_LIMIT = 1e-9


@pytest.fixture(autouse=True)
def calls(monkeypatch):
    records = []
    # No model, projection kernel, numerical reanalysis or file access in this suite.
    for mod in (q.slack, q.a5):
        monkeypatch.setattr(mod, "generate_structured_hex8", lambda *a, **kw: None)
        monkeypatch.setattr(mod, "build_density_filter", lambda *a: None)
        monkeypatch.setattr(mod, "apply_density_filter", lambda _, x: x)
        monkeypatch.setattr(
            mod,
            "project_design_density",
            lambda _, raw: SimpleNamespace(
                design_density=raw.ravel().astype("<f8"), physical_density=raw.ravel().astype("<f8")
            ),
        )

    def forbid(*args, **kwargs):
        pytest.fail("must use supplied, authenticated bytes")

    monkeypatch.setattr(q.a5, "read", forbid)

    def solve(case, witness, reference, *, accepted, budget, continuation_from):
        assert accepted is False
        n = len(witness["trace"])
        count = 1 + min(n, 11)
        for _ in range(count):
            budget.before("terminal_and_windows")
        records.append((budget, n, continuation_from))
        result = witness["result"]
        compliance = result["compliance"]
        error = abs(result["physical_density"][0] - case.problem.optimization.volume_fraction)
        return dict(
            audit_fem=count,
            compliance=compliance,
            volume_error=error,
            quality_passed=(
                result["converged"]
                and error <= VOLUME_LIMIT
                and compliance <= ORIGINAL_RATIO_LIMIT * reference
            ),
            whole_trajectory_replayed=False,
        )

    monkeypatch.setattr(q.r5, "audit_terminal", solve)
    return records


def _grid(half, volume, large):
    counts = (24, 12, 6) if large or half else (12, 6, 3)
    nx, ny, _ = counts
    opt = SimpleNamespace(
        volume_fraction=volume,
        minimum_density=1 / 32,
        move_limit=1 / 8,
        penalty=3.0,
        max_iterations=360,
        convergence_tolerance=CONVERGENCE_TOLERANCE,
        filter_radius=1.0,
    )
    load = SimpleNamespace(
        kind="point", direction="y", node=(nx + 1) * (ny // 2 - int(not half)) + nx
    )
    p = SimpleNamespace(
        initial_density=None,
        optimization=opt,
        loads=[load],
        supports=[],
        mesh=SimpleNamespace(element_counts=counts, lengths=counts),
    )
    return SimpleNamespace(case_id="artificial", problem=p)


def _prediction(case):
    shape = (1, *reversed(case.problem.mesh.element_counts))
    field = np.full(shape, case.problem.optimization.volume_fraction, dtype="<f4")
    x = field.ravel().tolist()
    return field, dict(
        raw_density=x.copy(),
        raw_shape=list(shape),
        raw_sha256=hashlib.sha256(field.tobytes()).hexdigest(),
        projected_design_density=x.copy(),
        projected_physical_density=x.copy(),
        solver_initial_design_density=x.copy(),
    )


def _witness(n, volume, compliance=1.0, converged=True, change=0.0):
    trace = [
        dict(iteration=i + 1, volume_fraction=volume, compliance=compliance, density_change=change)
        for i in range(n)
    ]
    history = [dict(row, design_density=[volume], physical_density=[volume]) for row in trace[-11:]]
    result = dict(
        design_density=[volume],
        physical_density=[volume],
        compliance=compliance,
        converged=converged,
        history=history,
        displacements=[0.0],
        reactions=[0.0],
    )
    return dict(witness_version="topolab.b3.query-state.v1", trace=trace, result=result)


def _cert(witness):
    return dict(
        iterations=len(witness["trace"]),
        final_compliance=witness["result"]["compliance"],
        physical_volume_error=0.0,
    )


def _build(*, half=False, volume=0.5, large=False, seed=17, compliance=1.0):
    case = _grid(half, volume, large)
    original, init = _prediction(case)
    size = original.size
    witness = _witness(1, volume, compliance)
    counts = dict(OC_updates=1, full_FEM=1 if half else 3, half_FEM=2 if half else 0)
    continuation = (
        None if half else dict(choice="endpoint", before=witness, after=deepcopy(witness))
    )
    p = dict(
        schema="topolab.p17-y-midplane.exposed18-query.v1",
        case_id=case.case_id,
        role="candidate",
        seed=seed,
        method=f"Y/{seed}",
        branch="y_midplane" if half else f"P-keep/{seed}",
        initialization=init,
        legacy_witness=witness,
        continuation=continuation,
        weight_loads=0,
        selected_weight_identity=None,
        parameter_sha256=None,
        weight_sha256=None,
        first_attempt_seconds=0.1,
        fallback_seconds=0.0,
        fallback=None,
        fallback_triggered=False,
        outcome="TERMINAL_FOR_INDEPENDENT_REVIEW",
        own_terminal_metrics=_cert(witness),
        first_attempt_operations=counts.copy(),
        measured_operations=counts.copy(),
    )
    sidecar = None
    if half:
        if volume < 0.28125:
            p["initialization_rule"] = dict(
                version="p17.y-slack.v1",
                alpha=(0.125 / 4) / (1 - volume),
                blended_design_density=[volume] * size,
                blended_physical_density=[volume] * size,
            )
        sidecar = np.full((2, 3, size), volume, dtype="<f8").tobytes()
        first = dict(
            iteration=0,
            compliance=compliance,
            full_volume=volume,
            reduced_volume=volume,
            filter_max_abs_difference=0.0,
        )
        last = dict(
            first,
            iteration=1,
            design_change=0.0,
            full_physical_change=0.0,
            reduced_physical_change=0.0,
        )
        witness["result"]["history"][0].update(
            design_density=[volume] * size, physical_density=[volume] * size
        )
        witness["result"].update(design_density=[volume] * size, physical_density=[volume] * size)
        p["raw_reduced"] = dict(
            path="packet.json.density.f64le",
            dtype="<f8",
            elements=size,
            sha256=hashlib.sha256(sidecar).hexdigest(),
            bytes=len(sidecar),
            field_order=["design", "reduced_physical", "full_filtered_physical"],
            scalar_trace=[first, last],
            terminal=dict(
                compliance=compliance, displacements=[0.0], reactions=[0.0], converged=True
            ),
        )
        p["terminal_recheck"] = dict(
            full_compliance=compliance,
            full_FEM=1,
            displacement_max_abs_difference=0.0,
            reaction_max_abs_difference=0.0,
        )
    return dict(
        case=case,
        seed=seed,
        original=original,
        packet=p,
        sidecar=sidecar,
        reference=1.0,
        checkpoint=lambda: None,
    )


def _fallback(a, failed=False):
    p = a["packet"]
    p.pop("own_terminal_metrics")
    p.update(
        outcome="FALLBACK_TRIGGERED",
        fallback_triggered=True,
        fallback_seconds=0.02,
        error=dict(converged=False, volume_error=0.0),
    )
    n = 360 if failed else 1
    again = _witness(n, 0.5, converged=not failed)
    f = dict(
        role="reference",
        branch="uniform",
        continuation=None,
        initialization=_prediction(a["case"])[1],
        legacy_witness=again,
        fallback_triggered=False,
    )
    if failed:
        f.update(outcome="INDETERMINATE", error=dict(converged=False, volume_error=0.0))
    else:
        f.update(outcome="TERMINAL_FOR_INDEPENDENT_REVIEW", own_terminal_metrics=_cert(again))
    p["fallback"] = f
    p["measured_operations"] = p["first_attempt_operations"].copy()
    p["measured_operations"]["OC_updates"] += n
    p["measured_operations"]["full_FEM"] += n + 1 + int(not failed)


def _polish(n, selected, complete=True):
    a = _build(large=True)
    p = a["packet"]
    first = _witness(n, 0.5, change=0.02)
    k = min(n + 20, 360)
    last = _witness(k, 0.5, change=0.02, converged=complete)
    chosen = first if selected == "original" else last
    p.update(
        continuation=dict(before=first, after=last, choice=selected),
        legacy_witness=deepcopy(chosen),
        own_terminal_metrics=_cert(chosen),
    )
    ops = dict(OC_updates=k, half_FEM=0, full_FEM=k + 2 + int(chosen["result"]["converged"]))
    p.update(first_attempt_operations=ops, measured_operations=ops.copy())
    return a


@pytest.mark.parametrize("seed", [17, 29, 43])
@pytest.mark.parametrize(
    ("ratio", "tier"),
    [
        (ORIGINAL_RATIO_LIMIT, "original"),
        (ENGINEERING_RATIO_LIMIT, "engineering_band"),
        (math.nextafter(ENGINEERING_RATIO_LIMIT, 2.0), "failed"),
    ],
)
def test_unrounded_first_comparison(seed, ratio, tier):
    a = _build(seed=seed, compliance=ratio)
    r = q.verify(**a)
    assert r["first_compliance"] == r["first_ratio"] == ratio
    assert r["physical_tier"] == tier and r["attempt_accepted"] is (tier != "failed")
    assert not r["fallback_occurred"] and r["fallback_passed"] is None
    assert r["independent_FEM"] == 2 and r["branch"] == f"P-keep/{seed}"


@pytest.mark.parametrize("volume", [0.25, 0.28125, 0.5])
def test_active_and_threshold(volume):
    a = _build(half=True, volume=volume)
    r = q.verify(**a)
    assert r["active"] is (volume == 0.25)
    assert (r["alpha"] < 1) == r["active"]
    assert r["sidecar_sha256"] == hashlib.sha256(a["sidecar"]).hexdigest()
    assert r["raw_states"] == 2 and r["first_physical_stop"] == 1
    assert r["S_x"] == r["initial_sha256"] == r["S_H_S_x"] == r["H_S_x"]


@pytest.mark.parametrize(
    "fault",
    [
        "hash",
        "bytes",
        "order",
        "scalar",
        "terminal",
        "reaction",
        "filter",
        "changed_start",
        "truncated",
        "missing",
        "rule",
        "unknown_field",
    ],
)
def test_reject_damaged_half_evidence(fault):
    a = _build(half=True, volume=0.25)
    p = a["packet"]
    raw = p["raw_reduced"]
    if fault == "hash":
        raw["sha256"] = "e" * 64
    if fault == "bytes":
        raw["bytes"] += 1
    if fault == "order":
        raw["field_order"].reverse()
    if fault == "scalar":
        raw["scalar_trace"][1]["full_physical_change"] = 0.02
    if fault == "terminal":
        raw["terminal"]["compliance"] = 12.0
    if fault == "reaction":
        p["terminal_recheck"]["reaction_max_abs_difference"] = 0.03
    if fault in ("changed_start", "filter"):
        values = np.frombuffer(a["sidecar"], "<f8").copy().reshape(2, 3, -1)
        values[0, 0 if fault == "changed_start" else 1, 0] = 0.26
        a["sidecar"] = values.tobytes()
        raw["sha256"] = hashlib.sha256(a["sidecar"]).hexdigest()
    if fault == "truncated":
        a["sidecar"] = a["sidecar"][:-8]
    if fault == "missing":
        a["sidecar"] = None
    if fault == "rule":
        p.pop("initialization_rule")
    if fault == "unknown_field":
        raw["raw_other"] = True
    with pytest.raises(ValueError):
        q.verify(**a)


@pytest.mark.parametrize(
    "fault",
    [
        "weight",
        "seed",
        "dtype",
        "case",
        "unknown",
        "model",
        "rule",
        "digest",
        "field",
        "shape",
        "count_bool",
        "count",
        "clock",
        "quality_fallback",
        "original",
        "inactive_sidecar",
        "reference",
        "settings",
        "metrics",
        "outcome",
    ],
)
def test_prediction_only_and_counts(fault):
    a = _build()
    p = a["packet"]
    if fault == "weight":
        p["selected_weight_identity"] = {"seed": 17}
    if fault == "seed":
        a["seed"] = 29
    if fault == "dtype":
        a["original"] = a["original"].astype("<f8")
    if fault == "case":
        p["case_id"] = "other"
    if fault == "unknown":
        p["deployment"] = True
    if fault == "model":
        p["weight_loads"] = False
    if fault == "rule":
        p["initialization_rule"] = {"version": "p17.y-slack.v1", "alpha": 1.0}
    if fault == "digest":
        p["initialization"]["raw_sha256"] = "0" * 64
    if fault == "field":
        p["initialization"]["raw_density"][0] = math.nextafter(0.5, 1.0)
    if fault == "shape":
        a["original"] = a["original"].ravel()
    if fault == "count_bool":
        p["first_attempt_operations"]["OC_updates"] = True
    if fault == "count":
        p["measured_operations"]["full_FEM"] += 1
    if fault == "clock":
        p["first_attempt_seconds"] = float("inf")
    if fault == "quality_fallback":
        _fallback(a)
    if fault == "original":
        a["original"].flat[0] = np.nan
    if fault == "inactive_sidecar":
        a["sidecar"] = b""
    if fault == "reference":
        a["reference"] = 0.0
    if fault == "settings":
        a["case"].problem.optimization.max_iterations = 359
    if fault == "metrics":
        p["own_terminal_metrics"]["iterations"] = True
    if fault == "outcome":
        p["outcome"] = "INDETERMINATE"
    with pytest.raises(ValueError):
        q.verify(**a)


def test_restored_endpoint_costs_all_work(calls):
    a = _polish(42, "original", complete=False)
    r = q.verify(**a)
    assert r["polish_updates"] == 20 and r["first_updates"] == 42
    assert r["first_attempt_OC_updates"] == r["total_OC_updates"] == 62
    assert r["selection"] == "original" and r["independent_FEM"] == 24
    assert [tuple(x[1:]) for x in calls] == [(42, None), (62, 42)]


@pytest.mark.parametrize("n", [353, 360])
@pytest.mark.parametrize("failed", [True, False])
def test_incomplete_polish_pays_full_fallback(n, failed, calls):
    a = _polish(n, "endpoint", complete=False)
    _fallback(a, failed)
    r = q.verify(**a)
    assert r["polish_triggered"] and r["polish_updates"] == 360 - n
    assert r["first_attempt_OC_updates"] == 360 and r["total_OC_updates"] == (
        720 if failed else 361
    )
    assert r["status"] == "REJECT_FALLBACK_TRIGGERED" and not r["attempt_accepted"]
    assert r["fallback_passed"] is (not failed)
    assert r["independent_FEM"] == (36 if failed else 26)
    assert [x[2] for x in calls] == [None, n, None]


@pytest.mark.parametrize(
    "fault", ["wrong_selection", "prefix", "history", "missing_fallback", "fallback_charge"]
)
def test_reject_continuation_or_fallback_substitution(fault):
    a = _polish(354, "endpoint", complete=False)
    _fallback(a)
    p = a["packet"]
    if fault == "wrong_selection":
        p["continuation"]["choice"] = "original"
    if fault == "prefix":
        p["continuation"]["after"]["trace"][0]["compliance"] = 3.0
    if fault == "history":
        p["continuation"]["after"]["result"]["history"][0]["design_density"] = [0.51]
    if fault == "missing_fallback":
        p["fallback"] = None
    if fault == "fallback_charge":
        p["measured_operations"]["OC_updates"] -= 1
    with pytest.raises(ValueError):
        q.verify(**a)


def test_each_row_owns_its_budget_and_repeats_the_audit(calls):
    a = _build()
    q.verify(**a)
    q.verify(**a)
    assert len(calls) == 2 and calls[0][0] is not calls[1][0]


def test_resource_guard_failure_propagates():
    def stop():
        raise TimeoutError("stopped Q")

    a = _build()
    with pytest.raises(TimeoutError, match="stopped Q"):
        q.verify(**dict(a, checkpoint=stop))


def test_endpoint_and_restored_witness_have_different_lengths():
    a = _polish(42, "endpoint", complete=True)
    record = q.verify(**a)
    assert record["polish_updates"] == 20 and record["selected_updates"] == 62
    assert record["first_attempt_OC_updates"] == 62
    assert set(record["independent_terminals"]) == {"before", "after"}
    assert record["attempt_accepted"] and not record["fallback_occurred"]


def test_converged_volume_failure_also_triggers_fallback():
    a = _build()
    p = a["packet"]
    for w in (p["legacy_witness"], p["continuation"]["after"]):
        w["result"]["physical_density"] = [0.5078125]
    p["first_attempt_operations"]["full_FEM"] = 2
    _fallback(a)
    p["error"] = {"converged": True, "volume_error": 0.0078125}
    record = q.verify(**a)
    assert record["first_converged"] and not record["attempt_accepted"]
    assert record["first_volume_error"] == 0.0078125
    assert record["fallback_occurred"] and record["fallback_passed"]
    assert record["measured_operations"] == dict(OC_updates=2, full_FEM=5, half_FEM=0)


def test_fallback_reference_drift_is_distinct_from_local_validity():
    a = _polish(350, "endpoint", complete=False)
    _fallback(a)
    f = a["packet"]["fallback"]
    f["legacy_witness"]["result"]["compliance"] = 1.00001
    f["own_terminal_metrics"]["final_compliance"] = 1.00001
    r = q.verify(**a)
    assert r["fallback_local_certificate"] and not r["fallback_passed"]
    assert r["fallback_reference_relative_error"] > REFERENCE_DRIFT_LIMIT
    assert not r["attempt_accepted"]


def test_wrong_active_coefficient_and_disguised_weight():
    a = _build(half=True, volume=0.25)
    a["packet"]["initialization_rule"]["alpha"] = 1.0
    with pytest.raises(ValueError):
        q.verify(**a)
    a = _polish(350, "endpoint", complete=False)
    _fallback(a)
    a["packet"]["fallback"]["weight_sha256"] = "1" * 64
    with pytest.raises(ValueError):
        q.verify(**a)


def test_reject_unchanged_state_after_first_stop():
    a = _build(half=True, volume=0.25)
    p = a["packet"]
    raw = p["raw_reduced"]
    raw["scalar_trace"].append(dict(raw["scalar_trace"][-1], iteration=2))
    witness = p["legacy_witness"]
    witness["trace"].append(dict(witness["trace"][-1], iteration=2))
    history = witness["result"]["history"]
    history.append(dict(history[-1], iteration=2))
    a["sidecar"] += a["sidecar"][: len(a["sidecar"]) // 2]
    raw["sha256"] = hashlib.sha256(a["sidecar"]).hexdigest()
    raw["bytes"] = len(a["sidecar"])
    with pytest.raises(ValueError, match="continued after"):
        q.verify(**a)


def test_fem_census_cannot_be_claimed_without_charging(monkeypatch):
    def omitted(*args, **kwargs):
        return dict(audit_fem=2)

    monkeypatch.setattr(q.r5, "audit_terminal", omitted)
    with pytest.raises(ValueError, match="missed an independent solve"):
        q.verify(**_build())


def test_independent_guard_applies_before_every_counted_fem(monkeypatch):
    def exhaustion(*args, budget, **kwargs):
        for _ in range(49):
            budget.before("terminal_and_windows")
        pytest.fail("exceeded local audit cap")

    monkeypatch.setattr(q.r5, "audit_terminal", exhaustion)
    with pytest.raises(ValueError, match="independent FEM cap"):
        q.verify(**_build())
