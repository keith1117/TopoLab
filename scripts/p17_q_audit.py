"""E5-Q only. Reopen one authenticated historical prediction and its new witnesses.

No file lookup, model, weight, solve cache or deployment interface. The caller owns
physical/source custody, the matched historical reference, clocks and role limits.
Malformed evidence stops the reader. Numerical failure is a returned observation.
"""

import hashlib
import math
from pathlib import Path

import numpy as np
import p17_exposed18_independent as e3
import p17_m2_scientific_independent as r5
import p17_slack_audit as slack
import p17_y_midplane_science_audit as a5

from topolab.experiment import PROJECTION_VOLUME_TOLERANCE

require = e3.metrics.require
_PACKET = {
    "schema",
    "method",
    "case_id",
    "seed",
    "fallback",
    "selected_weight_identity",
    "parameter_sha256",
    "weight_sha256",
    "weight_loads",
    "fallback_seconds",
    "measured_operations",
    "first_attempt_seconds",
    "first_attempt_operations",
}
_ATTEMPT = {
    "role",
    "branch",
    "initialization",
    "continuation",
    "legacy_witness",
    "fallback_triggered",
    "outcome",
}
_COUNTS = {"OC_updates", "half_FEM", "full_FEM"}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _clock(x):
    return type(x) is float and math.isfinite(x) and x >= 0


def _header(case, seed, original, packet, sidecar, reference):
    problem = case.problem
    opt = problem.optimization
    grid = tuple(problem.mesh.element_counts)
    require(
        type(seed) is int
        and seed in (17, 29, 43)
        and type(reference) is float
        and math.isfinite(reference)
        and reference > 0
        and grid in (e3.metrics.SMALL, e3.metrics.LARGE)
        and (opt.max_iterations, opt.convergence_tolerance, opt.penalty) == (360, 0.01, 3)
        and problem.initial_density is None,
        "invalid Q case, seed, reference or optimizer",
    )
    shape = (1, *reversed(grid))
    require(
        type(original) is np.ndarray
        and original.dtype == np.dtype("<f4")
        and original.shape == shape
        and original.flags.c_contiguous
        and np.all((original >= 0) & (original <= 1)),
        "expected the original C-order binary32 prediction",
    )
    half = e3.metrics.half_problem(problem)
    active = half and opt.volume_fraction - opt.minimum_density < 2 * opt.move_limit
    require(type(packet) is dict and _PACKET | _ATTEMPT <= packet.keys(), "missing Q fields")
    require(
        packet["schema"] == "topolab.p17-y-midplane.exposed18-query.v1"
        and packet["case_id"] == case.case_id
        and packet["method"] == f"Y/{seed}"
        and type(packet["seed"]) is int
        and packet["seed"] == seed
        and packet["role"] == "candidate"
        and packet["branch"] == ("y_midplane" if half else f"P-keep/{seed}")
        and ("initialization_rule" in packet) is active
        and (type(sidecar) is bytes if half else sidecar is None)
        and packet["selected_weight_identity"] is None
        and packet["weight_sha256"] is packet["parameter_sha256"] is None
        and type(packet["weight_loads"]) is int
        and packet["weight_loads"] == 0,
        "Q route or prediction-only identity differs",
    )
    require(
        _clock(packet["first_attempt_seconds"])
        and packet["first_attempt_seconds"] > 0
        and _clock(packet["fallback_seconds"])
        and type(packet["fallback_triggered"]) is bool
        and packet["fallback_triggered"] is (packet["fallback"] is not None)
        and packet["fallback_triggered"] is (packet["fallback_seconds"] > 0),
        "first and fallback attempts or clocks disagree",
    )
    fields = _PACKET | _ATTEMPT
    if half:
        fields.update(("raw_reduced", "terminal_recheck"))
        require(packet["continuation"] is None, "half solve cannot have P-keep continuation")
    if active:
        fields.add("initialization_rule")
    fields.add("error" if packet["fallback_triggered"] else "own_terminal_metrics")
    require(set(packet) == fields, "unexpected raw evaluate_arm fields")
    return half, active


def _initial(case, packet, original, active):
    init = packet["initialization"]
    require(type(init) is dict and set(init) == slack._INITIAL, "prediction record schema")
    require(
        init["raw_sha256"] == _sha(original.tobytes())
        and type(init["raw_shape"]) is list
        and init["raw_shape"] == list(original.shape)
        and all(type(k) is int for k in init["raw_shape"]),
        "prediction digest or declared dimensions",
    )
    # Compare JSON binary64 words *before* narrowing. Even the inactive D path
    # must reject rounded substitutions and signed-zero changes in the prediction.
    slack._same(init, "raw_density", original)
    if active:
        return slack.check_initial(case, packet, original), packet["initialization_rule"]["alpha"]
    for key in (
        "projected_design_density",
        "projected_physical_density",
        "solver_initial_design_density",
    ):
        slack._vector(init[key], original.size, key)
    initial = a5.check_initial(case, packet, original)
    slack._volume(init["projected_physical_density"], case.problem.optimization.volume_fraction)
    return initial, 1.0


def _terminal(case, witness, reference, budget, continuation_from=None):
    # R5 checks every scalar, re-solves each retained full-grid state, then makes
    # a distinct terminal solve with displacement, reaction and stop checks.
    before = budget.solves
    solved = r5.audit_terminal(
        case,
        witness,
        reference,
        accepted=False,
        budget=budget,
        continuation_from=continuation_from,
    )
    n = len(witness["trace"])
    require(
        budget.solves - before == solved["audit_fem"] == 1 + min(n, 11),
        "full terminal or retained window missed an independent solve",
    )
    return dict(solved, converged=witness["result"]["converged"], updates=n)


def _keep(case, packet, reference, budget):
    c = packet["continuation"]
    require(type(c) is dict and set(c) == {"choice", "before", "after"}, "P-keep evidence")
    first, last = c["before"], c["after"]
    earlier = _terminal(case, first, reference, budget)
    n = earlier["updates"]
    p = case.problem
    # The ordinary convergence audit already verified the physical plateau when
    # the design-change stop did not fire. Even a zero-length polish re-solves.
    polished = (
        tuple(p.mesh.element_counts) == e3.metrics.LARGE
        and p.loads[0].direction == "y"
        and p.optimization.volume_fraction < 0.55
        and earlier["converged"]
        and first["trace"][-1]["density_change"] > 0.01
    )
    extra = min(20, 360 - n) if polished else 0
    require(
        len(last["trace"]) == n + extra
        and r5.canonical(last["trace"][:n]) == r5.canonical(first["trace"]),
        "P-keep continuation prefix or length",
    )
    terminals = {"before": earlier}
    if polished:
        endpoint = _terminal(case, last, reference, budget, continuation_from=n)
        terminals["after"] = endpoint
        overlap = max(0, len(last["result"]["history"]) - extra)
        if overlap:
            require(
                r5.canonical(last["result"]["history"][:overlap])
                == r5.canonical(first["result"]["history"][-overlap:]),
                "continuation changed a retained prefix density",
            )
    else:
        require(r5.canonical(first) == r5.canonical(last), "untriggered polish changed state")
        endpoint = earlier
    saved = polished and extra == 20 and not endpoint["converged"]
    require(
        c["choice"] == ("original" if saved else "endpoint")
        and r5.canonical(packet["legacy_witness"]) == r5.canonical(first if saved else last)
        and (not saved or earlier["volume_error"] <= 0.005),
        "P-keep endpoint selection differs",
    )
    return earlier if saved else endpoint, terminals, polished, extra


def _half(case, packet, sidecar, start, checkpoint):
    raw = packet["raw_reduced"]
    witness = packet["legacy_witness"]
    k = len(witness["trace"])
    require(
        type(raw) is dict
        and set(raw)
        == {
            "path",
            "dtype",
            "field_order",
            "elements",
            "scalar_trace",
            "bytes",
            "sha256",
            "terminal",
        }
        and raw["path"] == "packet.json.density.f64le"
        and type(raw["elements"]) is int
        and raw["elements"] == start.size == 1728
        and type(raw["bytes"]) is int
        and 1 <= k <= 360
        and len(sidecar) == raw["bytes"] == (k + 1) * 3 * start.size * 8
        and type(raw["scalar_trace"]) is list
        and len(raw["scalar_trace"]) == k + 1,
        "reduced sidecar path, schema or dimensions",
    )
    digest = _sha(sidecar)
    require(raw["sha256"] == digest, "reduced sidecar SHA")
    states = np.frombuffer(sidecar, dtype="<f8").reshape(k + 1, 3, start.size)
    fields = {
        "iteration",
        "compliance",
        "full_volume",
        "reduced_volume",
        "filter_max_abs_difference",
    }
    for i, point in enumerate(raw["scalar_trace"]):
        if i % 16 == 0:
            checkpoint()
        if i == 1:
            fields.update(("design_change", "full_physical_change", "reduced_physical_change"))
        require(
            type(point) is dict
            and set(point) == fields
            and type(point["iteration"]) is int
            and all(
                type(point[key]) is float and math.isfinite(point[key])
                for key in fields - {"iteration"}
            ),
            "reduced scalar fields",
        )
    require(
        states[0, 0].tobytes() == start.astype("<f8", copy=False).tobytes()
        and abs(float(states[0, 2].mean()) - case.problem.optimization.volume_fraction)
        <= PROJECTION_VOLUME_TOLERANCE
        and np.allclose(states[:, 2], states[:, 1], rtol=1e-9, atol=0),
        "raw half start, volume or filter agreement",
    )
    # Supply authenticated bytes, never a path to be read. A5 independently checks
    # all design/filter pairs, changes, gains, first stop and both terminal spaces.
    checkpoint()
    report = a5.verify_reduced(
        case, packet, Path("packet.json"), start, checked_sidecar=(sidecar, digest)
    )
    checkpoint()
    reduced = raw["terminal"]
    full = witness["result"]
    reread = packet["terminal_recheck"]
    require(
        set(reduced) == {"compliance", "displacements", "reactions", "converged"}
        and set(reread)
        == {
            "full_compliance",
            "full_FEM",
            "displacement_max_abs_difference",
            "reaction_max_abs_difference",
        }
        and type(reduced["converged"]) is bool
        and type(reduced["compliance"]) is float
        and type(reread["full_compliance"]) is float
        and type(reread["full_FEM"]) is int,
        "terminal reanalysis metadata",
    )
    for key, label in (("displacements", "displacement"), ("reactions", "reaction")):
        x, y = np.asarray(full[key]), np.asarray(reduced[key])
        require(
            x.shape == y.shape
            and x.ndim == 1
            and x.size > 0
            and _clock(reread[label + "_max_abs_difference"])
            and x.dtype == y.dtype == np.dtype("<f8")
            and float(np.max(np.abs(x - y))) == reread[label + "_max_abs_difference"],
            "cross-space terminal residual",
        )
    report.update(
        {
            name: _sha(a.tobytes())
            for name, a in zip(("S_x", "S_H_S_x", "H_S_x"), states[0], strict=True)
        }
    )
    return report


def _certificate(row, solved, *, fallback=False):
    valid = solved["converged"] and solved["volume_error"] <= 0.005
    require(
        row["fallback_triggered"] is (not valid and not fallback)
        and ("own_terminal_metrics" in row) is valid
        and ("error" in row) is (not valid),
        "fallback must depend only on the local certificate",
    )
    if valid:
        expected = dict(
            iterations=solved["updates"],
            final_compliance=row["legacy_witness"]["result"]["compliance"],
            physical_volume_error=solved["volume_error"],
        )
        require(
            row["outcome"] == "TERMINAL_FOR_INDEPENDENT_REVIEW"
            and r5.canonical(row["own_terminal_metrics"]) == r5.canonical(expected),
            "own terminal metrics differ",
        )
    else:
        expected = dict(converged=solved["converged"], volume_error=solved["volume_error"])
        require(
            row["outcome"] == ("INDETERMINATE" if fallback else "FALLBACK_TRIGGERED")
            and r5.canonical(row["error"]) == r5.canonical(expected),
            "failed own certificate",
        )
    return valid


def _count(actual, expected):
    require(
        type(actual) is dict
        and set(actual) == _COUNTS
        and all(type(x) is int and x >= 0 for x in actual.values())
        and actual == expected,
        "witnessed FEM or update census differs",
    )


def verify(case, seed, original, packet, sidecar, reference, checkpoint):
    """Review one E5-Q development row from its separately authenticated inputs."""
    checkpoint()
    half, active = _header(case, seed, original, packet, sidecar, reference)
    start, alpha = _initial(case, packet, original, active)
    checkpoint()
    budget = e3.NewRowBudget(checkpoint)
    details = dict(sidecar_sha256=None, raw_states=None, first_physical_stop=None)
    if half:
        details.update(_half(case, packet, sidecar, start, checkpoint))
        first = _terminal(case, packet["legacy_witness"], reference, budget)
        terminals = {"half_full_terminal": first}
        polished, extra = False, 0
        work = first["updates"]
    else:
        first, terminals, polished, extra = _keep(case, packet, reference, budget)
        work = terminals["before"]["updates"] + extra
    own_valid = _certificate(packet, first)
    counts = dict(
        OC_updates=work,
        half_FEM=work + 1 if half else 0,
        full_FEM=1 if half else work + 1 + int(polished) + int(own_valid),
    )
    _count(packet["first_attempt_operations"], counts)
    fallback = packet["fallback"]
    again = passed = drift = fallback_valid = None
    if fallback is not None:
        require(
            type(fallback) is dict
            and set(fallback) in (_ATTEMPT | {"own_terminal_metrics"}, _ATTEMPT | {"error"})
            and fallback["role"] == "reference"
            and fallback["branch"] == "uniform"
            and fallback["continuation"] is None
            and fallback["fallback_triggered"] is False,
            "fallback must be a new full uniform attempt",
        )
        checkpoint()
        slack.check_initial(case, fallback)
        again = _terminal(case, fallback["legacy_witness"], reference, budget)
        terminals["fallback"] = again
        fallback_valid = _certificate(fallback, again, fallback=True)
        drift = abs(again["compliance"] - reference) / reference
        passed = bool(
            again["quality_passed"] and abs(again["compliance"] - reference) <= 1e-9 * reference
        )
        counts["OC_updates"] += again["updates"]
        counts["full_FEM"] += again["updates"] + 1 + int(fallback_valid)
    _count(packet["measured_operations"], counts)
    require(
        0 < budget.solves <= 48
        and not budget.operations
        and 0 < counts["full_FEM"] + counts["half_FEM"] <= 726
        and counts["OC_updates"] <= 720,
        "Q producer or independent work cap",
    )
    ratio, tier = e3.metrics.physical_quality(
        first["compliance"], reference, first["converged"], first["volume_error"]
    )
    decision = a5.first_attempt_decision(
        first["compliance"], reference, first["converged"], first["volume_error"], not own_valid
    )
    checkpoint()
    return dict(
        **details,
        case_id=case.case_id,
        seed=seed,
        method=packet["method"],
        branch=packet["branch"],
        active=active,
        alpha=alpha,
        raw_sha256=_sha(original.tobytes()),
        initial_sha256=_sha(start.astype("<f8", copy=False).tobytes()),
        first_compliance=first["compliance"],
        terminal_compliance=first["compliance"],
        reference_compliance=reference,
        first_ratio=ratio,
        physical_tier=tier,
        quality_band=decision["quality_band"],
        status=decision["status"],
        first_converged=first["converged"],
        first_volume_error=first["volume_error"],
        attempt_accepted=tier != "failed",
        fallback_occurred=fallback is not None,
        fallback_passed=passed,
        fallback_reference_relative_error=drift,
        fallback_local_certificate=fallback_valid,
        fallback_independent_terminal=again,
        first_updates=first["updates"],
        selected_updates=first["updates"],
        first_attempt_OC_updates=work,
        first_attempt_operations=packet["first_attempt_operations"].copy(),
        total_OC_updates=counts["OC_updates"],
        measured_operations=counts,
        selection=None if half else packet["continuation"]["choice"],
        polish_triggered=polished,
        polish_updates=extra,
        first_attempt_seconds=packet["first_attempt_seconds"],
        fallback_seconds=packet["fallback_seconds"],
        independent_FEM=budget.solves,
        independent_terminals=terminals,
        all_reduced_states_checked=half,
        whole_trajectory_replayed=False,
    )
