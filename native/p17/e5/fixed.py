"""Cold, one-shot CPU ContextCNN calls into the frozen Accelerate and SLEEF runtime."""

import ctypes
import hashlib
import sys
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import Field, model_validator

from topolab.b3_dataset import NonnegativeSeconds
from topolab.b4_polish import POLISH_UPDATES, plateau, qualifies
from topolab.experiment import EncodedCase, ExperimentCase, encode_case
from topolab.problem import ContractModel, PointLoadDefinition, TopologyResult

LIB_SHA256 = "0b4447a355201c024d428b4d687632976375a89664ea9d7e5e485029d6f18c35"
LAYERS = (0, 2, 4, 6, 8)


def load_parameters(raw, item, root, exporter):
    from safetensors.numpy import load

    spec = root / "docs/planning/p17_m2_input_export_preparation_proposal.json"
    contract = exporter.parse(spec.read_bytes())
    exporter.check_weights(raw, item, contract)
    state = load(raw)
    keys = contract["checkpoints"]["tensor_header_schema"]["keys_exact"]
    if set(state) != set(keys):
        raise ValueError("unexpected checkpoint keys")
    digest = hashlib.sha256()
    for name in sorted(state):
        tensor = state[name]
        if (
            tensor.dtype != np.dtype("<f4")
            or list(tensor.shape) != keys[name]["shape"]
            or not tensor.flags.c_contiguous
            or not np.isfinite(tensor).all()
        ):
            raise ValueError("noncanonical CPU F32 weight")
        import json

        metadata = dict(name=name, shape=list(tensor.shape), dtype="torch.float32")
        digest.update(
            (json.dumps(metadata, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
        )
        digest.update(tensor.tobytes())
    if digest.hexdigest() != item["parameter_sha256"]:
        raise ValueError("parameter identity mismatch")
    return state


def _predict(case, model, *, encoder):
    inputs = encoder(case).input_tensor.copy()[None, ...]
    nx, ny, nz = case.problem.mesh.element_counts
    if (
        inputs.shape != (1, 13, nz, ny, nx)
        or inputs.dtype != np.float32
        or not inputs.flags.c_contiguous
    ):
        raise ValueError("CPU F32 encoded case required")
    weights = []
    for i, layer in enumerate(LAYERS):
        k, ci, co = (1 if i == 4 else 3), (13 if i == 0 else 16), (1 if i == 4 else 16)
        for name, expected in (("weight", (co, ci, k, k, k)), ("bias", (co,))):
            a = model[f"network.{layer}.{name}"]
            if a.shape != expected or a.dtype != np.float32 or not a.flags.c_contiguous:
                raise ValueError("unexpected layer")
            weights.append(np.require(a, requirements=["C", "ALIGNED"]))
    path = Path(sys.prefix) / "lib/topolab_e5_context.dylib"
    if (
        path.resolve(strict=True) != path
        or hashlib.sha256(path.read_bytes()).hexdigest() != LIB_SHA256
    ):
        raise RuntimeError("unbound CPU bridge")
    engine = sys._e5_call("open", ctypes.CDLL, str(path))
    f = engine.context_cpu
    ptr = ctypes.POINTER(ctypes.c_float)
    f.restype = ctypes.c_int
    f.argtypes = [ptr, ctypes.c_int64, ctypes.c_int64, ctypes.c_int64, ctypes.POINTER(ptr), ptr]
    arrays = (ptr * 10)(*[a.ctypes.data_as(ptr) for a in weights])
    prediction = np.empty((1, 1, nz, ny, nx), np.float32)
    code = f(inputs.ctypes.data_as(ptr), nx, ny, nz, arrays, prediction.ctypes.data_as(ptr))
    if (
        code != 0
        or not np.isfinite(prediction).all()
        or (prediction < 0).any()
        or (prediction > 1).any()
    ):
        raise RuntimeError(f"invalid fixed CPU prediction, native status {code}")
    return prediction.squeeze(0).copy()


VECTOR_INPUT_CHANNELS = 13
VECTOR_MODEL_PARAMETER_COUNT = 12_577
_AXIS = {"x": 0, "y": 1, "z": 2, 0: 0, 1: 1, 2: 2}


def encode_vector_load_case(case: ExperimentCase) -> EncodedCase:
    """Separate signed load direction from load-relative position at every voxel."""

    if len(case.problem.loads) != 1 or not isinstance(case.problem.loads[0], PointLoadDefinition):
        raise ValueError("B2.9 requires exactly one point load")
    load = case.problem.loads[0]
    nx, ny, nz = case.problem.mesh.element_counts
    node_count = (nx + 1) * (ny + 1) * (nz + 1)
    if load.node < 0 or load.node >= node_count:
        raise ValueError("B2.9 point-load node is outside the mesh")
    ix = load.node % (nx + 1)
    iy = load.node // (nx + 1) % (ny + 1)
    iz = load.node // ((nx + 1) * (ny + 1))
    position = (ix / nx, iy / ny, iz / nz)

    original = encode_case(case)
    encoded = np.zeros((VECTOR_INPUT_CHANNELS, nz, ny, nx), dtype=np.float32)
    encoded[:10] = original.input_tensor
    encoded[3:6] = 0.0
    encoded[3 + _AXIS[load.direction]] = np.sign(load.magnitude)
    for axis, coordinate in enumerate(position):
        encoded[10 + axis] = encoded[6 + axis] - np.float32(coordinate)
    if not np.isfinite(encoded).all() or np.any(np.abs(encoded[10:13]) > 1.0):
        raise ValueError("B2.9 encoded vector is outside its finite normalized bounds")
    return EncodedCase(input_tensor=encoded, load_scale=original.load_scale)


class QueryResourceExceeded(RuntimeError):
    """Resource stops propagate through candidate and fallback attempts."""


class TraceMetric(ContractModel):
    iteration: Annotated[int, Field(strict=True, ge=1, le=360)]
    compliance: Annotated[float, Field(gt=0)]
    volume_fraction: Annotated[float, Field(ge=0, le=1)]
    density_change: NonnegativeSeconds


class TerminalWitness(ContractModel):
    """Full terminal state, scalar trajectory, and at most eleven recent density states."""

    witness_version: Literal["topolab.b3.query-state.v1"] = "topolab.b3.query-state.v1"
    result: TopologyResult
    trace: tuple[TraceMetric, ...]

    @classmethod
    def from_result(cls, result: TopologyResult) -> "TerminalWitness":
        return cls(
            result=result.model_copy(update={"history": result.history[-11:]}),
            trace=tuple(
                TraceMetric(
                    iteration=s.iteration,
                    compliance=s.compliance,
                    volume_fraction=s.volume_fraction,
                    density_change=s.density_change,
                )
                for s in result.history
            ),
        )

    @model_validator(mode="after")
    def validate_trace(self) -> "TerminalWitness":
        if (
            not self.trace
            or tuple(t.iteration for t in self.trace) != tuple(range(1, len(self.trace) + 1))
            or len(self.result.history) != min(11, len(self.trace))
        ):
            raise ValueError("query witness requires a complete trace and exact recent states")
        for state, point in zip(self.result.history, self.trace[-11:], strict=True):
            if (state.iteration, state.compliance, state.volume_fraction, state.density_change) != (
                point.iteration,
                point.compliance,
                point.volume_fraction,
                point.density_change,
            ):
                raise ValueError("recent density states differ from the scalar trajectory")
        last = self.result.history[-1]
        if (
            self.result.design_density != last.design_density
            or self.result.physical_density != last.physical_density
            or self.result.compliance != last.compliance
        ):
            raise ValueError("terminal state differs from the last updated state")
        return self


def _raw_uniform(case: ExperimentCase) -> NDArray[np.float32]:
    nx, ny, nz = case.problem.mesh.element_counts
    return np.full(
        (1, nz, ny, nx), case.problem.optimization.volume_fraction, dtype=np.float32
    )

def terminal_certificate(case: ExperimentCase, result: TopologyResult) -> bool:
    tolerance = case.problem.optimization.convergence_tolerance
    return bool(result.history) and (
        result.history[-1].density_change <= tolerance or plateau(result, tolerance)
    )


def select_terminal(case: ExperimentCase, before: TopologyResult, after: TopologyResult) -> str:
    """Choose only between the candidate's two witnesses, never a reference.

    All twenty updates are paid even when the original witness is selected.
    An incomplete continuation cannot be hidden by returning the earlier stop.
    """
    if not qualifies(case, before):
        return "endpoint"
    updates = after.history[-1].iteration - before.history[-1].iteration
    if updates != POLISH_UPDATES:
        return "endpoint"
    if after.history[-1].iteration > case.problem.optimization.max_iterations:
        raise ValueError("preservation cannot exceed the frozen update cap")
    if after.converged != terminal_certificate(case, after):
        raise ValueError("endpoint convergence flag differs from its own certificate")
    if after.converged:
        return "endpoint"
    settings = case.problem.optimization
    design, physical = np.asarray(before.design_density), np.asarray(before.physical_density)
    if (
        not np.isfinite(before.compliance)
        or not np.all(np.isfinite(design))
        or not np.all(np.isfinite(physical))
        or np.any(design < settings.minimum_density)
        or np.any(design > 1)
        or abs(float(np.mean(physical)) - settings.volume_fraction) > 0.005
    ):
        raise ValueError("original candidate is not a valid own terminal witness")
    return "original"
