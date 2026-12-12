"""Crossed D measurements, public I and full/replay calibrations in seconds."""

from __future__ import annotations

import math
from collections import defaultdict
from statistics import fmean

from qhistory import (
    COUNTS,
    EXTERNAL,
    PH,
    PINS,
    ROUTES,
    U,
    V,
    Y,
    check,
    check_quality,
    pinned,
    truth,
    validate_work,
)

PARTS = (*EXTERNAL, "input", "model", "emit", "other")
NUMERIC = ("solve", "polish", "verify")


def seconds(row, *keys):
    return sum(row["ns"][k] for k in keys) / 1e9


def aggregate(samples):
    seq = list(samples)
    check(seq, "empty paired cohort")
    return {k: math.fsum(v[k] for v in seq) / len(seq) for k in seq[0]}


# Repeated strata are coupled by session in qresample.selections. The resource
# preflight is deliberately absent. Match the two closed batches in original order.
CALIBRATION = (
    ("candidate-s0", "s", "YR"),
    ("candidate-h2", "h+", "RY"),
    ("candidate-h4", "h-", "YR"),
    ("exact-h2", "h+", "YR"),
    ("exact-l2", "l", "RY"),
    ("exact-s0", "s", "RY"),
)


def calibrations(pairs):
    result, inputs = {}, {}
    schedule = tuple((p["id"], p["stratum"], p["order"]) for p in pairs)
    check(schedule == CALIBRATION, "expected only the six registered pairs in order")
    for p in pairs:
        key, t = p["id"], p["stratum"]
        y, r = p["full"], p["replay"]
        validate_work(y, t, full=True)
        validate_work(r, t)
        for k in (
            "case_id",
            "seed",
            "branch",
            "alpha",
            "raw_sha256",
            "packet_numerical_sha256",
            "fallback",
            *COUNTS,
        ):
            check(y[k] == r[k], f"unmatched calibration {key} {k}")
        check(y.get("problem_sha256") == r.get("problem_sha256"), "unmatched calibration problem")
        check(y["seed"] == 17, "calibration seed")
        check(not r["fallback"] and check_quality(r) != "failed", "failed calibration")
        fixture = key.split("-")[1]
        identity = (r["case_id"], r["raw_sha256"], r["alpha"])
        check(inputs.setdefault(fixture, identity) == identity, "changed repeat input")
        # Neither archived-reading overhead nor model-free wall time is a deployed price.
        result[key] = {
            "outer": seconds(y, *EXTERNAL),
            "aux": seconds(y, "model", "input", "emit", "other"),
            "project_delta": seconds(y, "project") - seconds(r, "project"),
            "y_solve": seconds(y, *NUMERIC),
            "r_solve": seconds(r, *NUMERIC),
            "y_fallback": seconds(y, "fallback"),
            "r_fallback": seconds(r, "fallback"),
            "write": seconds(y, "write"),
            "emit": seconds(y, "emit"),
            "probe_bytes": r["output_bytes"],
            "full_bytes": y["output_bytes"],
            "model": seconds(y, "model"),
            "pre": seconds(y, "pre"),
            "guard": seconds(y, "guard"),
            "selector": seconds(y, "selector"),
            "cold": seconds(y, "cold"),
            "exit": seconds(y, "exit"),
            "close": seconds(y, "close"),
            "y_project": seconds(y, "project"),
            "r_project": seconds(r, "project"),
            "charged": 1 + y["wall_ns"] / 1e9,
        }
    check({p["stratum"] for p in pairs} == set(ROUTES), "missing calibration stratum")
    return result


def _outer(r):
    return math.fsum(float(r[k]) for k in EXTERNAL)


def _control(r):
    # The worker's actual waits remain in the evidence. Credit none to Y.
    return _outer(r) - float(r.get("guard", 0)) - float(r.get("select", 0))


def _fem_count(row):
    if "fem" in row:
        return int(row["fem"])
    return int(row["full_FEM"]) + int(row["half_FEM"])


def _public(rows, guard_topup, prior=None):
    y = rows[Y]
    v = rows.get(V)
    for m in rows:
        r = rows[m]
        check(not truth(r["fallback"]), "public fallback requires separated costs")
        if m == PH:
            check(
                abs(float(r["wall"]) - float(r["in_role"]) - float(r["write"])) <= 1e-8,
                "in-role clock",
            )
            continue
        inner = sum(float(r[k]) for k in ("model", "solve", "other"))
        check(abs(1 + inner + _outer(r) - float(r["charged"])) <= 1e-8, "open D/I deployment clock")
        check(_control(r) > 0 and (m == Y) == (float(r["model"]) > 0), "arm time")
        check(
            abs(sum(int(r[k + "_ns"] or 0) for k in NUMERIC) / 1e9 - float(r["solve"])) <= 1e-8,
            "D/I numerical work not exclusive",
        )
    project = int(y["project_ns"]) / 1e9
    n = _fem_count(y)
    x = {k: float(y[k]) for k in EXTERNAL}
    x["pre"] += guard_topup
    x.update(input=int(y["input_ns"]) / 1e9, emit=int(y["emit_ns"]) / 1e9, model=float(y["model"]))
    x["other"] = float(y["other"]) - project - x["input"] - x["emit"]
    check(x["other"] >= 0, "overlapping Y work")
    x.update(
        outer=sum(x[k] for k in EXTERNAL),
        aux=x["input"] + x["emit"] + x["model"] + x["other"],
        guard=float(y.get("guard", 0)) + float(y.get("select", 0)) + guard_topup,
        project=project,
        solve=float(y["solve"]),
        fem=n,
        oc=int(y["OC_updates"]),
        U_outer=_control(rows[U]),
        V_outer=_control(v) if v else 0.0,
        V_solve=float(v["solve"]) if v else 0.0,
        V_fem=_fem_count(v) if v else 0.0,
    )
    if prior:
        for m, label in ((Y, "Y"), (U, "U"), (V, "V")):
            if m not in rows:
                continue
            check(
                rows[m]["digest"] == prior[m]["digest"]
                and rows[m]["OC_updates"] == prior[m]["OC_updates"],
                "A paired work differs",
            )
            for tag, records in (("C", prior), ("D", rows)):
                x[tag + "_" + label] = float(records[m]["solve"])
        x["physics_delta"] = float(rows[PH]["charged"]) - float(prior[PH]["charged"])
    check(
        abs(1 + x["outer"] + x["aux"] + project + x["solve"] - float(y["charged"]) - guard_topup)
        <= 1e-8,
        "D/I reconstruction",
    )
    return x


class Sources:
    """All paired arms share a draw. No startup, model, exit or writer credit from replay."""

    def __init__(self, g, pairs):
        self.cal = calibrations(pairs)
        self.pairs = {p["id"]: p for p in pairs}
        self.pools = defaultdict(list)
        for p in pairs:
            self.pools["Q" + p["stratum"]].append(p["id"])
        review = pinned(g, "I/analysis/confirmation-02/verification.json")
        check(
            review["rows"] == 31
            and review["original_numerical_rows"] == 23
            and review["new_numerical_rows"] == 8
            and review["clocks"] == PINS["I/analysis/confirmation-02/clocks.csv"],
            "I independent coverage",
        )
        self.samples, self.meta = {}, {}
        ir = defaultdict(dict)
        iclocks = pinned(g, "I/analysis/confirmation-02/clocks.csv")
        check(sum(truth(r["resolved"]) for r in iclocks) == 23, "I numerical class count")
        for r in iclocks:
            rep = iclocks[int(r["representative"])]
            check(
                truth(rep["resolved"])
                and int(rep["rechecked_FEM"]) > 0
                and all(
                    rep[k] == r[k] for k in ("identity", "method", "case_id", "OC_updates", "fem")
                ),
                "unverified I class or duplicate identity",
            )
            if r["method"] == "ref":
                continue
            key = "I-" + r["fixture"] + "-" + r["group"]
            check(r["method"] not in ir[key], "duplicate I arm")
            ir[key][r["method"]] = r
        for key, rows in ir.items():
            y = rows[Y]
            f = y["fixture"]
            t = f[0] if f[0] != "h" else ("h+" if float(y["alpha"]) < 1 else "h-")
            check((y["worker"] == "I") == (t == "h+"), "wrong I worker")
            check(set(rows) == ({Y, U, PH, V} if t[0] == "h" else {Y, U, PH}), "I paired controls")
            m = list(rows)
            self.pools["I" + t].append(key)
            self.samples[key] = _public(rows, 0.0)
            self.meta[key] = {
                "source": "I",
                "fixture": f,
                "t": t,
                "arms": "YU" if m.index(Y) < m.index(U) else "UY",
                "half_order": ("YV" if m.index(Y) < m.index(V) else "VY") if V in m else None,
            }
        ahost = {r["id"]: r for r in pinned(g, "A/analysis/stress/group-host.json")}
        ar = defaultdict(lambda: defaultdict(dict))
        for r in pinned(g, "A/analysis/public-02/clocks.csv"):
            if r["method"] == "ref":
                continue
            rows = ar[r["id"]][r["tag"]]
            check(r["method"] not in rows, "duplicate A public row")
            rows[r["method"]] = r
        for key, versions in ar.items():
            y = versions["D"][Y]
            t = y["route"] if y["route"] != "h" else "h-"
            self.pools["A" + t].append(key)
            self.meta[key] = {
                "source": "A",
                "fixture": y["fixture"],
                "t": t,
                "arms": y["arms"],
                "versions": y["versions"],
                "batch": y["batch"],
                "cohort": ahost[key]["cohort"],
            }
            guard = fmean(self.samples[i]["guard"] for i in self.pools["I" + t])
            self.samples[key] = _public(versions["D"], guard, versions["C"])
        check(
            [len(self.pools[k]) for k in ("As", "Al", "Ah-", "Is", "Il", "Ih-", "Ih+")]
            == [24, 8, 8, 1, 1, 1, 4],
            "public sample counts",
        )
        self.routes = {k: tuple(self.pools[k]) for k in sorted(self.pools)}
        self.rate_floor = min(
            self.samples[i]["solve"] / self.samples[i]["fem"]
            for k in ("Ah-", "Ih-", "Ih+")
            for i in self.routes[k]
        )
        self.source_center = self.public(self.routes)
        self.uncorrected = {}
        for key, stats in self.cal.items():
            t = self.pairs[key]["stratum"]
            default = self.source_center[t]
            estimate = (
                1
                + default["outer"]
                + default["aux"]
                + stats["r_project"]
                + stats["r_solve"]
                + stats["r_fallback"]
            )
            self.uncorrected[key] = {
                "predicted": estimate,
                "actual": stats["charged"],
                "actual_minus_prediction": stats["charged"] - estimate,
            }
        self.adverse = {}
        for t in ROUTES:
            # One entire calibration pair. No componentwise mixing across sessions.
            self.adverse[t] = max(
                self.routes["Q" + t], key=lambda k: self.uncorrected[k]["actual_minus_prediction"]
            )

    def public(self, draw):
        out = {}
        for t in ROUTES:
            a_ids = draw["A" + ("h-" if t == "h+" else t)]
            i_ids = draw["I" + t]
            a = aggregate(self.samples[x] for x in a_ids)
            idx = i_ids if t == "h+" else (*a_ids, *i_ids)
            template = self.samples[self.routes["I" + t][0]]
            d = aggregate({k: self.samples[x][k] for k in template} for x in idx)
            for m in ("Y", "U", "V"):
                if "C_" + m in a:
                    d["drift_" + m] = a["D_" + m] / a["C_" + m]
            d["physics_delta"] = a["physics_delta"]
            d["U_outer"] = min(a["U_outer"], d["U_outer"])
            d["V_outer"] = min(a["V_outer"], d["V_outer"])
            d["I_drift"] = (
                ((d["solve"] / d["fem"]) / (d["V_solve"] / d["V_fem"])) if t == "h+" else 1.0
            )
            out[t] = d
        return out

    def adjustment(self, t, draw, worst=False):
        keys = [self.adverse[t]] if worst else draw["Q" + t]
        cal = aggregate(self.cal[x] for x in keys)
        src = self.source_center[t]
        return {
            "outer": max(0.0, cal["outer"] - src["outer"]),
            "aux": max(0.0, cal["aux"] - src["aux"]),
            "project": max(0.0, cal["project_delta"]),
            "work_factor": max(1.0, cal["y_solve"] / cal["r_solve"]),
            "fallback_factor": max(1.0, cal["y_fallback"] / cal["r_fallback"])
            if cal["r_fallback"]
            else 1.0,
            "bytes": cal["probe_bytes"],
            "writer": cal["write"] + cal["emit"],
        }

    def explain(self):
        info = {}
        for key, p in self.pairs.items():
            info[key] = {
                "stratum": p["stratum"],
                "order": p["order"],
                "packet": p["full"]["packet_numerical_sha256"],
                "raw_digest": p["full"]["raw_sha256"],
                **self.cal[key],
                **self.uncorrected[key],
                "case_id": p["full"]["case_id"],
                "full_ns": p["full"]["ns"],
                "replay_ns": p["replay"]["ns"],
                "counts": {k: p["full"][k] for k in COUNTS},
            }
        return {
            "observations": info,
            "source_mean": self.source_center,
            "public_block_meta": self.meta,
            "pools": self.routes,
            "minimum_public_half_seconds_per_FEM": self.rate_floor,
            "adverse_pair": self.adverse,
            "calibration": {t: self.adjustment(t, self.routes) for t in ROUTES},
            "single_pair_strata": [t for t in ROUTES if len(self.routes["Q" + t]) == 1],
            "independent_I_dispatches": 1,
            "logical_I_groups": 7,
        }
