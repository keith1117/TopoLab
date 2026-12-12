"""Cost transport only. Co-located replay wall times are never a deployment estimate."""

from __future__ import annotations

import math
from dataclasses import dataclass

from qhistory import EXTERNAL, PH, ROUTES, SEEDS, U, V, check
from qpublic import NUMERIC, PARTS, seconds

MODES = {
    "central": "complete public clocks and one-sided calibration of Q production core",
    "adverse_calibration": "one entire worst signed calibration pair per stratum",
    "observed_drift": "adverse A D/C solve drift and I Y/V workload-normalized half drift",
    "size": "historical writer floor or positive output-byte stress",
    "public_rate": "additional public Y seconds per FEM floor for the same solve route",
    "joint": "linked drift, adverse calibration and writer protection together",
}


@dataclass(frozen=True)
class Cell:
    key: tuple
    audit: dict
    operation_cost: float
    project: float
    fallback: float
    old_compute: float
    old_write: float
    old_half: int
    removed: int
    avoided_credit: float
    added_cost: float
    old_project_proxy: float
    fem: int


class Engine:
    def __init__(self, hist, sources, rows):
        self.history = hist
        self.sources = sources
        self.rows = rows
        self.gross = {t: [] for t in ROUTES}
        self.controls = {t: [] for t in ROUTES}
        self.physics = {t: [] for t in ROUTES}
        for i in hist.ids:
            t = hist.route[i]
            self.physics[t].append((i, PH))
            for m in (U, V) if i in hist.half else (U,):
                row = hist.rows[i, m]
                self.controls[t].append(
                    (
                        (i, m),
                        "U" if m == U else "V",
                        math.fsum(float(row["E3_" + k]) for k in EXTERNAL),
                        float(row["E3_compute"]),
                    )
                )
            for seed in SEEDS:
                key = i, f"Y/{seed}"
                row, op, q = hist.rows[key], hist.ops[key], rows[i, seed]
                s = seconds(q, *NUMERIC)
                old_compute = float(row["E3_compute"])
                past_half = int(op["half_FEM"])
                n = q["half_FEM"]
                removed = past_half - n if t == "h+" else 0
                # Only a measured reduction in OC plus half FEM at the two active problems
                # can reduce the historical envelope. Never credit full fallback work.
                capacity = 0.0
                growth = 0.0
                if removed:
                    old_rate = old_compute / (past_half + 1)
                    new_rate = s / (n + 1)
                    capacity = max(0, removed) * min(old_rate, new_rate, sources.rate_floor)
                    growth = max(0, -removed) * max(old_rate, new_rate)
                    check(
                        removed == int(op["measured_OC_updates"]) - (n - 1), "half OC/FEM mismatch"
                    )
                proxy = sources.source_center["h-"]["project"] if t == "h+" else 0.0
                self.gross[t].append(
                    Cell(
                        key,
                        q,
                        s,
                        seconds(q, "project"),
                        seconds(q, "fallback"),
                        old_compute,
                        float(row["E3_write"]),
                        past_half,
                        removed,
                        capacity,
                        growth,
                        proxy,
                        q["half_FEM"] + 1 if n else q["full_FEM"],
                    )
                )
        self.peak = {t: sources.adjustment(t, sources.routes, worst=True) for t in ROUTES}

    def context(self, draw):
        return self.sources.public(draw), {t: self.sources.adjustment(t, draw) for t in ROUTES}

    def price(self, context, mode, explain=None):
        check(mode in MODES, "unknown cost model")
        public, actual = context
        cal = self.peak if mode in ("adverse_calibration", "joint") else actual
        drift = mode in ("observed_drift", "joint")
        writer = mode in ("size", "joint")
        prices = self.history.prices.copy()
        for t in ROUTES:
            obs, c = public[t], cal[t]
            # Absolute stage replacements for U/V. Guard and selector waits never
            # increase the comparison denominator. No other control is slowed down.
            for key, label, old_ext, old_core in self.controls[t]:
                rate = min(1.0, obs["drift_" + label]) if drift else 1.0
                prices[key] = min(
                    self.history.prices[key],
                    1 + min(old_ext, obs[label + "_outer"]) + old_core * rate,
                )
            if drift:
                for key in self.physics[t]:
                    prices[key] += min(0.0, obs["physics_delta"])
                    check(prices[key] > 1, "inadmissible physics extrapolation")
            aux = obs["aux"] + c["aux"]
            outer = obs["outer"] + c["outer"]
            factor = max(1.0, obs["drift_Y"], obs["I_drift"]) if drift else 1.0
            cost_per_fem = obs["solve"] / obs["fem"]
            for cell in self.gross[t]:
                q = cell.audit
                calibrated = cell.operation_cost * c["work_factor"]
                if mode == "public_rate" and not q["fallback"]:
                    calibrated = max(calibrated, cell.fem * cost_per_fem)
                projection = cell.project + c["project"]
                modelled = aux + projection + calibrated
                delta_projection = (
                    max(0.0, cell.project - cell.old_project_proxy) if t == "h+" else 0.0
                )
                historical = (
                    cell.old_compute - cell.avoided_credit + cell.added_cost + delta_projection
                )
                # Do not add an old model and new one, or compound two estimates
                # of the same slowdown. Both bounds price the same complete segment.
                inner = max(modelled, historical * factor)
                growth = 0.0
                if writer:
                    by_size = max(0.0, q["output_bytes"] / c["bytes"] - 1.0) * c["writer"]
                    growth = max(0.0, cell.old_write - obs["write"] - c["outer"], by_size)
                fallback = cell.fallback * max(
                    c["fallback_factor"], cal["s" if t == "s" else "l"]["work_factor"]
                )
                cost = 1 + outer + inner + fallback + growth
                prices[cell.key] = cost
                if explain is None:
                    continue
                check(math.isfinite(cost) and cost > 1, "invalid estimated charge")
                parts = {
                    "recording": 1.0,
                    **{k: obs[k] for k in PARTS},
                    "outer_calibration": c["outer"],
                    "aux_calibration": c["aux"],
                    "project": cell.project,
                    "project_calibration": c["project"],
                    **{k: seconds(q, k) for k in NUMERIC},
                    "numerical_calibration": cell.operation_cost * (c["work_factor"] - 1.0),
                    "rate_protection": calibrated - cell.operation_cost * c["work_factor"],
                    "historical_protection": inner - modelled,
                    "writer_protection": growth,
                    "fallback": cell.fallback,
                    "fallback_calibration": fallback - cell.fallback,
                }
                check(
                    abs(math.fsum(parts.values()) - cost) <= 1e-8, "nonclosing deployment estimate"
                )
                explain.append(
                    {
                        "case_id": cell.key[0],
                        "method": cell.key[1],
                        "stratum": t,
                        "mode": mode,
                        "price": cost,
                        **{"cost_" + k: v for k, v in parts.items()},
                        "old_compute": cell.old_compute,
                        "old_write": cell.old_write,
                        "old_half_FEM": cell.old_half,
                        "paired_half_reduction": cell.removed,
                        "credit_only_in_floor": cell.avoided_credit,
                        "added_only_in_floor": cell.added_cost,
                        "projection_delta_in_floor": delta_projection,
                        "drift_factor_in_floor": factor,
                        "historical_floor": historical * factor,
                        "calibrated_inner": modelled,
                        "guard_already_in_pre": obs["guard"],
                        "model_calibration_reference": c["work_factor"],
                        "q_wall_ns_not_price": q["wall_ns"],
                        "OC_updates": q["OC_updates"],
                        "full_FEM": q["full_FEM"],
                        "half_FEM": q["half_FEM"],
                        "polish_updates": q["polish_updates"],
                        "output_bytes": q["output_bytes"],
                        "alpha": q["alpha"],
                        "first_ratio": q["first_ratio"],
                        "first_volume_error": q["first_volume_error"],
                        "fallback": q["fallback"],
                        "branch": q["branch"],
                        "raw_sha256": q["raw_sha256"],
                        "packet_numerical_sha256": q["packet_numerical_sha256"],
                    }
                )
        return prices

    def query_table(self, prices, quality):
        check(set(prices) == set(MODES), "missing full-panel model")
        rows = []
        for key, r in self.history.rows.items():
            i, m = key
            item = {
                "ordinal": int(r["ordinal"]),
                "case_id": i,
                "method": m,
                "stratum": self.history.route[i],
                "original": self.history.prices[key],
                "original_uniform": self.history.prices[i, U],
                "original_ratio": self.history.prices[key] / self.history.prices[i, U],
                "original_first_ratio": r["first_ratio_E3"],
                "original_fallback": r["fallback_E3"],
                "original_tier": r["tier_E3"],
                "direction": r["direction"],
                **{
                    k: quality.status[key][k]
                    for k in ("tier", "actual", "common", "fallback", "ratio", "volume_error")
                },
            }
            for mode, costs in prices.items():
                check(costs[key] > 1 and math.isfinite(costs[key]), "invalid paid cost")
                d = costs[i, U]
                item.update(
                    {
                        mode + "_seconds": costs[key],
                        mode + "_uniform": d,
                        mode + "_ratio": costs[key] / d,
                    }
                )
            rows.append(item)
        check(len(rows) == 401, "incomplete query table")
        return rows
