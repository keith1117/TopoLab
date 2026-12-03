"""Exercise the actual isolated reference producer and reference auditor on one public Hex8."""

import argparse
import json
import math
import platform
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "src")]
import p17_y_midplane_cases as cases  # noqa: E402

from topolab.experiment import ExperimentCase  # noqa: E402
from topolab.problem import TopologyProblem  # noqa: E402

# A fully dense unit cube, axial unit traction, E=1 and nu=0 has the exact
# displacement u=(x,0,0), compliance F^2 L/(EA)=1. The Hex8 space includes
# that displacement. The two controls are fixed before producing the row.
PUBLIC_COMPLIANCE = 1.0
DRIFT_FACTOR = 1.00001
PROBLEM = {
    "mesh": {"element_counts": [1, 1, 1], "lengths": [1.0, 1.0, 1.0]},
    "material": {"solid_modulus": 1.0, "minimum_modulus": 0.001, "poisson_ratio": 0.0},
    "supports": [{"axis": "x", "side": "min"}],
    "loads": [{"kind": "face", "axis": "x", "side": "max", "direction": "x", "total": 1.0}],
    "optimization": {
        "volume_fraction": 1.0,
        "filter_radius": 1.5,
        "max_iterations": 360,
        "convergence_tolerance": 0.01,
        "penalty": 3.0,
    },
}


def controls(root, case_id):
    # Keep other methods in the manifest, as for an exposed case. The
    # reference-only child receives no content-read grant for these four files.
    paths, hashes = {}, {}
    for key, method in {
        "ordinary": "plain-P/17",
        "h": "H/17",
        "keep": "P-keep/17",
        "uniform": "uniform",
    }.items():
        path = root / f"{key}-control.json"
        paths[key] = str(path)
        hashes[key] = cases.write(path, {"public": True, "method": method, "case_id": case_id})
    for label, expected in (("positive", PUBLIC_COMPLIANCE), ("drift", DRIFT_FACTOR)):
        directory = root / label
        directory.mkdir(mode=0o700)
        control = directory / "reference-control.json"
        ref_sha = cases.write(
            control,
            {
                "phase": "reference",
                "method": "uniform",
                "case_id": case_id,
                "attempt_accepted": True,
                "fallback_occurred": False,
                "terminal_compliance": expected,
            },
        )
        cases.write(
            directory / "controls.json",
            {
                "case_id": case_id,
                "paths": {**paths, "reference": str(control)},
                "sha256": {**hashes, "reference": ref_sha},
            },
        )


def run(root, commit, seconds):
    started = time.monotonic()
    cases.require(0 < seconds <= 240 and math.isfinite(seconds), "invalid public wall limit")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=REPO).strip()
    brand = subprocess.check_output(
        ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"], text=True
    ).strip()
    cases.require(
        head == commit and platform.machine() == "arm64" and brand == "Apple M2",
        "public source or native environment differs",
    )
    cases.require(root.is_absolute() and root == root.resolve(), "public root must be canonical")
    root.mkdir(mode=0o700)

    def deadline():
        return started + seconds

    problem = root / "problem.json"
    cases.write(problem, PROBLEM)
    case_id = ExperimentCase.from_problem(TopologyProblem.model_validate(PROBLEM)).case_id
    controls(root, case_id)
    ref_home = root / "reference"
    ref_home.mkdir(mode=0o700)
    ref = ref_home / "row.json"
    code, produced = cases.invoke(
        root / "produce-reference",
        [cases.SCIENCE, "reference", "--problem", problem, "--output", ref],
        deadline,
        entry=cases.SCIENCE,
        reads=[problem],
        writable=[ref_home],
    )
    cases.check_producer(ref, produced, code, "reference")
    decisions = {}
    for label, status, exitcode in (
        ("positive", "PASS_INDEPENDENT_REFERENCE", 0),
        ("drift", "INDETERMINATE_REFERENCE_DRIFT", 1),
    ):
        directory = root / label
        manifest = directory / "controls.json"
        code, decision = cases.reference_review(
            directory / "review-reference",
            problem,
            ref,
            manifest,
            commit,
            deadline,
            allowed=(exitcode,),
        )
        cases.require(
            code == exitcode
            and decision["status"] == status
            and decision["case_id"] == case_id
            and decision["science_commit"] == commit
            and decision["contract_sha256"] == cases.custody.CONTRACT_SHA
            and decision["reference_sha256"] == cases.digest(ref)
            and decision["controls_sha256"] == cases.digest(manifest)
            and decision["problem_sha256"] == cases.digest(problem)
            and decision["terminal"]["quality_passed"] is True
            and decision["terminal"]["audit_fem"] >= 2
            and (decision["relative_drift"] <= 1e-9) == (label == "positive"),
            f"unexpected original {label} reference decision",
        )
        decisions[label] = decision
    cases.require(
        decisions["positive"]["terminal"] == decisions["drift"]["terminal"]
        and decisions["positive"]["R5_reference"] == PUBLIC_COMPLIANCE
        and decisions["drift"]["R5_reference"] == PUBLIC_COMPLIANCE * DRIFT_FACTOR
        and time.monotonic() < deadline(),
        "public pair changed more than its registered reference comparator or exceeded time",
    )
    code, bands = cases.invoke(
        root / "quality-boundaries",
        [
            cases.AUDIT,
            "--public-quality-boundaries",
            "--contract-sha256",
            cases.custody.CONTRACT_SHA,
            "--science-commit",
            commit,
        ],
        deadline,
        entry=cases.AUDIT,
    )
    cases.require(
        code == 0
        and bands["status"] == "PASS_PUBLIC_QUALITY_BOUNDARIES"
        and bands["contract_sha256"] == cases.custody.CONTRACT_SHA
        and bands["science_commit"] == commit
        and time.monotonic() < deadline(),
        "public quality boundary role did not return a bound decision",
    )
    for row in bands["decisions"]:
        if row["status"] != "INDETERMINATE":
            cases.check_classification(
                row["ratio"], row["fallback_triggered"], row["status"], row["quality_band"]
            )
    return {
        "status": "PASS_PUBLIC_REFERENCE_PATH",
        "contract_sha256": cases.custody.CONTRACT_SHA,
        "science_commit": commit,
        "case_id": case_id,
        "decisions": decisions,
        "quality_boundaries": bands,
        "dispatched_public_children": 4,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--seconds", required=True, type=float)
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.commit, args.seconds), sort_keys=True), flush=True)
