"""Replay the p17.y-slack.v1 initial state from an independently authenticated field."""

import hashlib
import math

import numpy as np
from numpy.typing import NDArray

from topolab.experiment import (
    PROJECTION_VOLUME_TOLERANCE,
    ExperimentCase,
    project_design_density,
)
from topolab.mesh import generate_structured_hex8
from topolab.problem import TopologyProblem
from topolab.simp import apply_density_filter, build_density_filter

_INITIAL = {
    "raw_shape",
    "raw_density",
    "raw_sha256",
    "projected_design_density",
    "projected_physical_density",
    "solver_initial_design_density",
}
_MIXED = {"blended_design_density", "blended_physical_density"}
_SEEDS = (17, 29, 43)


def _require(ok, label: str) -> None:
    if not ok:
        raise ValueError(label)


def _eligible(p: TopologyProblem) -> bool:
    """Reconstruct the physical branch from the problem alone."""
    nx, ny, nz = p.mesh.element_counts
    if (
        (nx, ny, nz) != (24, 12, 6)
        or p.optimization.penalty != 3.0
        or p.optimization.volume_fraction >= 0.55
        or len(p.loads) != 1
    ):
        return False
    load = p.loads[0]
    if load.kind != "point" or load.direction != "y":
        return False
    if (load.node // (nx + 1)) % (ny + 1) != ny // 2:
        return False
    faces = {"min": set(), "max": set()}
    for face in p.supports:
        if face.axis == "y":
            faces[face.side].update(face.directions)
    return faces["min"] == faces["max"]


def _branch(p: TopologyProblem, row: dict, learned: bool) -> bool:
    """Also accept the E3 reference fallback, which has no method or seed."""
    half = _eligible(p)
    if learned:
        _require(row.get("role") == "candidate", "candidate role")
        seed = row.get("seed", 17)
        _require(type(seed) is int and seed in _SEEDS, "candidate seed")
        method = f"Y/{seed}"
        _require(row.get("method", method) == method, "candidate method")
        expected = "y_midplane" if half else f"P-keep/{seed}"
    else:
        _require("initialization_rule" not in row, "uniform rule")
        _require(row.get("seed") is None, "uniform seed")
        role = row.get("role")
        if role == "half-uniform":
            _require(half, "ineligible half-uniform")
            expected, method = "y_midplane", "uniform-y-midplane"
        else:
            _require(role in ("reference", "uniform"), "uniform role")
            expected, method = "uniform", "uniform"
        _require(row.get("method", method) == method, "uniform method")
    _require(row.get("branch") == expected, "physical branch")
    return expected == "y_midplane"


def _vector(values, count: int, label: str) -> NDArray[np.float64]:
    """Packet vectors are the flat JSON float lists emitted by ndarray.tolist()."""
    _require(
        type(values) is list
        and len(values) == count
        and all(type(x) is float and 0.0 <= x <= 1.0 for x in values),
        label,
    )
    return np.asarray(values, dtype=np.float64)


def _same(packet: dict, name: str, expected: NDArray) -> None:
    observed = _vector(packet[name], expected.size, name)
    # Compare *before* any possible narrowing of the JSON words. Preserve signed zeros.
    _require(observed.tobytes() == expected.astype(np.float64, copy=False).tobytes(), name)


def _prediction(old_raw, shape, volume: float) -> NDArray[np.float32]:
    if old_raw is None:
        return np.full(shape, volume, dtype=np.float32)
    n = math.prod(shape)
    if type(old_raw) is list:
        values = _vector(old_raw, n, "expected raw density")
        raw = values.astype(np.float32)
        _require(raw.astype(np.float64).tobytes() == values.tobytes(), "non-binary32 prediction")
    else:
        _require(
            type(old_raw) is np.ndarray
            and old_raw.dtype == np.dtype("<f4")
            and old_raw.shape in (shape, (n,))
            and np.all((old_raw >= 0.0) & (old_raw <= 1.0)),
            "expected raw shape, dtype or range",
        )
        raw = old_raw
    return raw.reshape(shape)


def _volume(physical, target: float) -> None:
    _require(
        abs(float(np.mean(physical)) - target) <= PROJECTION_VOLUME_TOLERANCE,
        "initial filtered volume",
    )


def check_initial(case: ExperimentCase, row: dict, old_raw=None) -> NDArray[np.float64]:
    """Validate the raw prediction, projection, blend and actual full-grid solver input.

    The caller authenticates the problem, role, seed and independent model output.
    Only uniform starts omit old_raw. This function never reads a model or a result.
    """
    _require(type(row) is dict, "initialization packet")
    p = case.problem
    _require(p.initial_density is None, "problem must not supply its own initial state")
    nx, ny, nz = p.mesh.element_counts
    opt = p.optimization
    v, low, move = opt.volume_fraction, opt.minimum_density, opt.move_limit
    _require(0.0 < low < v <= 1.0 and 0.0 < move <= 1.0, "invalid density or move limit")
    learned = old_raw is not None
    reduced = _branch(p, row, learned)
    init = row.get("initialization")
    _require(type(init) is dict and set(init) == _INITIAL, "initialization schema")
    shape = (1, nz, ny, nx)
    supplied = init["raw_shape"]
    _require(
        type(supplied) is list
        and supplied == list(shape)
        and all(type(x) is int for x in supplied),
        "raw shape",
    )
    raw = _prediction(old_raw, shape, v)
    _same(init, "raw_density", raw)
    digest = hashlib.sha256(raw.astype("<f4", copy=False).tobytes()).hexdigest()
    _require(type(init["raw_sha256"]) is str and init["raw_sha256"] == digest, "raw digest")

    projected = project_design_density(case, raw)
    design = projected.design_density
    _same(init, "projected_design_density", design)
    _same(init, "projected_physical_density", projected.physical_density)
    _volume(projected.physical_density, v)

    if learned:
        alpha = 1.0
        if reduced and v - low < 2.0 * move:
            alpha = min(1.0, (move / 4.0) / max(v - low, 1.0 - v))
        rule = row.get("initialization_rule")
        fields = {"version", "alpha"}
        if alpha < 1.0:
            fields.update(_MIXED)
        _require(type(rule) is dict and set(rule) == fields, "initialization rule schema")
        _require(rule["version"] == "p17.y-slack.v1", "initialization rule version")
        _require(type(rule["alpha"]) is float and rule["alpha"] == alpha > 0.0, "slack alpha")
        if alpha < 1.0:
            design = v + alpha * (design - v)
            _same(rule, "blended_design_density", design)

    _require(np.all((design >= low) & (design <= 1.0)), "initial density bounds")
    if reduced:
        mesh = generate_structured_hex8(nx, ny, nz, lengths=p.mesh.lengths)
        filt = build_density_filter(mesh, opt.filter_radius)
        if learned and alpha < 1.0:
            physical = apply_density_filter(filt, design)
            _same(rule, "blended_physical_density", physical)
            _volume(physical, v)
        field = design.reshape(nz, ny, nx)
        design = ((field + np.flip(field, axis=1)) * 0.5).ravel()
        filtered = apply_density_filter(filt, design)
        _volume(filtered, v)
        grid = filtered.reshape(nz, ny, nx)
        _volume((grid + np.flip(grid, axis=1)) * 0.5, v)
    _same(init, "solver_initial_design_density", design)
    return design
