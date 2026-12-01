import numpy as np
import pytest

from topolab.problem import (
    FixedFaceSupportDefinition,
    MaterialDefinition,
    MeshDefinition,
    OptimizationDefinition,
    PointLoadDefinition,
    TopologyProblem,
)
from topolab.y_midplane import project_y_density, uses_y_midplane


def fixture_problem(y: int = 6) -> TopologyProblem:
    return TopologyProblem(
        mesh=MeshDefinition(element_counts=(24, 12, 6), lengths=(12.0, 6.0, 3.0)),
        material=MaterialDefinition(solid_modulus=1000, minimum_modulus=1, poisson_ratio=0.3),
        supports=(FixedFaceSupportDefinition(axis="x", side="min"),),
        loads=(PointLoadDefinition(node=24 + 25 * (y + 13 * 3), direction="y", magnitude=-1),),
        optimization=OptimizationDefinition(volume_fraction=0.5, filter_radius=1.5),
    )


def test_route_uses_self_reflection_and_both_support_faces() -> None:
    problem = fixture_problem()
    assert uses_y_midplane(problem)
    assert not uses_y_midplane(fixture_problem(y=5))
    lower = FixedFaceSupportDefinition(axis="y", side="min", directions=("x",))
    upper = FixedFaceSupportDefinition(axis="y", side="max", directions=("x",))
    supports = (*problem.supports, lower)
    assert not uses_y_midplane(problem.model_copy(update={"supports": supports}))
    assert uses_y_midplane(problem.model_copy(update={"supports": (*supports, upper)}))
    longitudinal = problem.loads[0].model_copy(update={"direction": "x"})
    assert not uses_y_midplane(problem.model_copy(update={"loads": (longitudinal,)}))


def test_orbit_mean_keeps_pair_mass_and_is_idempotent() -> None:
    field = np.arange(12, dtype=np.float64).reshape(2, 3, 2)
    mean = project_y_density((2, 3, 2), field.ravel()).reshape(field.shape)
    np.testing.assert_array_equal(mean, mean[:, ::-1])
    np.testing.assert_array_equal(2 * mean, field + field[:, ::-1])
    np.testing.assert_array_equal(project_y_density((2, 3, 2), mean.ravel()), mean.ravel())
    with pytest.raises(ValueError):
        project_y_density((2, 3, 2), field.ravel()[:-1])
