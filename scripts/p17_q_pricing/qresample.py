"""Frozen whole-pair resampling. Synthetic frequencies have no population interpretation."""

from __future__ import annotations

import hashlib
import json
import math
import random
from array import array
from collections import Counter, defaultdict

from qhistory import ROUTES, U, check
from qprice import MODES

SEED = 5171229
DRAWS = 10_000


def selections(src, design, n):
    rng = random.Random(SEED)
    route = src.routes
    strata = defaultdict(list)
    batches = defaultdict(list)
    fixtures = defaultdict(list)
    for key, m in src.meta.items():
        if m["source"] == "A":
            strata[("A" + m["t"], m["cohort"])].append(key)
            batches[m["batch"]].append(key)
        elif m["t"] == "h+":
            fixtures[m["fixture"]].append(key)
    check(len(batches) == 8 and all(len(x) == 5 for x in batches.values()), "A batch crossover")
    check(len(fixtures) == 2 and all(len(x) == 2 for x in fixtures.values()), "I repeat structure")
    for _ in range(n):
        d = {k: [] for k in route}
        if design == "cohort":
            for (k, _), idx in sorted(strata.items()):
                d[k].extend(rng.choices(idx, k=len(idx)))
            d["Ih+"] = rng.choices(route["Ih+"], k=4)
        elif design == "batch":
            for name in rng.choices(sorted(batches), k=8):
                for key in batches[name]:
                    d["A" + src.meta[key]["t"]].append(key)
            for f in rng.choices(sorted(fixtures), k=2):
                d["Ih+"].extend(fixtures[f])
        else:
            raise ValueError("unknown resampling design")
        for t in ("s", "l", "h-"):
            d["I" + t] = list(route["I" + t])
        # The two repeated calibration strata share the same public sessions.
        # Align by registered occurrence within each stratum, never by performance.
        quantiles = [rng.random() for j in range(max(len(route["Q" + t]) for t in ROUTES))]
        for t in ROUTES:
            pool = route["Q" + t]
            d["Q" + t] = [pool[math.floor(q * len(pool))] for q in quantiles[: len(pool)]]
        yield d


def subgroups(src):
    r = src.routes
    for order in ("YU", "UY"):
        chosen = {}
        for k, ids in r.items():
            chosen[k] = (
                ids if k.startswith("Q") else [j for j in ids if src.meta[j]["arms"] == order]
            )
        yield "arm_" + order, chosen, [k for k, ids in chosen.items() if not ids]
    for field in ("versions", "cohort", "batch"):
        for value in sorted({m[field] for m in src.meta.values() if field in m}):
            chosen = dict(r)
            missing = []
            for t in ("s", "l", "h-"):
                k = "A" + t
                idx = [j for j in r[k] if src.meta[j][field] == value]
                if idx:
                    chosen[k] = idx
                else:
                    missing.append(k)
            yield "A_" + field + "_" + str(value), chosen, missing
    for field in ("fixture", "half_order"):
        for value in sorted({src.meta[j][field] for j in r["Ih+"]}):
            idx = [j for j in r["Ih+"] if src.meta[j][field] == value]
            yield "I_" + field + "_" + value, {**r, "Ih+": idx}, []
    for t in ("s", "l", "h-"):
        k = "A" + t
        for f in sorted({src.meta[j]["fixture"] for j in r[k]}):
            idx = [j for j in r[k] if src.meta[j]["fixture"] == f]
            yield "A_fixture_" + f, {**r, k: idx, "I" + t: []}, ["I" + t]
    for order in ("YR", "RY"):
        chosen = dict(r)
        missing = []
        for t in ROUTES:
            idx = [j for j in r["Q" + t] if src.pairs[j]["order"] == order]
            if idx:
                chosen["Q" + t] = idx
            else:
                missing.append("Q" + t)
        yield "calibration_" + order, chosen, missing


def orders(engine, gates):
    out = {}
    ordered = {}
    for label, draw, partial in subgroups(engine.s):
        context = engine.context(draw)
        bundle = {"indices": draw, "not_separately_identified": partial, "results": {}}
        for mode in MODES:
            costs = engine.price(context, mode)
            scores, flags = gates.score(costs)
            bundle["results"][mode] = {"scores": scores, "flags": flags}
            if label.startswith("arm_"):
                ordered[label[-2:], mode] = costs
        out[label] = bundle
    out["historical_arm_order"] = {"results": {}}
    for mode in MODES:
        costs = {}
        for key, r in engine.h.rows.items():
            i, m = key
            order = r["E3_order"]
            if m in ("Y/29", "Y/43"):
                order = "YU" if int(r["ordinal"]) < int(engine.h.rows[i, U]["ordinal"]) else "UY"
            costs[key] = ordered[order, mode][key]
        scores, flags = gates.score(costs)
        out["historical_arm_order"]["results"][mode] = {"scores": scores, "flags": flags}
    return out


def bootstrap(engine, gates, design, writer, n=DRAWS):
    check(n >= 40, "diagnostic draw count")
    modes = tuple(MODES) if design == "cohort" else ("central", "observed_drift", "joint")
    samples = {mode: defaultdict(lambda: array("d")) for mode in modes}
    counts = {mode: Counter() for mode in modes}
    lookup = {k: {u: i for i, u in enumerate(ids)} for k, ids in engine.s.routes.items()}
    fingerprint = hashlib.sha256()
    worst = {}
    for j, draw in enumerate(selections(engine.s, design, n)):
        idx = {k: [lookup[k][v] for v in ids] for k, ids in draw.items()}
        line = json.dumps(idx, sort_keys=True, separators=(",", ":"))
        fingerprint.update((line + "\n").encode())
        context = engine.context(draw)
        rec = {"design": design, "draw": j, "selection": line}
        for mode in modes:
            costs = engine.price(context, mode)
            values, flags = gates.score(costs)
            if j == 0 or j == n - 1:
                check(gates.describe(costs)["flags"] == flags, "draw integrity")
            for k, v in values.items():
                samples[mode][k].append(v)
            counts[mode].update({k: int(v) for k, v in flags.items()})
            rec.update({mode + "_" + k: int(v) for k, v in flags.items()})
            gap = values["max_gap_17_43"]
            rec[mode + "_max_gap_17_43"] = gap
            if mode not in worst or gap > worst[mode]["max_gap_17_43"]:
                worst[mode] = {"draw": j, "indices": idx, "max_gap_17_43": gap, "flags": flags}
        writer.writerow(rec)
    low, high = math.ceil(n * 0.025) - 1, math.ceil(n * 0.975) - 1
    results = {}
    for mode in modes:
        bounds = {}
        for k, x in samples[mode].items():
            y = sorted(x)
            bounds[k] = {
                "lower": y[low],
                "upper": y[high],
                "min": y[0],
                "max": y[-1],
                "mean": math.fsum(y) / n,
            }
        thresholds = gates.thresholds({k: v["upper"] for k, v in bounds.items()})
        by_seed = {
            s: all(v["supported"] for k, v in thresholds.items() if k.startswith("Y/" + s + "_"))
            and gates.quality_ok[s]
            for s in ("17", "29", "43")
        }
        method = (
            all(v["supported"] for k, v in thresholds.items() if k.startswith("Y/17_"))
            and gates.main
        )
        gain = all(thresholds[k]["supported"] for k in ("learning_M", "learning_S")) and gates.half
        family = by_seed["17"] and (by_seed["29"] or by_seed["43"]) and all(gates.preserve.values())
        supported = method and gain and family and bounds["max_gap_eligible"]["upper"] < 0.0
        results[mode] = {
            "bounds": bounds,
            "thresholds_at_upper": thresholds,
            "joint_draw_counts": dict(counts[mode]),
            "worst": worst[mode],
            "adverse_support": {
                "method": method,
                "gain": gain,
                "family": family,
                "seed": by_seed,
                "strict_joint_margin": supported,
            },
        }
    return {
        "design": design,
        "draws": n,
        "seed": SEED,
        "ordered_choices_sha256": fingerprint.hexdigest(),
        "zero_indexed_ranks": [low, high],
        "models": results,
    }
