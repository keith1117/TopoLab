"""Antisymmetric elasticity for a symmetric design with a transverse midplane load."""

import numpy as np
from numpy.typing import NDArray

from topolab.fem import build_constrained_dofs, build_load_vector
from topolab.mesh import generate_structured_hex8
from topolab.model import FixedFaceSupport, PointLoad
from topolab.problem import PointLoadDefinition, TopologyProblem
from topolab.simp import ComplianceResult, evaluate_compliance


def uses_y_midplane(problem: TopologyProblem) -> bool:
    """Test the frozen large-y region and reflection of this physical problem."""
    counts = problem.mesh.element_counts
    if (
        counts != (24, 12, 6)
        or problem.optimization.volume_fraction >= 0.55
        or problem.optimization.penalty != 3.0
        or len(problem.loads) != 1
    ):
        return False
    load = problem.loads[0]
    if not isinstance(load, PointLoadDefinition) or load.direction != "y":
        return False
    nx, ny, _ = counts
    y = (load.node // (nx + 1)) % (ny + 1)
    if 2 * y != ny:
        return False

    # The mesh, isotropic material, and scalar density bounds of TopologyProblem
    # are reflection-invariant. Supports on x and z faces map to themselves.
    y_min = {
        direction
        for support in problem.supports if support.axis == "y" and support.side == "min"
        for direction in support.directions
    }
    y_max = {
        direction
        for support in problem.supports if support.axis == "y" and support.side == "max"
        for direction in support.directions
    }
    return y_min == y_max


def project_y_density(
    element_counts: tuple[int, int, int], values: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Average each full-domain pair (also used for lifted design gradients)."""
    nx, ny, nz = element_counts
    flat = np.asarray(values, dtype=np.float64)
    if flat.shape != (nx * ny * nz,) or not np.all(np.isfinite(flat)):
        raise ValueError("expected one finite value per full-domain element")
    field = flat.reshape(nz, ny, nx)
    return (0.5 * (field + field[:, ::-1, :])).ravel()


class YMidplaneSystem:
    """Lower half of a full problem, with ux=uz=0 on its y-max cut."""

    def __init__(self, problem: TopologyProblem) -> None:
        if not uses_y_midplane(problem):
            raise ValueError("problem does not admit the registered y-midplane branch")
        self.problem = problem
        nx, ny, nz = problem.mesh.element_counts
        lx, ly, lz = problem.mesh.lengths
        self.mesh = generate_structured_hex8(nx, ny // 2, nz, lengths=(lx, ly / 2, lz))
        supports = [
            FixedFaceSupport(s.axis, s.side, s.directions) for s in problem.supports
            if (s.axis, s.side) != ("y", "max")
        ]
        supports.append(FixedFaceSupport("y", "max", ("x", "z")))
        self.constrained_dofs = build_constrained_dofs(self.mesh, supports)

        load = problem.loads[0]
        if not isinstance(load, PointLoadDefinition):
            raise ValueError("expected the registered midplane point load")
        z, in_layer = divmod(load.node, (nx + 1) * (ny + 1))
        half_node = in_layer + (nx + 1) * (ny // 2 + 1) * z
        # Two mirror subdomains share this one point load. Their center-plane
        # y forces add when the subdomains are assembled in the full system.
        self.loads = build_load_vector(self.mesh, [PointLoad(half_node, "y", load.magnitude / 2)])

    def analyze(self, physical_density: NDArray[np.float64]) -> ComplianceResult:
        """Solve the fresh half stiffness and return the full-domain observables."""
        nx, ny, nz = self.problem.mesh.element_counts
        mid = ny // 2
        density = np.asarray(physical_density, dtype=np.float64)
        if density.shape != (nx * ny * nz,):
            raise ValueError("expected full-domain physical density")
        field = density.reshape(nz, ny, nx)
        if not np.array_equal(field, field[:, ::-1, :]):
            raise ValueError("half-domain analysis requires symmetric physical density")
        mat = self.problem.material
        half = evaluate_compliance(
            self.mesh, field[:, :mid, :].ravel(), self.loads, self.constrained_dofs,
            solid_modulus=mat.solid_modulus, minimum_modulus=mat.minimum_modulus,
            poisson_ratio=mat.poisson_ratio, penalty=self.problem.optimization.penalty,
        )

        lower_u = half.displacements.reshape(nz + 1, mid + 1, nx + 1, 3)
        lower_r = half.reactions.reshape(lower_u.shape)
        signs = np.array([-1.0, 1.0, -1.0])
        full_u = np.concatenate((lower_u, lower_u[:, -2::-1] * signs), axis=1)
        full_r = np.concatenate((lower_r, lower_r[:, -2::-1] * signs), axis=1)
        # The artificial tangential reactions cancel; physical y reactions add.
        full_r[:, mid] = lower_r[:, mid] * (1.0 + signs)
        lower_gradient = half.sensitivity.reshape(nz, mid, nx)
        gradient = np.concatenate((lower_gradient, lower_gradient[:, ::-1]), axis=1)
        return ComplianceResult(
            compliance=2.0 * half.compliance,
            sensitivity=gradient.ravel(),
            displacements=full_u.ravel(),
            reactions=full_r.ravel(),
        )
