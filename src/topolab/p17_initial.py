"""Volume-preserving, opt-in initialization for the fixed P family."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from topolab.experiment import (
    PROJECTION_VOLUME_TOLERANCE,
    ExperimentCase,
    ProjectedDensity,
    project_design_density,
)
from topolab.mesh import generate_structured_hex8
from topolab.simp import apply_density_filter, build_density_filter
from topolab.y_midplane import uses_y_midplane

VERSION = "p17.y-slack.v1"


@dataclass(frozen=True, slots=True)
class P17Projection:
    """Retain the ordinary projection and the actual input before solver symmetry."""

    learned: ProjectedDensity
    selected: ProjectedDensity
    alpha: float


def project_p17(case: ExperimentCase, raw: NDArray[np.float32]) -> P17Projection:
    """Bound deviation from uniform by a quarter move for low-slack half solves."""
    if (
        not isinstance(raw, np.ndarray)
        or raw.dtype != np.dtype("<f4")
        or not raw.flags.c_contiguous
    ):
        raise TypeError("expected a contiguous little-endian binary32 prediction")
    learned = project_design_density(case, raw)
    problem = case.problem
    opt = problem.optimization
    v = opt.volume_fraction
    slack = v - opt.minimum_density
    if slack >= 2 * opt.move_limit or not uses_y_midplane(problem):
        return P17Projection(learned, learned, 1.0)
    alpha = min(1.0, (opt.move_limit / 4) / max(slack, 1.0 - v))
    design = v + alpha * (learned.design_density - v)
    mesh = generate_structured_hex8(*problem.mesh.element_counts, lengths=problem.mesh.lengths)
    physical = apply_density_filter(build_density_filter(mesh, opt.filter_radius), design)
    if not (
        0 < alpha <= 1
        and np.all((opt.minimum_density <= design) & (design <= 1))
        and abs(float(np.mean(physical)) - v) <= PROJECTION_VOLUME_TOLERANCE
    ):
        raise ValueError("invalid blended P initialization")
    return P17Projection(learned, ProjectedDensity(design, physical), alpha)
