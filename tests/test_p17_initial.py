import numpy as np
import pytest

from topolab.experiment import ExperimentCase, project_design_density
from topolab.p17_initial import project_p17
from topolab.problem import (
    FixedFaceSupportDefinition,
    MaterialDefinition,
    MeshDefinition,
    OptimizationDefinition,
    PointLoadDefinition,
    TopologyProblem,
)
from topolab.y_midplane import project_y_density

MOVE_ROUNDOFF = 1e-15
PROJECTED_VOLUME_ATOL = 1e-6
FILTER_LINEARITY_ATOL = 1e-14
MIN_SYMMETRIC_CONTRAST = 0.01


def public_case(volume: float, y: int = 6) -> ExperimentCase:
    return ExperimentCase.from_problem(
        TopologyProblem(
            mesh=MeshDefinition(element_counts=(24, 12, 6), lengths=(12.0, 6.0, 3.0)),
            material=MaterialDefinition(solid_modulus=1000, minimum_modulus=1, poisson_ratio=0.3),
            supports=(FixedFaceSupportDefinition(axis="x", side="min"),),
            loads=(PointLoadDefinition(node=24 + 25 * (y + 13), direction="y", magnitude=-1),),
            optimization=OptimizationDefinition(
                volume_fraction=volume, minimum_density=0.05, move_limit=0.2, filter_radius=1.5
            ),
        )
    )


def test_half_domain_retains_learned_contrast_within_a_quarter_move():
    case = public_case(0.375)
    raw = np.linspace(0, 1, 1728, dtype=np.float32).reshape(1, 6, 12, 24)
    old = project_design_density(case, raw)
    result = project_p17(case, raw)
    assert result.alpha == 0.08
    np.testing.assert_array_equal(result.learned.design_density, old.design_density)
    assert 0 < np.max(abs(result.selected.design_density - 0.375)) <= 0.05 + MOVE_ROUNDOFF
    assert abs(result.selected.physical_density.mean() - 0.375) <= PROJECTED_VOLUME_ATOL
    np.testing.assert_allclose(
        result.selected.physical_density,
        0.345 + 0.08 * old.physical_density,
        rtol=0,
        atol=FILTER_LINEARITY_ATOL,
    )
    symmetric = project_y_density((24, 12, 6), result.selected.design_density)
    assert np.ptp(symmetric) > MIN_SYMMETRIC_CONTRAST
    np.testing.assert_array_equal(symmetric, project_y_density((24, 12, 6), symmetric))


@pytest.mark.parametrize("volume,y", [(0.45, 6), (0.512, 6), (0.33, 5)])
def test_equality_higher_volume_and_full_domain_keep_both_projected_arrays(volume, y):
    case = public_case(volume, y)
    raw = np.linspace(1, 0, 1728, dtype=np.float32).reshape(1, 6, 12, 24)
    result = project_p17(case, raw)
    reference = project_design_density(case, raw)
    assert result.alpha == 1
    assert reference.design_density.tobytes() == result.selected.design_density.tobytes()
    assert reference.physical_density.tobytes() == result.selected.physical_density.tobytes()


def test_only_the_original_binary32_prediction_layout_is_accepted():
    case = public_case(float(np.nextafter(0.45, 0.0)))
    raw = np.full((1, 6, 12, 24), 0.5, dtype=np.float32)
    assert 0 < project_p17(case, raw).alpha < 1
    for bad in (raw.ravel(), raw[..., ::-1], raw.astype(np.float64), raw.astype(">f4")):
        with pytest.raises((TypeError, ValueError)):
            project_p17(case, bad)
    for bad_value in (-1.0, 1.1, np.nan, np.inf):
        raw[0, 1, 2, 3] = bad_value
        with pytest.raises(ValueError):
            project_p17(case, raw)
