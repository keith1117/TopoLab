"""Independent statistics for the registered 18-case panel, using audited first attempts."""

import math

import p17_m2_scientific_independent as r5

SEEDS = (17, 29, 43)
NEW_METHODS = ("Y/17", "Y/29", "Y/43", "uniform-y-midplane")
LARGE = (24, 12, 6)
SMALL = (12, 6, 3)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def finite_positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def physical_quality(compliance, reference, converged, volume_error):
    require(
        finite_positive(compliance) and finite_positive(reference),
        "invalid first terminal or reference",
    )
    require(
        type(converged) is bool and math.isfinite(volume_error) and volume_error >= 0,
        "invalid terminal certificate",
    )
    ratio = compliance / reference
    require(finite_positive(ratio), "invalid unrounded compliance ratio")
    if not converged or volume_error > 0.005 or ratio > 1.0025:
        return ratio, "failed"
    return ratio, ("original" if ratio <= 1.001 else "engineering_band")


def half_problem(problem):
    mesh = tuple(problem.mesh.element_counts)
    if (
        mesh != LARGE
        or problem.optimization.penalty != 3
        or problem.optimization.volume_fraction >= 0.55
    ):
        return False
    if (
        len(problem.loads) != 1
        or problem.loads[0].kind != "point"
        or problem.loads[0].direction != "y"
    ):
        return False
    nx, ny, _ = mesh
    if (problem.loads[0].node // (nx + 1)) % (ny + 1) != ny // 2:
        return False
    reflected = {
        side: {
            d
            for face in problem.supports
            if face.axis == "y" and face.side == side
            for d in face.directions
        }
        for side in ("min", "max")
    }
    return reflected["min"] == reflected["max"]


def paired(rows, ids, method, control):
    require(bool(ids), "empty time comparison")
    pairs = [(rows[i, method]["charged_seconds"], rows[i, control]["charged_seconds"]) for i in ids]
    require(
        all(finite_positive(y) and finite_positive(u) for y, u in pairs), "invalid query charge"
    )
    numer = sum(y for y, _ in pairs)
    denom = sum(u for _, u in pairs)
    return {
        "count": len(ids),
        "candidate_seconds": numer,
        "control_seconds": denom,
        "mean_ratio": sum(y / u for y, u in pairs) / len(ids),
        "sum_ratio": numer / denom,
        "net_saved_seconds": denom - numer,
        "net_saved_percent": 100 * (1 - numer / denom),
    }


def timing_by_method(audited):
    """Report measured elapsed stage totals separately for every matched query class."""
    names = (
        "before_native_launch_seconds",
        "cold_start_seconds",
        "worker_to_result_seconds",
        "result_to_observed_exit_seconds",
        "wait4_to_observer_close_seconds",
        "after_native_return_to_write_seconds",
        "recording_allowance_seconds",
    )
    output = {}
    for method in ("uniform", *NEW_METHODS):
        cells = [r for r in audited if r["method"] == method]
        expected_count = 5 if method == "uniform-y-midplane" else 18
        require(len(cells) == expected_count, "matched timing population differs")
        totals = {k: math.fsum(r["row_clock"][k] for r in cells) for k in names}
        charge = math.fsum(r["charged_seconds"] for r in cells)
        require(
            math.isclose(sum(totals.values()), charge, rel_tol=0, abs_tol=1e-8),
            "matched timing totals do not close",
        )
        output[method] = {"n": len(cells), "charged_seconds": charge, "stage_seconds": totals}
    return output


def assess_panel(proposal, case_metadata, audited, historical_accepted):
    """Assess actual charged queries and independent terminals, after receipt verification."""
    ids = proposal["prospective_pilot"]["case_ids"]
    old_methods = proposal["prospective_pilot"]["methods"]
    registered = proposal["acceptance"]
    rows = {(r["case_id"], r["method"]): r for r in audited}
    require(
        len(ids) == len(set(ids)) == 18 and set(case_metadata) == set(ids),
        "18 case identities differ",
    )
    halves = [i for i in ids if case_metadata[i]["half"]]
    groups = {
        "all": ids,
        "target": [
            i
            for i in ids
            if case_metadata[i]["scale"] == LARGE
            and case_metadata[i]["direction"] == "y"
            and case_metadata[i]["volume"] < 0.55
        ],
        "large": [i for i in ids if case_metadata[i]["scale"] == LARGE],
        "small": [i for i in ids if case_metadata[i]["scale"] == SMALL],
    }
    for size in ("large", "small"):
        for direction in ("y", "z"):
            groups[f"{size}-{direction}"] = [
                i for i in groups[size] if case_metadata[i]["direction"] == direction
            ]
    require(
        [len(g) for g in groups.values()] == [18, 13, 15, 3, 14, 1, 1, 2]
        and len(halves) == 5
        and set(halves) <= set(groups["target"]),
        "frozen scale/direction/half populations differ",
    )
    expected = {(i, m) for i in ids for m in (*old_methods, *NEW_METHODS[:3])} | {
        (i, "uniform-y-midplane") for i in halves
    }
    require(
        len(rows) == len(audited) == 401 and set(rows) == expected,
        "419-row audit requires all 401 distinct queries",
    )
    old = r5.assess_panel(
        proposal,
        case_metadata,
        [r for r in audited if r["method"] in old_methods],
        historical_accepted,
    )
    for row in audited:
        require(
            row["physical_tier"] in ("original", "engineering_band", "failed")
            and type(row["fallback_occurred"]) is bool,
            "unverified first terminal",
        )

    def passed(case, method):
        r = rows[case, method]
        return r["physical_tier"] != "failed" and not r["fallback_occurred"]

    def failures(method, subset, view):
        key = "attempt_accepted" if view == "actual" else "common_accepted"
        return sum(not rows[i, method][key] for i in subset)

    def beats(method, controls, subset, view):
        return all(
            failures(method, subset, view) <= failures(control, subset, view)
            for control in controls
        )

    mean = {
        m: paired(rows, ids, m, "uniform")["mean_ratio"] for m in (*old_methods, *NEW_METHODS[:3])
    }
    by_group = {key: paired(rows, subset, "Y/17", "uniform") for key, subset in groups.items()}
    gates = {}
    for name, value in by_group.items():
        if name == "all":
            continue
        threshold = 0.90 if name in ("large", "small") else 1
        gates[f"speed_{name}"] = value["mean_ratio"] <= threshold and (
            "-" in name or value["sum_ratio"] <= threshold
        )
    gates["all_18_fixed_first_attempts_and_zero_fallbacks"] = all(passed(i, "Y/17") for i in ids)
    gates["fixed_controls_mean"] = all(
        mean["Y/17"] < mean[m]
        for m in ("C/17", "physics_heuristic", "nearest_neighbor", "uniform-homotopy")
    )
    views = ("actual", "common")
    gates["fixed_W17"] = mean["Y/17"] < mean["W/17"] or all(
        failures("Y/17", ids, v) < failures("W/17", ids, v) for v in views
    )
    primary = [rows[i, "Y/17"] for i in ids]
    targets = [
        (r["case_id"], int(r["policy"].split("/")[1])) for r in registered["target_predicates"]
    ]
    old_accepts = [(r["case_id"], r["seed"]) for r in historical_accepted]
    matched = [
        (i, s)
        for i in ids
        for s in SEEDS
        if any(rows[i, f"{m}/{s}"]["attempt_accepted"] for m in ("plain-P", "P-keep"))
    ]
    preservation = {}
    for label, cells in (
        ("seven", targets),
        ("historical_49", old_accepts),
        ("matched_plain_and_keep", matched),
    ):
        preservation[label] = [
            {
                "case_id": i,
                "seed": s,
                "passed": passed(i, f"Y/{s}"),
                "tier": rows[i, f"Y/{s}"]["physical_tier"],
            }
            for i, s in cells
        ]
    science_regression = {k: all(r["passed"] for r in rs) for k, rs in preservation.items()}
    for key in (
        "fixed_plain_P17_counterexample_retained",
        "two_old_small_z_negative_failures_retained",
    ):
        science_regression[key] = old["predicates"][key]

    nonspecialist = [*groups["target"], *groups["small-y"]]
    seed_results = {}
    for seed in SEEDS:
        y = f"Y/{seed}"
        controls = (f"C/{seed}", f"W/{seed}")
        seed_groups = {k: paired(rows, subset, y, "uniform") for k, subset in groups.items()}
        failure_tables = {
            v: {
                m: {"all": failures(m, ids, v), "non_specialist_y": failures(m, nonspecialist, v)}
                for m in (y, *controls)
            }
            for v in views
        }
        seed_checks = {
            "small_and_large_means": all(
                seed_groups[k]["mean_ratio"] <= 0.90 for k in ("large", "small")
            ),
            "scale_direction_means": all(
                seed_groups[k]["mean_ratio"] <= 1 for k in groups if "-" in k
            ),
            "fixed_control_means": all(
                mean[y] < mean[m] for m in ("physics_heuristic", "nearest_neighbor")
            ),
            "all_failure_counts": all(
                failures(y, ids, v) <= 2 and beats(y, controls, ids, v) for v in views
            ),
            "non_specialist_failure_counts": all(
                beats(y, controls, nonspecialist, v) for v in views
            ),
        }
        seed_results[str(seed)] = {
            "passed": all(seed_checks.values()),
            "gates": seed_checks,
            "groups": seed_groups,
            "failures": failure_tables,
        }
    science_regression["two_seeds_including_17"] = (
        seed_results["17"]["passed"] and sum(r["passed"] for r in seed_results.values()) >= 2
    )

    methods = tuple(old_methods) + NEW_METHODS
    method_reports = {}
    for method in methods:
        cells = [rows[i, method] for i in ids if (i, method) in rows]
        method_reports[method] = {
            "query_count": len(cells),
            "actual_first_failures": sum(not r["attempt_accepted"] for r in cells),
            "common_first_failures": sum(not r["common_accepted"] for r in cells),
            "above_original_or_physically_failed": sum(
                r["physical_tier"] != "original" for r in cells
            ),
            "engineering_band": sum(r["physical_tier"] == "engineering_band" for r in cells),
            "real_fallbacks": sum(r["fallback_occurred"] for r in cells),
            "real_fallback_seconds": sum(r["fallback_seconds"] for r in cells),
            "legacy_evaluator_fallback_but_within_common_limit": sum(
                r["fallback_origin"] == "legacy_reference_gate" and r["common_accepted"]
                for r in cells
            ),
        }
    gain = paired(rows, halves, "Y/17", "uniform-y-midplane")
    gain_rows = []
    for i in halves:
        y, v, u = (rows[i, m] for m in ("Y/17", "uniform-y-midplane", "uniform"))
        gain_rows.append(
            {
                "case_id": i,
                "learned": y,
                "half_uniform": v,
                "full_uniform_seconds": u["charged_seconds"],
                "compliance_quotient": y["terminal_compliance"] / v["terminal_compliance"],
                "initialization_net_saved_seconds": v["charged_seconds"] - y["charged_seconds"],
                "path_net_saved_seconds": u["charged_seconds"] - v["charged_seconds"],
                "learned_faster": y["charged_seconds"] < v["charged_seconds"],
            }
        )
    gain["path_net_saved_seconds"] = sum(r["path_net_saved_seconds"] for r in gain_rows)
    gain["full_uniform_minus_learned_seconds"] = sum(
        rows[i, "uniform"]["charged_seconds"] - rows[i, "Y/17"]["charged_seconds"] for i in halves
    )
    attribution = (
        all(passed(i, m) for i in halves for m in ("Y/17", "uniform-y-midplane"))
        and gain["mean_ratio"] < 1
        and gain["sum_ratio"] < 1
    )
    fixed = all(gates.values())
    regression_pass = all(science_regression.values())
    return {
        "complete_method_passed": fixed,
        "learned_half_gain_passed": attribution,
        "complete_method_gates": gates,
        "main_groups": by_group,
        "fixed_quality": {
            "cases": primary,
            "original": sum(
                r["physical_tier"] == "original" and not r["fallback_occurred"] for r in primary
            ),
            "engineering_band": sum(
                r["physical_tier"] == "engineering_band" and not r["fallback_occurred"]
                for r in primary
            ),
            "failures": sum(not passed(i, "Y/17") for i in ids),
            "fallbacks": sum(r["fallback_occurred"] for r in primary),
            "worst_increase": max(r["first_ratio"] for r in primary) - 1,
            "worst_increase_percent": 100 * (max(r["first_ratio"] for r in primary) - 1),
            "worst_ratio": max(r["first_ratio"] for r in primary),
            "valid_ratio_count": len(primary),
        },
        "attribution_metrics": gain,
        "attribution_pairs": gain_rows,
        "R5_original_threshold_replay": old,
        "method_quality_and_fallback_tables": method_reports,
        "negative_controls_old_and_common": [
            rows[i, m]
            for i in registered["negative_control_case_ids"]
            for m in ("plain-P/29", "H/29", "Y/29")
        ],
        "method_family_regression_passed": regression_pass,
        "family_gates": science_regression,
        "preservation_cells": preservation,
        "seed_regressions": seed_results,
        "eligible_to_propose_fresh_confirmation_after_closeout": fixed
        and attribution
        and regression_pass,
    }
