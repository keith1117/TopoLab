"""One-case scientific review. A reference pass is bound before candidate release."""

import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import resource
import stat
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from topolab.experiment import ExperimentCase, project_design_density  # noqa: E402
from topolab.mesh import generate_structured_hex8  # noqa: E402
from topolab.problem import TopologyProblem  # noqa: E402
from topolab.simp import apply_density_filter, build_density_filter  # noqa: E402

WEIGHT = "4473bedccc8cdacb5e9a4c61ff071125bf006f81fe6ba9b715d8926d7e0cef4e"
R5_CONTRACT = "dc658f4ef38d9af93b6dd0bc80f7eb29986c5e3a967fa0851cd09156e88c2b6d"
METHODS = {"ordinary": "plain-P/17", "h": "H/17", "keep": "P-keep/17", "uniform": "uniform"}
RSS_LIMIT = 4 * 1024**3


def require(test, message):
    if not test:
        raise ValueError(message)


def read(path, limit=32 * 1024**2):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        st = os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and 0 < st.st_size <= limit, "invalid input size/type")
        buf = f.read(limit + 1)
        require(len(buf) == st.st_size, "input changed during read")
        return buf, hashlib.sha256(buf).hexdigest()


def document(path, limit=32 * 1024**2):
    buf, digest = read(path, limit)
    return json.loads(buf), digest


def close_ratio(actual, expected):
    return bool(np.isclose(actual, expected, rtol=1e-9, atol=0))


def pair_average(v):
    shaped = np.asarray(v, dtype=np.float64).reshape(6, 12, 24)
    return (0.5 * (shaped + shaped[:, ::-1])).ravel()


def r5_terminal():
    path = Path(__file__).with_name("p17_m2_scientific_independent.py")
    spec = importlib.util.spec_from_file_location("p17_r5_independent_replay", path)
    require(spec and spec.loader, "missing R5 terminal checker")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.audit_terminal


def control(manifest, root, key, case_id):
    path = root / manifest["paths"][key]
    row, sha = document(path)
    require(sha == manifest["sha256"][key] and row["case_id"] == case_id, "R5 control binding")
    if key == "reference":
        require(
            row["method"] == "uniform"
            and row["phase"] == "reference"
            and row["attempt_accepted"] is True
            and row["fallback_occurred"] is False,
            "R5 reference predicate",
        )
        require(
            math.isfinite(row["terminal_compliance"]) and row["terminal_compliance"] > 0,
            "invalid R5 uniform",
        )
    else:
        require(
            row["scientific_contract_sha256"] == R5_CONTRACT
            and row["phase"] == "query"
            and row["method"] == METHODS[key]
            and row["software_only"] is False,
            "R5 control identity",
        )
    return row


def check_initial(case, row, old_raw=None):
    p = case.problem
    nx, ny, nz = p.mesh.element_counts
    init = row["initialization"]
    shape = (1, nz, ny, nx)
    raw = np.asarray(init["raw_density"], dtype=np.float32).reshape(shape)
    expected = (
        np.full(shape, p.optimization.volume_fraction, dtype=np.float32)
        if old_raw is None
        else np.asarray(old_raw, dtype=np.float32).reshape(shape)
    )
    require(
        tuple(init["raw_shape"]) == shape
        and np.array_equal(raw, expected)
        and np.array_equal(init["raw_density"], raw.ravel()),
        "raw initialized field",
    )
    require(
        hashlib.sha256(raw.astype("<f4").tobytes()).hexdigest() == init["raw_sha256"],
        "raw initialization SHA",
    )
    projected = project_design_density(case, raw)
    require(
        np.array_equal(init["projected_design_density"], projected.design_density)
        and np.array_equal(init["projected_physical_density"], projected.physical_density),
        "P/17 or uniform projection",
    )
    design = projected.design_density
    if row["branch"] == "y_midplane":
        design = pair_average(design)
    require(np.array_equal(init["solver_initial_design_density"], design), "solver start")
    return design


def verify_reduced(case, cand, output, initial, *, checked_sidecar=None):
    p = case.problem
    opt = p.optimization
    evidence = cand["raw_reduced"]
    fixture = cand["legacy_witness"]
    hist = fixture["result"]["history"]
    trace = evidence["scalar_trace"]
    k = len(fixture["trace"])
    require(
        len(trace) == k + 1
        and 1 <= k <= 360
        and evidence["dtype"] == "<f8"
        and evidence["elements"] == 1728
        and evidence["field_order"] == ["design", "reduced_physical", "full_filtered_physical"],
        "raw reduced dimensions",
    )
    path = output.with_suffix(output.suffix + ".density.f64le")
    require(evidence["path"] == path.name, "sidecar name")
    if checked_sidecar is None:
        data, sha = read(path, (360 + 1) * 3 * 1728 * 8)
    else:
        data, sha = checked_sidecar
    require(
        len(data) == evidence["bytes"] == len(trace) * 3 * 1728 * 8 and sha == evidence["sha256"],
        "complete per-step sidecar",
    )
    values = np.frombuffer(data, dtype="<f8").reshape(len(trace), 3, 1728)
    require(np.isfinite(values).all() and np.array_equal(initial, values[0, 0]), "initial sidecar")
    mesh = generate_structured_hex8(*p.mesh.element_counts, lengths=p.mesh.lengths)
    filt = build_density_filter(mesh, opt.filter_radius)
    stop = False
    changes = []
    for i, (point, (x, reduced, physical)) in enumerate(zip(trace, values, strict=True)):
        require(
            point["iteration"] == i
            and math.isfinite(point["compliance"])
            and point["compliance"] > 0
            and np.array_equal(x, pair_average(x))
            and np.all((x >= opt.minimum_density) & (x <= 1)),
            "reduced design/scalar",
        )
        require(
            np.array_equal(physical, apply_density_filter(filt, x))
            and np.array_equal(reduced, pair_average(physical)),
            "raw half/full filter",
        )
        require(
            point["full_volume"] == float(np.mean(physical))
            and point["reduced_volume"] == float(np.mean(reduced))
            and point["filter_max_abs_difference"] == float(np.max(np.abs(physical - reduced))),
            "raw volumes/filter residual",
        )
        if not i:
            continue
        previous = values[i - 1]
        delta = float(np.max(np.abs(x - previous[0])))
        changes.append(float(np.max(np.abs(physical - previous[2]))))
        require(
            (
                point["design_change"],
                point["full_physical_change"],
                point["reduced_physical_change"],
            )
            == (delta, changes[-1], float(np.max(np.abs(reduced - previous[1])))),
            "raw pre-stop changes",
        )
        target = fixture["trace"][i - 1]
        require(
            target["density_change"] == delta
            and target["volume_fraction"] == point["full_volume"]
            and (
                target["compliance"] == point["compliance"]
                if i < k
                else close_ratio(target["compliance"], point["compliance"])
            ),
            "raw p3 trajectory",
        )
        if i > k - len(hist):
            row = hist[i - k + len(hist) - 1]
            require(
                row["iteration"] == i
                and np.array_equal(row["design_density"], x)
                and np.array_equal(row["physical_density"], physical),
                "raw witness window",
            )
        gain = (
            (trace[i - 10]["compliance"] - point["compliance"]) / trace[i - 10]["compliance"]
            if i >= 11
            else 0.0
        )
        stop = delta <= 0.01 or (i >= 11 and max(changes[-10:]) <= 0.01 and 0.0 <= gain <= 2e-4)
        require(not stop or i == k, "continued after own first physical stop")
    raw_terminal = evidence["terminal"]
    exact = fixture["result"]
    require(
        stop is exact["converged"] is raw_terminal["converged"] and (stop or k == 360),
        "convergence/iteration ceiling",
    )
    require(
        raw_terminal["compliance"] == trace[-1]["compliance"]
        and close_ratio(exact["compliance"], raw_terminal["compliance"]),
        "terminal work",
    )
    require(
        np.allclose(raw_terminal["displacements"], exact["displacements"], rtol=1e-9, atol=1e-12)
        and np.allclose(raw_terminal["reactions"], exact["reactions"], rtol=1e-9, atol=1e-10),
        "cross-space terminal fields",
    )
    require(
        cand["terminal_recheck"]["full_FEM"] == 1
        and cand["terminal_recheck"]["full_compliance"] == exact["compliance"],
        "production additional full reanalysis",
    )
    return {"sidecar_sha256": sha, "raw_states": k + 1, "first_physical_stop": k if stop else None}


def row_check(row, role, digest):
    require(
        row["schema"] == "topolab.p17-y-midplane.row.v1"
        and row["role"] == role
        and row["problem_sha256"] == digest
        and type(row["fallback_triggered"]) is bool
        and 0 < row["peak_rss_bytes_before_filing"] <= RSS_LIMIT,
        "new row identity or resources",
    )
    require(
        row["outcome"] in {"TERMINAL_FOR_INDEPENDENT_REVIEW", "FALLBACK_TRIGGERED"},
        "missing completed candidate/reference witness",
    )


def first_attempt_decision(
    candidate_compliance, reference_compliance, converged, volume_error, fallback
):
    """Classify the selected terminal of one independently checked first attempt."""
    require(
        all(
            type(x) in (int, float) and math.isfinite(x) and x > 0
            for x in (candidate_compliance, reference_compliance)
        ),
        "invalid first-attempt compliance",
    )
    require(
        type(converged) is bool
        and type(fallback) is bool
        and type(volume_error) in (int, float)
        and math.isfinite(volume_error)
        and volume_error >= 0,
        "invalid convergence, volume or fallback record",
    )
    require(fallback is (not converged or volume_error > 0.005), "first attempt fallback evidence")
    ratio = candidate_compliance / reference_compliance
    require(math.isfinite(ratio) and ratio > 0, "invalid unrounded compliance ratio")
    if fallback:
        status, band = "REJECT_FALLBACK_TRIGGERED", "FALLBACK"
    elif ratio <= 1.001:
        status, band = "PASS_INDEPENDENT_CASE", "ORIGINAL_TARGET"
    elif ratio <= 1.0025:
        status, band = "PASS_INDEPENDENT_CASE", "ENGINEERING_BAND"
    else:
        status, band = "REJECT_FIRST_ATTEMPT_QUALITY", "ABOVE_LIMIT"
    return {"status": status, "quality_band": band, "ratio": ratio}


def public_quality_boundaries(contract, commit):
    # Unit reference makes each adjacent representable ratio exactly reproducible.
    fixtures = [
        ("below_original", math.nextafter(1.001, 0), 1.0, True, 0.0, False),
        ("at_original", 1.001, 1.0, True, 0.005, False),
        ("above_original", math.nextafter(1.001, math.inf), 1.0, True, 0.0, False),
        ("at_engineering", 1.0025, 1.0, True, 0.0, False),
        ("above_engineering", math.nextafter(1.0025, math.inf), 1.0, True, 0.0, False),
        ("fallback", 1.0, 1.0, False, 0.0, True),
        ("volume_fallback", 1.0, 1.0, True, math.nextafter(0.005, math.inf), True),
        ("inconsistent_fallback", 1.0, 1.0, False, 0.0, False),
        ("zero_reference", 1.0, 0.0, True, 0.0, False),
    ]
    decisions = []
    for label, candidate, uniform, converged, volume, fallback in fixtures:
        try:
            verdict = first_attempt_decision(candidate, uniform, converged, volume, fallback)
        except ValueError as error:
            verdict = {
                "status": "INDETERMINATE",
                "ratio": None,
                "quality_band": None,
                "reason": str(error),
            }
        decisions.append(
            dict(
                label=label,
                candidate_compliance=candidate,
                reference_compliance=uniform,
                converged=converged,
                volume_error=volume,
                fallback_triggered=fallback,
                **verdict,
            )
        )
    require(
        [(row["status"], row["quality_band"]) for row in decisions]
        == [
            ("PASS_INDEPENDENT_CASE", "ORIGINAL_TARGET"),
            ("PASS_INDEPENDENT_CASE", "ORIGINAL_TARGET"),
            ("PASS_INDEPENDENT_CASE", "ENGINEERING_BAND"),
            ("PASS_INDEPENDENT_CASE", "ENGINEERING_BAND"),
            ("REJECT_FIRST_ATTEMPT_QUALITY", "ABOVE_LIMIT"),
            ("REJECT_FALLBACK_TRIGGERED", "FALLBACK"),
            ("REJECT_FALLBACK_TRIGGERED", "FALLBACK"),
            ("INDETERMINATE", None),
            ("INDETERMINATE", None),
        ],
        "actual first-attempt classifier differs from the registered public boundaries",
    )
    return {
        "status": "PASS_PUBLIC_QUALITY_BOUNDARIES",
        "contract_sha256": contract,
        "science_commit": commit,
        "decisions": decisions,
    }


def review(args):
    p, problem_sha = document(args.problem, 64 * 1024)
    case = ExperimentCase.from_problem(TopologyProblem.model_validate(p))
    manifest, controls_sha = document(args.controls, 96 * 1024)
    require(
        manifest["case_id"] == case.case_id
        and set(manifest["paths"]) == set(manifest["sha256"]) == {"reference", *METHODS},
        "one-case control manifest",
    )
    ref, ref_sha = document(args.reference)
    row_check(ref, "reference", problem_sha)
    bound = {
        "contract_sha256": args.contract_sha256,
        "science_commit": args.science_commit,
        "case_id": case.case_id,
        "problem_sha256": problem_sha,
        "controls_sha256": controls_sha,
        "reference_sha256": ref_sha,
    }
    old_ref = control(manifest, args.controls.parent, "reference", case.case_id)[
        "terminal_compliance"
    ]
    audit_terminal = r5_terminal()
    if args.reference_only:
        require(
            not ref["fallback_triggered"]
            and ref["branch"] == "uniform"
            and ref["continuation"] is None,
            "reference path",
        )
        check_initial(case, ref)
        checked = audit_terminal(case, ref["legacy_witness"], old_ref, accepted=False)
        drift = abs(checked["compliance"] - old_ref) / old_ref
        if not close_ratio(checked["compliance"], old_ref):
            status = "INDETERMINATE_REFERENCE_DRIFT"
        else:
            require(checked["quality_passed"], "reference convergence or quality")
            status = "PASS_INDEPENDENT_REFERENCE"
        return {
            "status": status,
            "relative_drift": drift,
            **bound,
            "terminal": checked,
            "R5_reference": old_ref,
        }
    receipt, receipt_sha = document(args.reference_receipt, 64 * 1024)
    require(
        receipt["status"] == "PASS_INDEPENDENT_REFERENCE"
        and receipt["R5_reference"] == old_ref
        and all(receipt[key] == value for key, value in bound.items())
        and receipt["terminal"]["quality_passed"]
        and close_ratio(receipt["terminal"]["compliance"], old_ref),
        "prior reference release binding",
    )
    reference = receipt["terminal"]["compliance"]
    cand, cand_sha = document(args.candidate)
    row_check(cand, "candidate", problem_sha)
    old = {key: control(manifest, args.controls.parent, key, case.case_id) for key in METHODS}
    plain = old["ordinary"]
    identity = plain["selected_weight_identity"]
    require(
        identity["family"] == "P"
        and identity["seed"] == 17
        and identity["epoch"] == 123
        and identity["checkpoint_sha256"] == cand["weight_sha256"] == WEIGHT
        and identity["parameter_sha256"] == cand["parameter_sha256"],
        "frozen P/17 weights",
    )
    controls = {}
    for key, packet in old.items():
        attempt = packet["attempt"]
        witness = attempt["legacy_witness"] or attempt["phase_witness"]
        ratio = witness["result"]["compliance"] / old_ref
        controls[key] = {
            "first_attempt_ratio": ratio,
            "accepted": attempt["succeeded"],
            "fallback_present": packet["fallback"] is not None,
        }
        if key != "uniform":
            require(packet["selected_weight_identity"] == identity, "control P/17 weights")
    problem = case.problem
    load = problem.loads[0]
    require(
        problem.mesh.element_counts == (24, 12, 6)
        and len(problem.loads) == 1
        and load.kind == "point"
        and load.direction == "y"
        and problem.optimization.volume_fraction < 0.55
        and len(problem.supports) == 1
        and problem.supports[0].axis == "x"
        and problem.supports[0].side == "min"
        and set(problem.supports[0].directions) == {"x", "y", "z"},
        "unexpected three-case region",
    )
    reduced = ((load.node // 25) % 13) == 6
    require(cand["branch"] == ("y_midplane" if reduced else "P-keep/17"), "physical route")
    original = plain["attempt"]["initialization_witness"]
    initial = check_initial(case, cand, original["raw_density"])
    require(
        all(
            cand["initialization"][key] == original[key]
            for key in (
                "raw_sha256",
                "raw_shape",
                "projected_design_density",
                "projected_physical_density",
            )
        ),
        "R5 learned initializer",
    )
    witness = cand["legacy_witness"]
    fem = 0
    details = {}
    if reduced:
        require(cand["continuation"] is None, "unexpected polish")
        details = verify_reduced(case, cand, args.candidate, initial)
        checked = audit_terminal(case, witness, reference, accepted=False)
        fem += checked["audit_fem"]
    else:
        continuation = cand["continuation"]
        first, last = continuation["before"], continuation["after"]
        checked_first = audit_terminal(case, first, reference, accepted=False)
        fem += checked_first["audit_fem"]
        count = len(first["trace"])
        qualifies = first["result"]["converged"] and first["trace"][-1]["density_change"] > 0.01
        extra = min(20, 360 - count) if qualifies else 0
        require(
            len(last["trace"]) == count + extra and last["trace"][:count] == first["trace"],
            "P-keep continuation history",
        )
        if extra:
            checked_last = audit_terminal(
                case, last, reference, accepted=False, continuation_from=count
            )
            fem += checked_last["audit_fem"]
        else:
            require(last == first, "P-keep no continuation")
            checked_last = checked_first
        preserve = qualifies and extra == 20 and not last["result"]["converged"]
        require(
            continuation["choice"] == ("original" if preserve else "endpoint")
            and witness == (first if preserve else last),
            "P-keep terminal selection",
        )
        checked = checked_first if preserve else checked_last
    fallback = cand["fallback_triggered"]
    require((cand["outcome"] == "FALLBACK_TRIGGERED") is fallback, "producer fallback outcome")
    verdict = first_attempt_decision(
        checked["compliance"],
        reference,
        witness["result"]["converged"],
        checked["volume_error"],
        fallback,
    )
    return {
        **verdict,
        **bound,
        "candidate_sha256": cand_sha,
        "reference_receipt_sha256": receipt_sha,
        "candidate_checked": checked,
        "candidate_full_FEM": fem,
        "fallback_triggered": fallback,
        "R5_first_attempt_controls": controls,
        **details,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--public-quality-boundaries", action="store_true")
    ap.add_argument("--problem", type=Path)
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--controls", type=Path)
    ap.add_argument("--contract-sha256", required=True)
    ap.add_argument("--science-commit", required=True)
    ap.add_argument("--reference-only", action="store_true")
    ap.add_argument("--reference-receipt", type=Path)
    ap.add_argument("--candidate", type=Path)
    args = ap.parse_args()
    if args.public_quality_boundaries:
        if any(
            (
                args.reference_only,
                args.candidate,
                args.reference_receipt,
                args.problem,
                args.reference,
                args.controls,
            )
        ):
            ap.error("the public boundary role accepts no case input")
    elif not all((args.problem, args.reference, args.controls)):
        ap.error("case review requires a problem, reference and controls")
    elif args.reference_only:
        if args.candidate or args.reference_receipt:
            ap.error("reference-only role must not receive a candidate")
    elif not args.candidate or not args.reference_receipt:
        ap.error("one candidate and the signed reference receipt are required")
    try:
        require(
            re.fullmatch(r"[0-9a-f]{64}", args.contract_sha256)
            and re.fullmatch(r"[0-9a-f]{40}", args.science_commit),
            "invalid contract or scientific revision binding",
        )
        reply = (
            public_quality_boundaries(args.contract_sha256, args.science_commit)
            if args.public_quality_boundaries
            else review(args)
        )
        require(
            sys.platform == "darwin"
            and 0 < resource.getrusage(resource.RUSAGE_SELF).ru_maxrss <= RSS_LIMIT,
            "auditor native RSS",
        )
    except Exception as exc:
        print(
            json.dumps(
                {"status": "INDETERMINATE", "reason": str(exc), "error_type": type(exc).__name__}
            )
        )
        raise
    print(json.dumps(reply, sort_keys=True, allow_nan=False), flush=True)
    if reply["status"] == "INDETERMINATE_REFERENCE_DRIFT":
        return 1
    return 2 if reply["status"].startswith("REJECT_") else 0


if __name__ == "__main__":
    raise SystemExit(main())
