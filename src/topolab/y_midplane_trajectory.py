"""Direct p=3 updates on the full grid or its y-reflection-invariant design space."""

from collections.abc import Iterator
from dataclasses import dataclass
from functools import partial

import numpy as np
from numpy.typing import NDArray

from topolab.fem import build_constrained_dofs, build_load_vector
from topolab.mesh import Hex8Mesh, generate_structured_hex8
from topolab.model import FixedFaceSupport
from topolab.problem import TopologyProblem, _build_load
from topolab.simp import (
    ComplianceResult,
    apply_density_filter,
    backpropagate_density_gradient,
    build_density_filter,
    evaluate_compliance,
    optimality_criteria_update,
)
from topolab.y_midplane import YMidplaneSystem, project_y_density


@dataclass(frozen=True, slots=True)
class MidplaneStep:
    iteration: int
    design: NDArray[np.float64]
    physical: NDArray[np.float64]
    analysis: ComplianceResult
    design_gradient: NDArray[np.float64]
    volume_gradient: NDArray[np.float64]
    load_work: float


def _full_system(
    problem: TopologyProblem,
) -> tuple[Hex8Mesh, NDArray[np.float64], NDArray[np.int64]]:
    mesh = generate_structured_hex8(*problem.mesh.element_counts, lengths=problem.mesh.lengths)
    constraints = build_constrained_dofs(
        mesh, [FixedFaceSupport(s.axis, s.side, s.directions) for s in problem.supports]
    )
    loads = build_load_vector(mesh, [_build_load(load) for load in problem.loads])
    return mesh, loads, constraints


def full_terminal_analysis(
    problem: TopologyProblem, physical: NDArray[np.float64]
) -> ComplianceResult:
    """Independently assemble the full mesh and solve at a supplied physical density."""
    mesh, loads, constraints = _full_system(problem)
    return evaluate_compliance(
        mesh,
        physical,
        loads,
        constraints,
        solid_modulus=problem.material.solid_modulus,
        minimum_modulus=problem.material.minimum_modulus,
        poisson_ratio=problem.material.poisson_ratio,
        penalty=problem.optimization.penalty,
    )


def run_midplane_steps(
    problem: TopologyProblem,
    initial_design: NDArray[np.float64],
    *,
    reduced: bool,
    max_updates: int,
) -> Iterator[MidplaneStep]:
    """Yield the initial equilibrium and each updated state; caller selects its stopping rule."""
    opt = problem.optimization
    if opt.penalty != 3.0 or not 0 <= max_updates <= opt.max_iterations:
        raise ValueError("direct p=3 update count outside the problem contract")
    mesh, loads, constraints = _full_system(problem)
    n_elements = mesh.element_dofs.shape[0]
    design = np.array(initial_design, dtype=np.float64, copy=True)
    if design.shape != (n_elements,) or not np.all(
        np.isfinite(design) & (design >= opt.minimum_density) & (design <= 1.0)
    ):
        raise ValueError("invalid initial design")
    filt = build_density_filter(mesh, opt.filter_radius)
    volume_gradient = backpropagate_density_gradient(filt, np.full(n_elements, 1.0 / n_elements))
    if reduced:
        half_system = YMidplaneSystem(problem)
        project = partial(project_y_density, mesh.element_counts)
        analyze = half_system.analyze
        design = project(design)
        volume_gradient = project(volume_gradient)
    else:
        analyze = partial(
            evaluate_compliance,
            mesh,
            loads=loads,
            constrained_dofs=constraints,
            solid_modulus=problem.material.solid_modulus,
            minimum_modulus=problem.material.minimum_modulus,
            poisson_ratio=problem.material.poisson_ratio,
            penalty=opt.penalty,
        )
    for iteration in range(max_updates + 1):
        physical = apply_density_filter(filt, design)
        if reduced:
            physical = project(physical)
        analysis = analyze(physical)
        gradient = backpropagate_density_gradient(filt, analysis.sensitivity)
        if reduced:
            # Averaging both volume and objective gradients is the lifted form
            # of summing each mirrored pair in the reduced OC update.
            gradient = project(gradient)
        yield MidplaneStep(
            iteration, design, physical, analysis, gradient, volume_gradient,
            float(np.dot(loads, analysis.displacements)),
        )
        if iteration < max_updates:
            design = optimality_criteria_update(
                design,
                gradient,
                volume_gradient,
                filt,
                volume_fraction=opt.volume_fraction,
                minimum_density=opt.minimum_density,
                move_limit=opt.move_limit,
            )
            if reduced:
                design = project(design)
