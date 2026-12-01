"""One public 40-update p=3 full/half pair. The caller owns the independent review."""

import argparse
import hashlib
import json
import os
import resource
import sys
import time
import traceback
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from topolab.problem import (
    FixedFaceSupportDefinition,
    MaterialDefinition,
    MeshDefinition,
    OptimizationDefinition,
    PointLoadDefinition,
    TopologyProblem,
)
from topolab.simp import ComplianceResult
from topolab.y_midplane import uses_y_midplane
from topolab.y_midplane_trajectory import MidplaneStep, full_terminal_analysis, run_midplane_steps

UPDATES = 40
COUNTS = (24, 12, 6)
RSS_LIMIT = 4 * 1024**3


def fixture(name: str) -> TopologyProblem:
    nx, ny, _ = COUNTS
    y = 5 if name == "eccentric" else 6
    node = 24 + (nx + 1) * (y + (ny + 1) * 3)
    supports = (FixedFaceSupportDefinition(axis="x", side="min"),)
    if name == "asymmetric_support":
        supports += (FixedFaceSupportDefinition(axis="y", side="min"),)
    return TopologyProblem(
        mesh=MeshDefinition(element_counts=COUNTS, lengths=(12.0, 6.0, 3.0)),
        material=MaterialDefinition(solid_modulus=1000.0, minimum_modulus=1.0, poisson_ratio=0.3),
        supports=supports,
        loads=(PointLoadDefinition(node=node, direction="y", magnitude=-1.0),),
        optimization=OptimizationDefinition(
            volume_fraction=0.5, filter_radius=1.5, max_iterations=UPDATES,
            penalty=3.0, minimum_density=0.001, move_limit=0.2,
        ),
    )


def initial_design() -> NDArray[np.float64]:
    ex = np.arange(np.prod(COUNTS)) % COUNTS[0]
    return 0.5 + 0.0625 * (2 * (ex % 2) - 1)


def fsync_directory(directory: Path) -> None:
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_json(path: Path, obj: Any) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, allow_nan=False, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(path.parent)


def write_arrays(path: Path, fields: dict[str, Any]) -> None:
    with path.open("xb") as stream:
        np.savez(stream, **fields)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(path.parent)


def peak_rss() -> int:
    # Darwin reports bytes. The outer launcher verifies the M2 host.
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def verify_rss() -> None:
    if peak_rss() > RSS_LIMIT:
        raise MemoryError("public role exceeded 4 GiB RSS")


def response(analysis: ComplianceResult, load_work: float) -> dict[str, Any]:
    return {
        "compliance": analysis.compliance,
        "sensitivity": analysis.sensitivity,
        "displacements": analysis.displacements,
        "reactions": analysis.reactions,
        "load_work": load_work,
    }


def state_fields(state: MidplaneStep) -> dict[str, Any]:
    return {
        "design": state.design,
        "physical": state.physical,
        "design_gradient": state.design_gradient,
        "volume_gradient": state.volume_gradient,
        "volume": float(np.mean(state.physical)),
        **response(state.analysis, state.load_work),
    }


def timed_arm(directory: Path, reduced: bool) -> dict[str, Any]:
    start = time.monotonic_ns()
    directory.mkdir()
    fsync_directory(directory.parent)
    problem = fixture("symmetric")
    if not uses_y_midplane(problem):
        raise ValueError("public fixture failed the positive branch")
    history: dict[str, list[Any]] = {}
    last = None
    for state in run_midplane_steps(
        problem, initial_design(), reduced=reduced, max_updates=UPDATES,
    ):
        for key, value in state_fields(state).items():
            history.setdefault(key, []).append(value)
        last = state
        verify_rss()
    if last is None or last.iteration != UPDATES or len(history["design"]) != UPDATES + 1:
        raise ValueError("incomplete 40-update trajectory")
    terminal = full_terminal_analysis(problem, last.physical) if reduced else last.analysis
    # Load work evaluated independently of ComplianceResult.compliance.
    load = problem.loads[0]
    if not isinstance(load, PointLoadDefinition) or load.direction != "y":
        raise ValueError("expected the frozen point load")
    final_work = float(load.magnitude * terminal.displacements[3 * load.node + 1])
    write_arrays(directory / "trajectory.npz", {k: np.stack(v) for k, v in history.items()})
    write_arrays(directory / "terminal.npz", response(terminal, final_work))
    verify_rss()
    stop = time.monotonic_ns()
    timing = {
        "arm": directory.name, "updates": UPDATES, "states": len(history["design"]),
        "full_solves": 1 if reduced else UPDATES + 1,
        "half_solves": UPDATES + 1 if reduced else 0,
        "start_monotonic_ns": start, "end_monotonic_ns": stop, "elapsed_ns": stop - start,
        "rss_bytes": peak_rss(),
    }
    write_json(directory / "timing.json", timing)
    return timing


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    root = parser.parse_args().output
    root.mkdir(exist_ok=False)
    fsync_directory(root.parent)
    pair_start = time.monotonic_ns()
    result: dict[str, Any] = {"paid_updates_per_arm": UPDATES}
    try:
        if sys.platform != "darwin" or os.uname().machine != "arm64":
            raise RuntimeError("requires native Darwin arm64")
        fixtures = []
        for name in ("symmetric", "eccentric", "asymmetric_support"):
            problem = fixture(name)
            fixtures.append({
                "name": name, "problem": problem.model_dump(mode="json"),
                "expected": name == "symmetric", "observed": uses_y_midplane(problem),
            })
        write_json(root / "branches.json", {"fixtures": fixtures})
        if any(f["observed"] != f["expected"] for f in fixtures):
            raise ValueError("public routing disagrees with the frozen branch expectations")

        full = timed_arm(root / "full", reduced=False)
        half = timed_arm(root / "half", reduced=True)
        result["full_elapsed_ns"] = full["elapsed_ns"]
        result["half_elapsed_ns"] = half["elapsed_ns"]
        result["savings_fraction"] = 1.0 - half["elapsed_ns"] / full["elapsed_ns"]
        if 10 * half["elapsed_ns"] <= 7 * full["elapsed_ns"]:
            result.update(
                exit_code=0, status="PUBLIC_PAIR_COMPLETE_PENDING_INDEPENDENT_PUBLIC_AUDIT"
            )
        else:
            result.update(exit_code=2, status="STOP_PUBLIC_TIME_SAVING_LT_30")
    except Exception as exc:
        traceback.print_exc()
        result.update(exit_code=1, status="STOP_PUBLIC_ERROR", error=repr(exc))
    result["sha256"] = {
        str(path.relative_to(root)): file_hash(path) for path in sorted(root.rglob("*"))
        if path.is_file()
    }
    result["rss_bytes"] = peak_rss()
    result["pair_elapsed_ns"] = time.monotonic_ns() - pair_start
    write_json(root / "pair.json", result)
    print(json.dumps(result, allow_nan=False, sort_keys=True), flush=True)
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
