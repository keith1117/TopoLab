"""E3 statistical predicates for scalar predictions, checked against the recorded E3 verdict."""

from __future__ import annotations

from qhistory import CONTROLS, MODELS, PH, SEEDS, U, V, W, Y, check, check_quality


def pair(costs, ids, method, control):
    left = [costs[i, method] for i in ids]
    right = [costs[i, control] for i in ids]
    x, y = sum(left), sum(right)
    return {
        "count": len(ids),
        "candidate_seconds": x,
        "control_seconds": y,
        "mean_ratio": sum(a / b for a, b in zip(left, right, strict=True)) / len(ids),
        "sum_ratio": x / y,
        "net_saved_seconds": y - x,
        "net_saved_percent": 100 * (1 - x / y),
    }


class Gates:
    def __init__(self, hist, reviewed=None):
        self.hist = hist
        status = hist.old_status.copy()
        changed = []
        if reviewed is not None:
            check(set(reviewed) == hist.learned, "incomplete prediction ledger")
            for (i, s), r in reviewed.items():
                k = i, f"Y/{s}"
                tier = check_quality(r)
                passed = tier != "failed" and not r["fallback"]
                item = {
                    "actual": passed,
                    "common": passed,
                    "tier": tier,
                    "fallback": r["fallback"],
                    "ratio": r["first_ratio"],
                    "volume_error": r["first_volume_error"],
                    "converged": r["converged"],
                    "fallback_passed": r.get("fallback_passed"),
                    "fallback_replay_seconds": r["ns"]["fallback"] / 1e9,
                }
                old = hist.old_status[k]
                op = hist.ops[k]
                if hist.route[i] != "h+" and (
                    old["actual"] != passed
                    or old["tier"] != tier
                    or abs(old["ratio"] - item["ratio"]) > 1e-9 * abs(old["ratio"])
                    or (int(op["measured_OC_updates"]), int(op["full_FEM"]), int(op["half_FEM"]))
                    != (r["OC_updates"], r["full_FEM"], r["half_FEM"])
                ):
                    changed.append({"case_id": i, "seed": s, "before": old, "after": item})
                status[k] = item
        self.status = status

        def ok(i, m):
            r = status[i, m]
            return r["tier"] != "failed" and not r["fallback"]

        def count(method, ids, view):
            return sum(not status[i, method][view] for i in ids)

        sets = hist.old["preservation_cells"]
        holds = {}
        for label, n in (("seven", 7), ("historical_49", 49), ("matched_plain_and_keep", 49)):
            cells = [(x["case_id"], x["seed"]) for x in sets[label]]
            check(len(set(cells)) == len(cells) == n, "preservation identities")
            if label == "matched_plain_and_keep":
                check(
                    set(cells)
                    == {
                        (i, s)
                        for i, s in hist.learned
                        if any(status[i, f"{m}/{s}"]["actual"] for m in ("plain-P", "P-keep"))
                    },
                    "matched controls disagree",
                )
            holds[label] = [
                {
                    "case_id": i,
                    "seed": s,
                    "passed": ok(i, f"Y/{s}"),
                    "tier": status[i, f"Y/{s}"]["tier"],
                }
                for i, s in cells
            ]
        (counter,) = [
            i
            for i in hist.ids
            if i not in {x["case_id"] for x in sets["historical_49"] if x["seed"] == 17}
        ]
        negative = hist.groups["small-z"]
        check(
            counter[10:18] == "55c1b3e6"
            and {i[10:18] for i in negative} == {"53c7cbca", "d9431c14"},
            "E3 counterexample or negative-control census",
        )
        self.preserve = {k: all(x["passed"] for x in seq) for k, seq in holds.items()}
        self.preserve.update(
            fixed_plain_P17_counterexample_retained=not status[counter, "plain-P/17"]["actual"],
            two_old_small_z_negative_failures_retained=all(
                not status[i, m]["actual"] for i in negative for m in ("plain-P/29", "H/29")
            ),
        )
        tables = {}
        for m in hist.methods:
            group = [status[i, m] for i in hist.ids if (i, m) in status]
            tbl = hist.old["method_quality_and_fallback_tables"][m].copy()
            counts = {
                "query_count": len(group),
                "actual_first_failures": sum(not r["actual"] for r in group),
                "common_first_failures": sum(not r["common"] for r in group),
                "above_original_or_physically_failed": sum(r["tier"] != "original" for r in group),
                "engineering_band": sum(r["tier"] == "engineering_band" for r in group),
                "real_fallbacks": sum(r["fallback"] for r in group),
            }
            if reviewed is None or m not in MODELS:
                check(all(tbl[k] == v for k, v in counts.items()), "E3 quality census")
            else:
                tbl.update(counts)
                tbl.pop("real_fallback_seconds")
                tbl["replay_fallback_seconds"] = sum(r["fallback_replay_seconds"] for r in group)
            tables[m] = tbl
        self.rel = all(
            tables[Y][k] < tables[W][k] for k in ("actual_first_failures", "common_first_failures")
        )
        self.main = all(ok(i, Y) for i in hist.ids)
        self.half = all(ok(i, m) for i in hist.half for m in (Y, V))
        self.seed_quality, failures = {}, {}
        non = [*hist.groups["target"], *hist.groups["small-y"]]
        for s in SEEDS:
            m = f"Y/{s}"
            cs = (f"C/{s}", f"W/{s}")
            views = {
                view: {
                    j: {"all": count(j, hist.ids, view), "non_specialist_y": count(j, non, view)}
                    for j in (m, *cs)
                }
                for view in ("actual", "common")
            }
            failures[str(s)] = views
            self.seed_quality[str(s)] = {
                "all_failure_counts": all(
                    v[m]["all"] <= 2 and all(v[m]["all"] <= v[j]["all"] for j in cs)
                    for v in views.values()
                ),
                "non_specialist_failure_counts": all(
                    v[m]["non_specialist_y"] <= v[j]["non_specialist_y"]
                    for v in views.values()
                    for j in cs
                ),
            }
        self.quality_ok = {s: all(gates.values()) for s, gates in self.seed_quality.items()}
        fixed = [status[i, Y] for i in hist.ids]
        self.report = {
            "original": sum(x["tier"] == "original" and not x["fallback"] for x in fixed),
            "engineering_band": sum(
                x["tier"] == "engineering_band" and not x["fallback"] for x in fixed
            ),
            "failures": sum(not ok(i, Y) for i in hist.ids),
            "fallbacks": sum(x["fallback"] for x in fixed),
            "worst_ratio": max(x["ratio"] for x in fixed),
            "largest_volume_error": max(x["volume_error"] for x in fixed),
            "all_first_success": self.main,
            "half_eligible": self.half,
            "candidate_rows": [
                {
                    "case_id": i,
                    "seed": s,
                    "old": hist.old_status[i, f"Y/{s}"],
                    "current": status[i, f"Y/{s}"],
                }
                for i in hist.ids
                for s in SEEDS
            ],
            "inactive_signature_changes_for_review": changed,
            "new_fallbacks": [
                [i, m]
                for (i, m), x in status.items()
                if x["fallback"] and not hist.old_status[i, m]["fallback"]
            ],
            "tables": tables,
            "seeds": failures,
            "seed_quality_gates": self.seed_quality,
            "W17_reliability_alternative": self.rel,
            "preservation": holds,
            "preservation_gates": self.preserve,
            "counterexample": {"case_id": counter, **status[counter, "plain-P/17"]},
            "negatives": [
                {"case_id": i, "method": m, **status[i, m]}
                for i in negative
                for m in ("plain-P/29", "H/29", "Y/29")
            ],
        }
        self.define_limits()

    def define_limits(self):
        self.limits = {}
        self.seed_criteria = {}
        for m in MODELS:
            rules = {}
            for g in self.hist.groups:
                if "-" in g or g in ("large", "small"):
                    rules[f"{m}_{g}_M"] = ("<=", 1.0 if "-" in g else 0.9)
            for c in CONTROLS[:2]:
                rules[f"{m}_minus_{c}"] = ("<", 0.0)
            self.seed_criteria[m[2:]] = tuple(rules)
            self.limits.update(rules)
        self.limits[f"{Y}_target_M"] = ("<=", 1.0)
        for g in ("target", "large", "small"):
            self.limits[f"{Y}_{g}_S"] = self.limits[f"{Y}_{g}_M"]
        for c in CONTROLS[2:]:
            self.limits[f"{Y}_minus_{c}"] = ("<", 0.0)
        if not self.rel:
            self.limits[f"{Y}_minus_{W}"] = ("<", 0.0)
        self.limits["learning_M"] = self.limits["learning_S"] = ("<", 1.0)

    def decisions(self, values):
        """Apply the same three separate tests to one draw or to adverse bounds."""

        def passes(key):
            op, limit = self.limits[key]
            return values[key] <= limit if op == "<=" else values[key] < limit

        flags = {
            s: self.quality_ok[s] and all(passes(k) for k in rules)
            for s, rules in self.seed_criteria.items()
        }
        flags["method"] = self.main and all(passes(k) for k in self.limits if k.startswith(Y + "_"))
        flags["gain"] = self.half and passes("learning_M") and passes("learning_S")
        flags["family"] = (
            flags["17"] and (flags["29"] or flags["43"]) and all(self.preserve.values())
        )
        flags["joint"] = flags["method"] and flags["gain"] and flags["family"]
        return flags

    def score(self, costs):
        h = self.hist
        values = {}
        u = {i: costs[i, U] for i in h.ids}
        means = {m: sum(costs[i, m] / u[i] for i in h.ids) / 18 for m in (*CONTROLS, W)}
        for m in MODELS:
            times = {i: costs[i, m] for i in h.ids}
            ratios = {i: times[i] / u[i] for i in h.ids}
            for g, ids in h.groups.items():
                values[f"{m}_{g}_M"] = sum(ratios[i] for i in ids) / len(ids)
                values[f"{m}_{g}_S"] = sum(times[i] for i in ids) / sum(u[i] for i in ids)
            for c, v in means.items():
                values[f"{m}_minus_{c}"] = values[f"{m}_all_M"] - v
        y = sum(costs[i, Y] for i in h.half)
        v = sum(costs[i, V] for i in h.half)
        values["learning_M"] = sum(costs[i, Y] / costs[i, V] for i in h.half) / 5
        values["learning_S"] = y / v
        values["learning_saved_seconds"] = v - y
        values["path_saved_seconds"] = sum(u[i] - costs[i, V] for i in h.half)
        small = h.groups["small"]
        inv = sum(1 / u[i] for i in small)
        values["small_total_gap_seconds"] = sum(costs[i, Y] for i in small) - 0.90 * sum(
            u[i] for i in small
        )
        for m in MODELS:
            values[f"{m}_small_mean_equal_saving_seconds"] = (
                3 * (values[f"{m}_small_M"] - 0.90) / inv
            )
        values["Y/17_physics_strict_saved_per_small"] = 18 * values[f"{Y}_minus_{PH}"] / inv
        flags = self.decisions(values)
        # Independent of equality semantics. Boolean tests above retain all strict comparisons.
        gaps = {
            s: max(
                values[k] - lim
                for k, (_, lim) in self.limits.items()
                if k.startswith("Y/" + s + "_")
            )
            for s in self.seed_quality
        }
        primary = max(gaps["17"], values["learning_M"] - 1, values["learning_S"] - 1)
        values["max_gap_17_43"] = max(primary, gaps["43"])
        eligible = [gaps[s] for s in ("29", "43") if self.quality_ok[s]]
        if eligible:
            values["max_gap_eligible"] = max(primary, min(eligible))
        return values, flags

    def describe(self, costs):
        h = self.hist
        scores, flags = self.score(costs)
        groups = {m: {g: pair(costs, ids, m, U) for g, ids in h.groups.items()} for m in MODELS}
        means = {m: pair(costs, h.ids, m, U)["mean_ratio"] for m in h.methods if m != V}
        for m in MODELS:
            for g, p in groups[m].items():
                check(
                    scores[f"{m}_{g}_M"] == p["mean_ratio"]
                    and scores[f"{m}_{g}_S"] == p["sum_ratio"],
                    "group replay mismatch",
                )
        half = [
            {
                "case_id": i,
                "Y": costs[i, Y],
                "V": costs[i, V],
                "U": costs[i, U],
                "Y_V": costs[i, Y] / costs[i, V],
                "learned_faster": costs[i, Y] < costs[i, V],
                "learning_seconds": costs[i, V] - costs[i, Y],
                "path_seconds": costs[i, U] - costs[i, V],
                "learning_percent": 100 * (1 - costs[i, Y] / costs[i, V]),
            }
            for i in h.half
        ]
        return {
            "scores": scores,
            "flags": flags,
            "groups": groups,
            "means": means,
            "thresholds": self.thresholds(scores),
            "half_pairs": half,
            "learning": pair(costs, h.half, Y, V),
            "path": pair(costs, h.half, V, U),
            "half_combined": pair(costs, h.half, Y, U),
            "wins": sum(p["learned_faster"] for p in half),
        }

    def thresholds(self, values):
        return {
            k: {
                "value": values[k],
                "operator": op,
                "limit": lim,
                "gap": values[k] - lim,
                "supported": values[k] <= lim if op == "<=" else values[k] < lim,
            }
            for k, (op, lim) in self.limits.items()
        }

    def check_baseline(self):
        h = self.hist
        q = self.describe(h.prices)
        check(q["means"] == h.old["means"], "E3 means")
        for s in SEEDS:
            verdict = h.old["seeds"][str(s)]
            check(
                q["groups"][f"Y/{s}"] == verdict["groups"]
                and self.report["seeds"][str(s)] == verdict["failures"]
                and q["flags"][str(s)] == verdict["passed"],
                "E3 seed result",
            )
        check(self.report["preservation"] == h.old["preservation_cells"], "E3 preservation")
        for k, v in self.preserve.items():
            check(v == h.old["family"][k], "E3 historical predicate")
        for k, v in q["learning"].items():
            check(v == h.old["learning"][k], "E3 half attribution")
        for k, v in (("family", "family_pass"), ("gain", "gain"), ("method", "method")):
            check(q["flags"][k] == h.old[v], "E3 decision")
        return q
