"""Independently check the archived one-shot synthetic y-midplane pair."""

import argparse
import hashlib
import json
import math
import resource
import sys
from pathlib import Path

import numpy as np

from topolab.fem import build_constrained_dofs, build_load_vector, hex8_element_stiffness
from topolab.mesh import generate_structured_hex8
from topolab.model import FixedFaceSupport, PointLoad
from topolab.problem import TopologyProblem
from topolab.simp import (
    apply_density_filter,
    backpropagate_density_gradient,
    build_density_filter,
    evaluate_compliance,
    optimality_criteria_update,
)

# A3 trajectory/density, sparse-ordering displacement/reaction and gradient audit tolerances.
ATOL = {
    "design": 1e-12,
    "physical": 1e-12,
    "displacements": 1e-12,
    "reactions": 1e-10,
    "sensitivity": 1e-10,
    "design_gradient": 1e-10,
    "volume_gradient": 1e-10,
    "compliance": 0.0,
    "load_work": 0.0,
    "volume": 1e-12,
}
TERMINAL = {"sensitivity", "displacements", "reactions", "compliance", "load_work"}
NDESIGN = 24 * 12 * 6
NDOF = 25 * 13 * 7 * 3
RSS_LIMIT = 4 * 1024**3


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def close(actual, expected, field, place, *, exact_terminal=False):
    absolute = 0.0 if exact_terminal else ATOL[field]
    relative = 0.0 if field == "volume" else 1e-9
    error = np.abs(actual - expected)
    allowance = absolute + relative * np.abs(expected)
    failed = (error > allowance) | ~np.isfinite(error)
    if np.any(failed):
        pos = tuple(int(i) for i in np.unravel_index(np.flatnonzero(failed)[0], error.shape))
        raise ValueError(
            f"{place} {field} at {pos}: observed {float(np.asarray(actual)[pos])!r}, "
            f"expected {float(np.asarray(expected)[pos])!r}, "
            f"allowed {float(np.asarray(allowance)[pos])!r}; max absolute error {np.max(error)!r}"
        )


def read_json(path):
    return json.loads(path.read_bytes())


def read_arrays(path, terminal=False):
    fields = TERMINAL if terminal else set(ATOL)
    prefix = () if terminal else (41,)
    with np.load(path, allow_pickle=False) as archive:
        require(len(archive.files) == len(fields) and set(archive.files) == fields, str(path))
        arrays = {}
        for field in sorted(fields):
            value = archive[field]
            if field in ("compliance", "load_work", "volume"):
                shape = prefix
            elif field in ("displacements", "reactions"):
                shape = (*prefix, NDOF)
            else:
                shape = (*prefix, NDESIGN)
            require(value.shape == shape and value.dtype == np.float64, f"{path}:{field} shape")
            require(np.isfinite(value).all(), f"{path}:{field} finite")
            arrays[field] = value
    return arrays


def file_checks(root, pair):
    names = {"branches.json"} | {
        f"{arm}/{name}"
        for arm in ("full", "half")
        for name in ("timing.json", "trajectory.npz", "terminal.npz")
    }
    require(set(pair["sha256"]) == names, "pair evidence file set")
    for name in names:
        path = root / name
        require(path.is_file() and not path.is_symlink(), name)
        with path.open("rb") as source:
            require(hashlib.file_digest(source, "sha256").hexdigest() == pair["sha256"][name], name)


def branch_checks(root):
    rows = read_json(root / "branches.json")["fixtures"]
    names = {"symmetric", "eccentric", "asymmetric_support"}
    require(len(rows) == 3 and {r["name"] for r in rows} == names, "branch fixtures")
    for row in rows:
        name = row["name"]
        p = TopologyProblem.model_validate(row["problem"])
        opt = p.optimization
        require(p.mesh.element_counts == (24, 12, 6) and p.mesh.lengths == (12.0, 6.0, 3.0), name)
        require(
            (p.material.solid_modulus, p.material.minimum_modulus, p.material.poisson_ratio)
            == (1000.0, 1.0, 0.3),
            name,
        )
        require(
            (
                opt.volume_fraction,
                opt.filter_radius,
                opt.penalty,
                opt.move_limit,
                opt.minimum_density,
            )
            == (0.5, 1.5, 3.0, 0.2, 0.001),
            name,
        )
        require(opt.max_iterations == 40 and opt.convergence_tolerance == 0.01, name)
        y = 5 if name == "eccentric" else 6
        node = 24 + 25 * (y + 13 * 3)
        require(len(p.loads) == 1 and p.loads[0].kind == "point", name)
        require(
            (p.loads[0].node, p.loads[0].direction, p.loads[0].magnitude) == (node, "y", -1.0), name
        )
        wanted = {"x", "y"} if name == "asymmetric_support" else {"x"}
        require(len(p.supports) == len(wanted) and {s.axis for s in p.supports} == wanted, name)
        require(
            all(s.side == "min" and set(s.directions) == {"x", "y", "z"} for s in p.supports), name
        )
        require(row["observed"] is (name == "symmetric"), f"wrong {name} route")
        require(row["expected"] is (name == "symmetric"), f"wrong {name} fixture label")


def check_clocks(root, pair):
    times = {}
    for arm in ("full", "half"):
        t = read_json(root / arm / "timing.json")
        full, half = (41, 0) if arm == "full" else (1, 41)
        require(
            (t["arm"], t["updates"], t["states"], t["full_solves"], t["half_solves"])
            == (arm, 40, 41, full, half),
            f"{arm} solve/update counts",
        )
        ns = t["end_monotonic_ns"] - t["start_monotonic_ns"]
        require(
            isinstance(ns, int) and 0 < ns == t["elapsed_ns"] == pair[f"{arm}_elapsed_ns"],
            f"{arm} clock",
        )
        require(0 < t["rss_bytes"] <= RSS_LIMIT, f"{arm} RSS")
        times[arm] = t
    require(times["full"]["end_monotonic_ns"] <= times["half"]["start_monotonic_ns"], "pair order")
    require(0 < pair["rss_bytes"] <= RSS_LIMIT, "public RSS")
    f, h = times["full"]["elapsed_ns"], times["half"]["elapsed_ns"]
    saved = (f - h) / f
    require(
        math.isclose(saved, pair["savings_fraction"], rel_tol=0.0, abs_tol=2e-15),
        "pair savings recomputation",
    )
    passed = 10 * h <= 7 * f
    status = (
        "PUBLIC_PAIR_COMPLETE_PENDING_INDEPENDENT_PUBLIC_AUDIT"
        if passed
        else "STOP_PUBLIC_TIME_SAVING_LT_30"
    )
    require(pair["status"] == status and (pair["exit_code"] == 0) == passed, "producer decision")
    return passed, saved


def symmetry_average(field):
    shaped = field.reshape(6, 12, 24)
    return ((shaped + shaped[:, ::-1, :]) * 0.5).ravel()


def fresh_solve(mesh, loads, fixed, physical):
    return evaluate_compliance(
        mesh,
        physical,
        loads,
        fixed,
        solid_modulus=1000.0,
        minimum_modulus=1.0,
        poisson_ratio=0.3,
        penalty=3.0,
    )


def check_arm(root, arm, arr, problem, initial, start_solve):
    mesh, loads, fixed, filt, stiffness, free = problem
    volume_gradient = backpropagate_density_gradient(filt, np.full(NDESIGN, 1 / NDESIGN))
    if arm == "half":
        volume_gradient = symmetry_average(volume_gradient)
    require(np.array_equal(arr["design"][0], initial), f"{arm} original common initializer")
    close(arr["displacements"][0], start_solve.displacements, "displacements", f"{arm} initial")
    close(arr["sensitivity"][0], start_solve.sensitivity, "sensitivity", f"{arm} initial")
    maximum_residual = 0.0
    for i in range(41):
        where = f"{arm} state {i}"
        x, rho, u = arr["design"][i], arr["physical"][i], arr["displacements"][i]
        require(np.all((x >= 0.001) & (x <= 1.0)) and np.all(u[fixed] == 0), where)
        if arm == "half":
            require(np.array_equal(x, symmetry_average(x)), f"{where} symmetric design variables")
        close(rho, apply_density_filter(filt, x), "physical", where)
        volume = np.mean(rho)
        close(arr["volume"][i], volume, "volume", where)
        require(abs(volume - 0.5) <= 0.005, f"{where} physical volume")
        # Full-space forces and energies from expanded u, independent of reduced assembly.
        ue = u[mesh.element_dofs]
        unit_forces = ue @ stiffness.T
        energy = np.einsum("ei,ei->e", ue, unit_forces)
        modulus = 1.0 + 999.0 * rho**3
        internal = np.bincount(
            mesh.element_dofs.ravel(), (modulus[:, None] * unit_forces).ravel(), minlength=NDOF
        )
        reaction = internal - loads
        residual = float(np.linalg.norm(reaction[free]) / np.linalg.norm(loads))
        maximum_residual = max(maximum_residual, residual)
        require(residual <= 1e-8, f"{where} full equilibrium: {residual}")
        close(arr["reactions"][i], reaction, "reactions", where)
        work = np.dot(loads, u)
        close(arr["load_work"][i], work, "load_work", where)
        close(arr["compliance"][i], work, "compliance", where)
        close(np.dot(modulus, energy), work, "compliance", f"{where} element work")
        sensitivity = -3.0 * 999.0 * rho**2 * energy
        close(arr["sensitivity"][i], sensitivity, "sensitivity", where)
        gradient = backpropagate_density_gradient(filt, arr["sensitivity"][i])
        if arm == "half":
            gradient = symmetry_average(gradient)
        close(arr["design_gradient"][i], gradient, "design_gradient", where)
        close(arr["volume_gradient"][i], volume_gradient, "volume_gradient", where)
        if i < 40:
            nxt = optimality_criteria_update(
                x,
                gradient,
                volume_gradient,
                filt,
                volume_fraction=0.5,
                minimum_density=0.001,
                move_limit=0.2,
            )
            close(arr["design"][i + 1], nxt, "design", f"{where} next OC")
    terminal = read_arrays(root / arm / "terminal.npz", terminal=True)
    audit = fresh_solve(mesh, loads, fixed, arr["physical"][-1])
    for field in TERMINAL:
        expected = (
            np.dot(loads, audit.displacements) if field == "load_work" else getattr(audit, field)
        )
        # Strict R5 terminal full-vs-full comparison, including near-zero reaction components.
        close(
            terminal[field],
            expected,
            field,
            f"{arm} independent full terminal",
            exact_terminal=field in {"compliance", "load_work", "displacements", "reactions"},
        )
        close(arr[field][-1], expected, field, f"{arm} expanded terminal")
    return maximum_residual


def audit(root):
    pair = read_json(root / "pair.json")
    file_checks(root, pair)
    branch_checks(root)
    passed, saved = check_clocks(root, pair)
    full = read_arrays(root / "full" / "trajectory.npz")
    half = read_arrays(root / "half" / "trajectory.npz")
    differences = {}
    for field in sorted(ATOL):
        close(half[field], full[field], field, "41 matched states")
        differences[field] = float(np.max(np.abs(half[field] - full[field])))
    mesh = generate_structured_hex8(24, 12, 6, lengths=(12.0, 6.0, 3.0))
    loads = build_load_vector(
        mesh, [PointLoad(node=24 + 25 * (6 + 13 * 3), direction="y", magnitude=-1.0)]
    )
    fixed = build_constrained_dofs(mesh, [FixedFaceSupport(axis="x", side="min")])
    free = np.ones(NDOF, dtype=bool)
    free[fixed] = False
    filt = build_density_filter(mesh, 1.5)
    unit = hex8_element_stiffness(1.0, 0.3, dimensions=(0.5, 0.5, 0.5))
    initial = 0.5 + 0.0625 * (2 * (np.arange(NDESIGN) % 2) - 1)
    initial_solve = fresh_solve(mesh, loads, fixed, apply_density_filter(filt, initial))
    problem = (mesh, loads, fixed, filt, unit, free)
    residuals = {
        arm: check_arm(root, arm, data, problem, initial, initial_solve)
        for arm, data in (("full", full), ("half", half))
    }
    return {
        "status": "PASS_PUBLIC_EQUIVALENCE_AND_TIMING"
        if passed
        else "STOP_PUBLIC_TIME_SAVING_LT_30",
        "savings_fraction": saved,
        "steps_per_arm": 40,
        "states_each": 41,
        "independent_full_FEM": 3,
        "max_absolute_cross_arm_differences": differences,
        "max_relative_free_residual": residuals,
        "pair_sha256": hashlib.sha256((root / "pair.json").read_bytes()).hexdigest(),
        "rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args()
    try:
        result = audit(args.input)
        require(
            sys.platform == "darwin" and 0 < result["rss_bytes"] <= RSS_LIMIT, "audit native RSS"
        )
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "STOP_PUBLIC_AUDIT",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                allow_nan=False,
            )
        )
        raise
    print(json.dumps(result, allow_nan=False, sort_keys=True))
    return 0 if result["status"] == "PASS_PUBLIC_EQUIVALENCE_AND_TIMING" else 1


if __name__ == "__main__":
    sys.exit(main())
