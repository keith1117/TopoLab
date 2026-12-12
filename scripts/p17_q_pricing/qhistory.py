"""Audited scalar summaries only. No model, scientific payload or E3 file reader."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from pathlib import Path

Y = "Y/17"
U = "uniform"
V = "uniform-y-midplane"
PH = "physics_heuristic"
W = "W/17"
CONTROLS = (PH, "nearest_neighbor", "C/17", "uniform-homotopy")
SEEDS = (17, 29, 43)
MODELS = tuple(f"Y/{s}" for s in SEEDS)
ROUTES = ("s", "l", "h-", "h+")
EXTERNAL = ("pre", "cold", "exit", "close", "write")
INNER = ("input", "model", "project", "solve", "polish", "verify", "emit", "other", "fallback")
COUNTS = ("OC_updates", "full_FEM", "half_FEM", "polish_updates")
PINS = {
    key: value
    for key, value in (
        (
            "A/analysis/confirmed/queries.csv",
            "3c7f00accd2629b952b77b8213eebca2c3495434526d844dcc229d245ef5e1f9",
        ),
        (
            "A/analysis/e3-operation-counts.csv",
            "322291da3528bf2fb6d4556e1ec027eee8b0482b125bd1b35e7bebda28fe0b32",
        ),
        (
            "A/analysis/confirmed/historical.json",
            "b0fcbfaeef8737fda54fecb13215c0482a9e2b4444148c560d1ed94e715c4032",
        ),
        (
            "A/analysis/public-02/clocks.csv",
            "7114c255bb81161d3c9b34c9f6acf6535eafa71417de3d395f9941b2ee93b158",
        ),
        (
            "A/analysis/stress/group-host.json",
            "63f53556229c246cddfa9bf6daf783bd632bd4c8c65705e9c5ca3880abc6dab0",
        ),
        (
            "I/analysis/confirmation-02/clocks.csv",
            "3e9fd6595a630d0cf46eb4afee1c45cb356056f2e842a7864445c202986e5e81",
        ),
        (
            "I/review/design-01-metadata.json",
            "19893e6fdfaf832e068f1d81ad7d45e03e3c0b757eeff6f4d0ff889c7a334723",
        ),
        (
            "I/analysis/confirmation-02/verification.json",
            "bf573b98bf2ddee0b2226c8251330eb2d190369e9b3e99e565bf41a215161a92",
        ),
    )
}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(g: Path, name: str):
    p = g / name
    check(p.is_file() and not p.is_symlink(), f"missing {name}")
    raw = p.read_bytes()
    check(digest(raw) == PINS[name], f"changed {name}")
    if name.endswith(".csv"):
        return list(csv.DictReader(io.StringIO(raw.decode())))
    return json.loads(raw)


def read_metadata(path: Path):
    def fields(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs), "repeated JSON key")
        return obj

    def invalid(token):
        raise ValueError(f"invalid JSON number {token}")

    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=fields, parse_constant=invalid), digest(raw)


def truth(x):
    check(x in ("True", "False"), "unrecognized Boolean")
    return x == "True"


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def stratum(item):
    if item["route"] != "h":
        return item["route"]
    return "h+" if item["activated"] else "h-"


def validate_work(row, route, *, full=False):
    check(route in ROUTES and type(row["case_id"]) is str and row["case_id"], "identity")
    seed = row["seed"]
    check(type(seed) is int and seed in SEEDS, "unregistered seed")
    half = route.startswith("h")
    check(row["branch"] == ("y_midplane" if half else f"P-keep/{seed}"), "physical route")
    check(type(row["alpha"]) is float and 0 < row["alpha"] <= 1, "nonphysical alpha")
    check((row["alpha"] < 1) == (route == "h+"), "unexpected activation")
    for k in ("raw_sha256", "packet_numerical_sha256"):
        check(type(row[k]) is str and re.fullmatch("[0-9a-f]{64}", row[k]), f"invalid {k}")
    check(type(row["fallback"]) is bool, "invalid fallback flag")
    ns = row["ns"]
    check(set(ns) == {*EXTERNAL, *INNER, "guard", "selector"}, "ambiguous production stages")
    for k, value in ns.items():
        check(type(value) is int and value >= 0, f"invalid {k} clock")
    check(ns["guard"] + ns["selector"] <= ns["pre"], "guard/selector must lie within pre")
    check(
        type(row["wall_ns"]) is int and row["wall_ns"] == sum(ns[k] for k in (*EXTERNAL, *INNER)),
        "open wall clock",
    )
    check(
        (ns["model"] > 0) == full and ns["project"] > 0 and ns["solve"] > 0,
        "model, project or solve clock",
    )
    check((ns["fallback"] > 0) == row["fallback"], "unpriced or duplicated fallback")
    if full:
        check(all(ns[k] > 0 for k in ("cold", "exit", "write")), "missing public deployment cost")
    check(type(row["output_bytes"]) is int and row["output_bytes"] > 0, "output size")
    for k in COUNTS:
        check(type(row[k]) is int and row[k] >= 0, f"invalid {k}")
    oc, ff, hf, extra = (row[k] for k in COUNTS)
    check(0 < oc <= (720 if row["fallback"] else 360) and 0 <= extra <= min(20, oc), "update count")
    check(ff > 0 and ff + hf <= 726 and (hf > 0) == half, "production FEM counts")
    check(not extra or (not half and ns["polish"] > 0), "polish work not priced")
    if half:
        check(extra == 0 and 1 < hf <= 361 and hf - 1 <= oc, "invalid half trajectory")
        if not row["fallback"]:
            check(hf == oc + 1 and ff == 1, "half solve count changed")
    elif not row["fallback"]:
        check(ff in (oc + 2, oc + 3), "unexpected full solve count")


def check_quality(row):
    r, vol = row["first_ratio"], row["first_volume_error"]
    check(row["audited"] is True, "missing independent physical audit")
    check(number(r) and r > 0 and number(vol) and vol >= 0, "terminal scalar")
    check(type(row["converged"]) is bool, "missing convergence flag")
    if row["fallback"]:
        check(type(row["fallback_passed"]) is bool, "missing fallback audit")
    if not row["converged"] or vol > 0.005 or r > 1.0025:
        return "failed"
    return "original" if r <= 1.001 else "engineering_band"


class History:
    """Complete 401-query E3 baseline reconstructed from A and I summary tables."""

    def __init__(self, g: Path):
        base = pinned(g, "A/analysis/confirmed/queries.csv")
        ops = pinned(g, "A/analysis/e3-operation-counts.csv")
        self.old = pinned(g, "A/analysis/confirmed/historical.json")
        summary = pinned(g, "I/review/design-01-metadata.json")["summary"]
        indexed = {r["short"]: r for r in summary}
        self.ids = [r["case_id"] for r in base if r["method"] == U]
        check(len(set(self.ids)) == len(self.ids) == len(indexed) == 18, "case census")
        self.meta = {i: indexed[i[10:18]] for i in self.ids}
        self.route = {i: stratum(m) for i, m in self.meta.items()}
        check(Counter(self.route.values()) == {"s": 3, "l": 10, "h-": 3, "h+": 2}, "routes")
        self.half = [i for i in self.ids if self.route[i][0] == "h"]
        self.groups = {
            "all": self.ids,
            "target": [
                i
                for i, m in self.meta.items()
                if m["grid"] == [24, 12, 6] and m["direction"] == "y" and m["v"] < 0.55
            ],
            "large": [i for i in self.ids if self.route[i] != "s"],
            "small": [i for i in self.ids if self.route[i] == "s"],
        }
        for scale in ("large", "small"):
            for axis in "yz":
                self.groups[f"{scale}-{axis}"] = [
                    i for i in self.groups[scale] if self.meta[i]["direction"] == axis
                ]
        check([len(x) for x in self.groups.values()] == [18, 13, 15, 3, 14, 1, 1, 2], "groups")
        self.methods = tuple(self.old["method_quality_and_fallback_tables"])
        self.all = {(i, m) for i in self.ids for m in self.methods if m != V or i in self.half}
        self.learned = {(i, s) for i in self.ids for s in SEEDS}
        self.rows, self.ops, self.prices = {}, {}, {}
        for j, (r, op) in enumerate(zip(base, ops, strict=True), 1):
            key = i, m = r["case_id"], r["method"]
            check(key == (op["case_id"], op["method"]) and key not in self.rows, "identity")
            check(int(r["ordinal"]) == j + 18 and int(op["ordinal"]) == j, "query order")
            check(r["route"] == op["route"] == self.route[i][0], "E3 route")
            price = float(r["original_seconds"])
            check(price == float(op["charged_seconds"]) and price > 1, "E3 price")
            if m in (*MODELS, U, V):
                costs = [float(r["E3_" + k]) for k in (*EXTERNAL, "compute")]
                check(
                    min(costs) >= 0 and abs(math.fsum(costs) + 1 - price) <= 1e-9, "E3 components"
                )
            self.rows[key], self.ops[key], self.prices[key] = r, op, price
        check(set(self.rows) == self.all and len(self.all) == 401, "401 identities")
        for i in self.ids:
            v, b, move = (self.meta[i][k] for k in ("v", "rho_min", "move"))
            alpha = (
                min(1.0, (move / 4) / max(v - b, 1 - v))
                if i in self.half and v - b < 2 * move
                else 1.0
            )
            check(self.meta[i]["alpha"] == alpha, "I physical activation mismatch")
        self.old_status = {}
        for k, r in self.rows.items():
            self.old_status[k] = {
                "actual": truth(r["E3_success_original_method"]),
                "common": truth(r["E3_success_common"]),
                "tier": r["tier_E3"],
                "fallback": truth(r["fallback_E3"]),
                "ratio": float(r["first_ratio_E3"]) if r["first_ratio_E3"] else None,
                "volume_error": float(r["first_volume_error_E3"])
                if r["first_volume_error_E3"]
                else None,
            }
            check(float(r["uniform_original"]) == self.prices[k[0], U], "E3 denominator")

    def validate(self, rows):
        result = {}
        for r in rows:
            key = i, seed = r["case_id"], r["seed"]
            check(key in self.learned and key not in result, "unknown or duplicate reviewed row")
            validate_work(r, self.route[i])
            check(r["alpha"] == self.meta[i]["alpha"], "wrong physical coefficient")
            check_quality(r)
            result[key] = r
        check(set(result) == self.learned, "all 54 audited starts required")
        return result
