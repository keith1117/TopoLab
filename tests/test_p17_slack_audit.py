"""Synthetic initial-state packets only. No checkpoint, model forward or solve."""

import hashlib
import math
import sys
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np

from topolab.experiment import (
    PROJECTION_VOLUME_TOLERANCE,
    ExperimentCase,
    project_design_density,
)
from topolab.mesh import generate_structured_hex8
from topolab.problem import (
    FixedFaceSupportDefinition,
    MaterialDefinition,
    MeshDefinition,
    OptimizationDefinition,
    PointLoadDefinition,
    TopologyProblem,
)
from topolab.simp import apply_density_filter, build_density_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    from p17_slack_audit import check_initial
finally:
    sys.path.pop(0)

LARGE = (24, 12, 6)
SMALL = (12, 6, 3)
LOW = 1 / 32
MOVE = 1 / 8
BOUNDARY = LOW + 2 * MOVE


def make_case(
    *,
    volume=0.25,
    counts=LARGE,
    direction="y",
    eccentric=False,
    support="none",
    move=MOVE,
):
    nx, ny, nz = counts
    y = ny // 2 - int(eccentric)
    node = nx + (nx + 1) * (y + (ny + 1) * (nz // 2))
    faces = [FixedFaceSupportDefinition(axis="x", side="min")]
    if support in ("paired", "asymmetric"):
        faces.append(FixedFaceSupportDefinition(axis="y", side="min", directions=("x",)))
    if support == "paired":
        faces.append(FixedFaceSupportDefinition(axis="y", side="max", directions=("x",)))
    return ExperimentCase.from_problem(
        TopologyProblem(
            mesh=MeshDefinition(element_counts=counts, lengths=tuple(map(float, counts))),
            material=MaterialDefinition(solid_modulus=7.0, minimum_modulus=0.01, poisson_ratio=0.3),
            loads=(PointLoadDefinition(node=node, direction=direction, magnitude=-1.0),),
            supports=tuple(faces),
            optimization=OptimizationDefinition(
                volume_fraction=volume,
                filter_radius=1.25,
                move_limit=move,
                minimum_density=LOW,
                max_iterations=360,
            ),
        )
    )


def filtered(case, design):
    p = case.problem
    mesh = generate_structured_hex8(*p.mesh.element_counts, lengths=p.mesh.lengths)
    return apply_density_filter(build_density_filter(mesh, p.optimization.filter_radius), design)


def reflected(case, values):
    nx, ny, nz = case.problem.mesh.element_counts
    grid = values.reshape(nz, ny, nx)
    result = np.empty_like(grid)
    for j in range(ny):
        result[:, j] = (grid[:, j] + grid[:, ny - 1 - j]) / 2.0
    return result.ravel()


def build_packet(case, *, half, alpha=1.0, seed=17, role="candidate"):
    """Expected branch and coefficient are specified by the test, never inferred here."""
    p = case.problem
    shape = (1, *reversed(p.mesh.element_counts))
    v = p.optimization.volume_fraction
    row = {"role": role}
    if role == "candidate":
        raw = np.linspace(0.0, 1.0, math.prod(shape), dtype=np.float32).reshape(shape)
        row.update(seed=seed, method=f"Y/{seed}", branch="y_midplane" if half else f"P-keep/{seed}")
    else:
        raw = np.full(shape, v, dtype=np.float32)
        row["branch"] = "y_midplane" if half else "uniform"
        if role == "half-uniform":
            row.update(method="uniform-y-midplane", seed=None)
        elif role == "uniform":
            row["method"] = "uniform"
    projected = project_design_density(case, raw)
    x = projected.design_density
    row["initialization"] = init = {
        "raw_shape": list(shape),
        "raw_density": raw.ravel().tolist(),
        "raw_sha256": hashlib.sha256(raw.astype("<f4").tobytes()).hexdigest(),
        "projected_design_density": x.tolist(),
        "projected_physical_density": projected.physical_density.tolist(),
    }
    if role == "candidate":
        rule = {"version": "p17.y-slack.v1", "alpha": alpha}
        if alpha < 1.0:
            x = np.array([v + alpha * (value - v) for value in x.tolist()])
            rule.update(
                blended_design_density=x.tolist(),
                blended_physical_density=filtered(case, x).tolist(),
            )
        row["initialization_rule"] = rule
    solver = reflected(case, x) if half else x
    init["solver_initial_design_density"] = solver.tolist()
    return row, raw, solver


class TestSlackAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = make_case()
        cls.row, cls.raw, cls.solver = build_packet(cls.case, half=True, alpha=1 / 24)

    def test_changed_projection_and_exact_bytes(self):
        row = self.row
        for old in (self.raw, self.raw.ravel(), self.raw.ravel().tolist()):
            with self.subTest(form=type(old)):
                actual = check_initial(self.case, row, old)
                self.assertEqual(actual.dtype, np.float64)
                self.assertEqual(actual.shape, (1728,))
                self.assertEqual(actual.tobytes(), self.solver.tobytes())
        x = np.array(row["initialization_rule"]["blended_design_density"])
        xp = np.array(row["initialization"]["projected_design_density"])
        self.assertFalse(np.array_equal(x, self.solver))
        self.assertFalse(np.array_equal(reflected(self.case, xp), self.solver))
        self.assertTrue(np.array_equal(reflected(self.case, self.solver), self.solver))
        self.assertLessEqual(np.max(np.abs(x - 0.25)), MOVE / 4)
        for design in (xp, x, self.solver):
            self.assertGreaterEqual(float(design.min()), LOW)
            self.assertLessEqual(float(design.max()), 1.0)
            self.assertLessEqual(
                abs(float(filtered(self.case, design).mean()) - 0.25),
                PROJECTION_VOLUME_TOLERANCE,
            )

    def test_three_seeds_and_strict_boundary(self):
        for seed in (17, 29, 43):
            row, raw, _ = build_packet(self.case, half=True, alpha=1 / 24, seed=seed)
            self.assertEqual(check_initial(self.case, row, raw).tobytes(), self.solver.tobytes())
        below = math.nextafter(BOUNDARY, 0.0)
        for v, alpha in ((below, (MOVE / 4) / (1.0 - below)), (BOUNDARY, 1.0), (0.5, 1.0)):
            with self.subTest(v=v):
                case = make_case(volume=v, support="paired")
                row, raw, expected = build_packet(case, half=True, alpha=alpha)
                self.assertEqual(check_initial(case, row, raw).tobytes(), expected.tobytes())
                other, _, _ = build_packet(case, half=True, alpha=1.0 if alpha < 1.0 else 1 / 24)
                with self.assertRaises(ValueError):
                    check_initial(case, other, raw)

    def test_ineligible_physics_keeps_projection(self):
        for params in (
            {"counts": SMALL},
            {"direction": "z"},
            {"eccentric": True},
            {"support": "asymmetric"},
            {"volume": 0.55, "move": 0.4},
        ):
            with self.subTest(params=params):
                case = make_case(**params)
                row, raw, expected = build_packet(case, half=False, seed=43)
                self.assertEqual(check_initial(case, row, raw).tobytes(), expected.tobytes())
                row["branch"] = "y_midplane"
                with self.assertRaises(ValueError):
                    check_initial(case, row, raw)
                forbidden, _, _ = build_packet(case, half=True, role="half-uniform")
                with self.assertRaises(ValueError):
                    check_initial(case, forbidden)

    def test_uniform_reference_and_fallback_keep_e3_fields(self):
        for role in ("reference", "uniform", "half-uniform"):
            with self.subTest(role=role):
                row, raw, expected = build_packet(self.case, half=role == "half-uniform", role=role)
                self.assertEqual(check_initial(self.case, row).tobytes(), expected.tobytes())
                with self.assertRaises(ValueError):
                    check_initial(self.case, row, raw)
                row["initialization_rule"] = None
                with self.assertRaises(ValueError):
                    check_initial(self.case, row)
        with self.assertRaises(ValueError):
            check_initial(self.case, self.row)

    def test_bad_external_raw(self):
        vector = self.raw.ravel()
        for old in (
            vector.astype(np.float64),
            vector.astype(">f4"),
            vector.astype(np.int32),
            vector.reshape(6, 12, 24),
            vector.reshape(1, 6, 24, 12),
            vector[:-1],
            vector.tolist()[:-1],
            [math.nextafter(0.0, 1.0), *vector.tolist()[1:]],
            [False, *vector.tolist()[1:]],
            vector.tobytes(),
        ):
            with self.assertRaises(ValueError):
                check_initial(self.case, self.row, old)
        for value in (math.nan, math.inf, -0.1, 1.1, -0.0):
            altered = self.raw.copy()
            altered.flat[0] = value
            with self.assertRaises(ValueError):
                check_initial(self.case, self.row, altered)

    def test_reject_forged_schema_shapes_and_roles(self):
        for key, value in (
            ("branch", "P-keep/17"),
            ("role", "half-uniform"),
            ("method", "Y/29"),
            ("seed", True),
            ("seed", 17.0),
            ("seed", 19),
            ("initialization", None),
            ("initialization_rule", {}),
        ):
            with self.assertRaises(ValueError, msg=key):
                check_initial(self.case, {**self.row, key: value}, self.raw)
        for section in ("initialization", "initialization_rule"):
            for key in self.row[section]:
                changed = deepcopy(self.row)
                del changed[section][key]
                with self.assertRaises(ValueError, msg=key):
                    check_initial(self.case, changed, self.raw)
            changed = deepcopy(self.row)
            changed[section]["additional"] = 0
            with self.assertRaises(ValueError):
                check_initial(self.case, changed, self.raw)
        for shape in ([1, 6, 24, 12], [True, 6, 12, 24], [1, 6, 12], [1.0, 6, 12, 24]):
            changed = deepcopy(self.row)
            changed["initialization"]["raw_shape"] = shape
            with self.assertRaises(ValueError):
                check_initial(self.case, changed, self.raw)

    def test_reject_forged_words_digest_and_unblended_solver(self):
        for section in ("initialization", "initialization_rule"):
            for key in self.row[section]:
                if not key.endswith("_density"):
                    continue
                original = self.row[section][key]
                for value in (
                    original[:-1],
                    [original],
                    [math.nextafter(original[0], 1.0), *original[1:]],
                    [math.nan, *original[1:]],
                    [True, *original[1:]],
                ):
                    changed = deepcopy(self.row)
                    changed[section][key] = value
                    with self.assertRaises(ValueError, msg=key):
                        check_initial(self.case, changed, self.raw)
        for raw_value in (-0.0, 0.5):
            changed = deepcopy(self.row)
            init = changed["initialization"]
            init["raw_density"][0] = raw_value
            init["raw_sha256"] = hashlib.sha256(
                np.array(init["raw_density"], dtype="<f4").tobytes()
            ).hexdigest()
            with self.assertRaises(ValueError):
                check_initial(self.case, changed, self.raw)
        changed = deepcopy(self.row)
        changed["initialization"]["raw_sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            check_initial(self.case, changed, self.raw)
        changed = deepcopy(self.row)
        init = changed["initialization"]
        init["solver_initial_design_density"] = reflected(
            self.case, np.array(init["projected_design_density"])
        ).tolist()
        with self.assertRaises(ValueError):
            check_initial(self.case, changed, self.raw)

    def test_reject_alpha_version_and_wrong_extra_fields(self):
        for value in (0.0, 1, True, math.nan, math.inf, math.nextafter(1 / 24, 1.0)):
            row = deepcopy(self.row)
            row["initialization_rule"]["alpha"] = value
            with self.assertRaises(ValueError):
                check_initial(self.case, row, self.raw)
        row = deepcopy(self.row)
        row["initialization_rule"]["version"] = "p17.y-slack.v2"
        with self.assertRaises(ValueError):
            check_initial(self.case, row, self.raw)
        case = make_case(volume=BOUNDARY)
        unchanged, raw, _ = build_packet(case, half=True)
        for value in (True, 1):
            malformed = deepcopy(unchanged)
            malformed["initialization_rule"]["alpha"] = value
            with self.assertRaises(ValueError):
                check_initial(case, malformed, raw)
        unchanged["initialization_rule"]["blended_design_density"] = self.solver.tolist()
        with self.assertRaises(ValueError):
            check_initial(case, unchanged, raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
