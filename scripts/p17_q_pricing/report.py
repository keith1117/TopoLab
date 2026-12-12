"""E5-Q development forecast. Input is reviewed scalar metadata only, never archived fields."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from qgates import Gates
from qhistory import PINS, History, check, digest, read_metadata
from qprice import MODES, Engine
from qpublic import Sources
from qresample import DRAWS, bootstrap, orders


def save(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True, allow_nan=False, indent=2, ensure_ascii=False)
        f.write("\n")


def table(path, seq):
    with path.open("x", encoding="utf-8", newline="") as f:
        csvout = csv.DictWriter(f, fieldnames=list(seq[0]))
        csvout.writeheader()
        csvout.writerows(seq)


def run(public_root, rows, pairs, out, *, draw_count=DRAWS, software_test=False):
    t0, start = time.monotonic_ns(), datetime.now(UTC).isoformat()
    check(draw_count == DRAWS or software_test, "frozen analysis requires 10,000 draws")
    rowdata, r_hash = read_metadata(rows)
    pairdata, p_hash = read_metadata(pairs)
    hist = History(public_root)
    prior = Gates(hist).check_baseline()
    reviewed = hist.validate(rowdata["rows"])
    supply = Sources(public_root, pairdata["pairs"])
    engine = Engine(hist, supply, reviewed)
    gates = Gates(hist, reviewed)
    context = engine.context(supply.routes)
    explain = []
    prices = {mode: engine.price(context, mode, explain) for mode in MODES}
    check(len(explain) == 54 * len(MODES), "missing candidate rows")
    centers = {k: gates.describe(v) for k, v in prices.items()}
    centers["E3"] = prior
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    table(out / "queries.csv", engine.query_table(prices, gates))
    table(out / "candidate-costs.csv", explain)
    save(out / "calibration.json", supply.explain())
    save(out / "quality.json", gates.report)
    save(out / "centers.json", centers)
    save(out / "orders.json", orders(engine, gates))
    fields = ["design", "draw", "selection"]
    for mode in MODES:
        fields.extend(
            mode + "_" + k
            for k in ("17", "29", "43", "method", "gain", "family", "joint", "max_gap_17_43")
        )
    with (out / "draws.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        sensitivity = {
            d: bootstrap(engine, gates, d, writer, n=draw_count) for d in ("cohort", "batch")
        }
    save(out / "sensitivity.json", sensitivity)
    scripts = Path(__file__).parent
    manifest = {
        "scope": "software-only synthetic metadata test"
        if software_test
        else "E5-Q development forecast",
        "independent_release": False,
        "formal_result": False,
        "unseen_samples": 0,
        "time_unit": "seconds unless ns specified",
        "modes": MODES,
        "audited_source_sha256": r_hash,
        "calibration_source_sha256": p_hash,
        "historical_summary_sha256": PINS,
        "implementation_sha256": {
            p.name: digest(p.read_bytes()) for p in sorted(scripts.glob("*.py"))
        },
        "output_sha256": {p.name: digest(p.read_bytes()) for p in sorted(out.iterdir())},
        "python": sys.version,
        "start_utc": start,
        "through_utc": datetime.now(UTC).isoformat(),
        "software_ns_to_inventory": time.monotonic_ns() - t0,
        "incomplete_strata_warning": "Single pairs do not estimate within-stratum variance.",
        "important": "No replay pre/cold/model-free wall price was substituted for a deployment.",
    }
    save(out / "inventory.json", manifest)
    return manifest


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("public-root", "rows", "pairs", "out"):
        parser.add_argument("--" + option, required=True, type=Path)
    args = parser.parse_args()
    z = run(args.public_root, args.rows, args.pairs, args.out)
    print("Forecast saved. Independent review pending.", z["through_utc"], flush=True)


if __name__ == "__main__":
    main()
