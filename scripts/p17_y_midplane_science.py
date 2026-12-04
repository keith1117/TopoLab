"""Produce one answer-blind first attempt or one independently scheduled uniform reference."""

import argparse
import hashlib
import json
import os
import resource
import stat
import sys
from pathlib import Path
from time import perf_counter

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src"), str(REPO / "scripts")]

from p17_m2_homotopy import atomic_new  # noqa: E402

WEIGHT_SHA256 = "4473bedccc8cdacb5e9a4c61ff071125bf006f81fe6ba9b715d8926d7e0cef4e"
ENV_THREADS = (
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
)


def read_regular(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError("unexpected row input type or size")
        data = stream.read(limit + 1)
        if len(data) != info.st_size:
            raise ValueError("row input length changed")
        return data


def load_p17(path):
    from p17_m2_scientific_control import decode_checkpoint, parameter_digest

    raw = read_regular(path, 1024**2)
    if hashlib.sha256(raw).hexdigest() != WEIGHT_SHA256:
        raise ValueError("checkpoint differs from the frozen P/17 bytes")
    header_length = int.from_bytes(raw[:8], "little")
    header = json.loads(raw[8 : 8 + header_length])
    meta = json.loads(header["__metadata__"]["topolab"])
    model = decode_checkpoint(
        raw,
        {
            "family": "P",
            "seed": 17,
            "epoch": 123,
            "context_sha256": meta["context_sha256"],
        },
    )
    return model, parameter_digest(model)


def reduced_result(problem, initial, progress, packet, output):
    import numpy as np

    from topolab.mesh import generate_structured_hex8
    from topolab.problem import IterationResult, TopologyResult
    from topolab.simp import apply_density_filter, build_density_filter
    from topolab.y_midplane import project_y_density
    from topolab.y_midplane_trajectory import full_terminal_analysis, run_midplane_steps

    opt = problem.optimization
    mesh = generate_structured_hex8(*problem.mesh.element_counts, lengths=problem.mesh.lengths)
    filt = build_density_filter(mesh, opt.filter_radius)
    steps = run_midplane_steps(problem, initial, reduced=True, max_updates=opt.max_iterations)
    history, changes = [], []
    converged = False
    sidecar = output.with_suffix(output.suffix + ".density.f64le")
    digest = hashlib.sha256()
    raw = packet["raw_reduced"] = {
        "path": sidecar.name,
        "dtype": "<f8",
        "field_order": ["design", "reduced_physical", "full_filtered_physical"],
        "elements": len(initial),
        "scalar_trace": [],
    }
    previous = previous_filtered = None
    with sidecar.open("xb") as stream:
        try:
            for current in steps:
                filtered = apply_density_filter(filt, current.design)
                if not np.array_equal(
                    project_y_density(problem.mesh.element_counts, filtered), current.physical
                ) or not np.allclose(filtered, current.physical, rtol=1e-9, atol=0):
                    raise ValueError("full filter and symmetric solver density differ")
                for a in (current.design, current.physical, filtered):
                    words = np.asarray(a, dtype="<f8").tobytes()
                    stream.write(words)
                    digest.update(words)
                point = {
                    "iteration": current.iteration,
                    "compliance": current.analysis.compliance,
                    "full_volume": float(np.mean(filtered)),
                    "reduced_volume": float(np.mean(current.physical)),
                    "filter_max_abs_difference": float(np.max(np.abs(filtered - current.physical))),
                }
                if previous is not None:
                    dc = float(np.max(np.abs(current.design - previous.design)))
                    changes.append(float(np.max(np.abs(filtered - previous_filtered))))
                    point.update(
                        design_change=dc,
                        full_physical_change=changes[-1],
                        reduced_physical_change=float(
                            np.max(np.abs(current.physical - previous.physical))
                        ),
                    )
                    state = IterationResult(
                        iteration=current.iteration,
                        compliance=current.analysis.compliance,
                        volume_fraction=point["full_volume"],
                        density_change=dc,
                        design_density=tuple(current.design.tolist()),
                        physical_density=tuple(filtered.tolist()),
                    )
                    history.append(state)
                    plateau = (
                        len(history) >= 11
                        and max(changes[-10:]) <= opt.convergence_tolerance
                        and 0
                        <= (history[-11].compliance - state.compliance) / history[-11].compliance
                        <= 2e-4
                    )
                    converged = dc <= opt.convergence_tolerance or plateau
                raw["scalar_trace"].append(point)
                progress("half_state", **point)
                previous, previous_filtered = current, filtered
                if converged:
                    break
        finally:
            steps.close()
            stream.flush()
            os.fsync(stream.fileno())
            raw.update(bytes=stream.tell(), sha256=digest.hexdigest())
    last = previous.analysis
    raw["terminal"] = {
        "compliance": last.compliance,
        "displacements": last.displacements.tolist(),
        "reactions": last.reactions.tolist(),
        "converged": converged,
    }
    progress("full_terminal_check_start")
    # The signed filter retains the round-off of the original full-domain operator.
    # Its independent full equilibrium has its own terminal record; the sidecar and
    # original reduced scalar trace above remain available for comparison.
    full = full_terminal_analysis(problem, previous_filtered)
    packet["terminal_recheck"] = {
        "full_compliance": full.compliance,
        "full_FEM": 1,
        "displacement_max_abs_difference": float(
            np.max(np.abs(full.displacements - last.displacements))
        ),
        "reaction_max_abs_difference": float(np.max(np.abs(full.reactions - last.reactions))),
    }
    if not (
        np.isclose(full.compliance, last.compliance, rtol=1e-9, atol=0)
        and np.allclose(full.displacements, last.displacements, rtol=1e-9, atol=1e-12)
        and np.allclose(full.reactions, last.reactions, rtol=1e-9, atol=1e-10)
    ):
        raise ValueError("reduced and full terminal equilibrium differ")
    history[-1] = history[-1].model_copy(update={"compliance": full.compliance})
    full_plateau = (
        len(history) >= 11
        and max(changes[-10:]) <= opt.convergence_tolerance
        and 0 <= (history[-11].compliance - full.compliance) / history[-11].compliance <= 2e-4
    )
    if (history[-1].density_change <= opt.convergence_tolerance or full_plateau) != converged:
        raise ValueError("full terminal solve changes the stopping certificate")
    return TopologyResult(
        converged=converged,
        compliance=full.compliance,
        history=tuple(history),
        design_density=history[-1].design_density,
        physical_density=history[-1].physical_density,
        displacements=tuple(full.displacements.tolist()),
        reactions=tuple(full.reactions.tolist()),
    )


def compute(args, packet, progress):
    if any(os.environ.get(key) != "1" for key in ENV_THREADS):
        raise RuntimeError("native thread environment differs from R5")
    import torch

    from topolab.problem import TopologyProblem

    torch.set_num_threads(1)
    torch.set_num_interop_threads(8)
    source = read_regular(args.problem, 64 * 1024)
    packet["problem_sha256"] = hashlib.sha256(source).hexdigest()
    problem = TopologyProblem.model_validate_json(source)

    def load_model():
        model, packet["parameter_sha256"] = load_p17(args.weights)
        packet["weight_sha256"] = WEIGHT_SHA256
        return model

    compute_first(
        problem,
        packet,
        progress,
        role=args.role,
        seed=17,
        load_model=load_model,
        output=args.output,
    )


def compute_first(problem, packet, progress, *, role, seed, load_model, output):
    """A5 first attempt. This interface receives no reference or other row result."""
    import numpy as np

    from topolab.b2_5_evaluation import _predict, _raw_uniform
    from topolab.b2_9_vector_load import encode_vector_load_case
    from topolab.b3_queries import TerminalWitness
    from topolab.b4_polish import polish
    from topolab.b4_terminal_preservation import select_terminal
    from topolab.baselines import BaselineMetrics, validate_refinement_quality
    from topolab.experiment import ExperimentCase, project_design_density
    from topolab.problem import solve_problem
    from topolab.y_midplane import project_y_density, uses_y_midplane

    opt = problem.optimization
    if (opt.max_iterations, opt.convergence_tolerance, opt.penalty) != (360, 0.01, 3):
        raise ValueError("invalid fixed R5 p3/.01/360 settings")
    if problem.initial_density is not None:
        raise ValueError("problem file may not supply a candidate initial state")
    case = ExperimentCase.from_problem(problem)
    if role not in ("candidate", "reference", "half-uniform"):
        raise ValueError("unknown scientific role")
    reduced = role != "reference" and uses_y_midplane(problem)
    if role == "half-uniform" and not reduced:
        raise ValueError("half-uniform requested for an ineligible physical case")
    if role in ("reference", "half-uniform"):
        branch = "y_midplane" if reduced else "uniform"
        raw = _raw_uniform(case)
    else:
        branch = "y_midplane" if reduced else f"P-keep/{seed}"
        model = load_model()
        raw = _predict(case, model, encoder=encode_vector_load_case)
    projected = project_design_density(case, raw)
    initial = projected.design_density
    packet["branch"] = branch
    packet["initialization"] = {
        "raw_density": raw.reshape(-1).tolist(),
        "raw_shape": list(raw.shape),
        "raw_sha256": hashlib.sha256(raw.astype("<f4").tobytes()).hexdigest(),
        "projected_design_density": initial.tolist(),
        "projected_physical_density": projected.physical_density.tolist(),
        "solver_initial_design_density": (
            project_y_density(problem.mesh.element_counts, initial) if reduced else initial
        ).tolist(),
    }
    progress("initialization_complete", branch=branch)
    if reduced:
        result = reduced_result(problem, initial, progress, packet, output)
    else:
        seeded = problem.model_copy(update={"initial_density": tuple(initial.tolist())})
        result = solve_problem(
            seeded,
            termination_policy="physical_plateau",
            iteration_callback=lambda s: progress(
                "full_update",
                iteration=s.iteration,
                compliance=s.compliance,
                density_change=s.density_change,
                volume=s.volume_fraction,
            ),
        )
        if role == "candidate":
            before = result
            after = polish(case, before, lambda: progress("polish_checkpoint"))
            choice = select_terminal(case, before, after)
            packet["continuation"] = {
                "choice": choice,
                "before": TerminalWitness.from_result(before).model_dump(mode="json"),
                "after": TerminalWitness.from_result(after).model_dump(mode="json"),
            }
            result = after if choice == "endpoint" else before
    packet["legacy_witness"] = TerminalWitness.from_result(result).model_dump(mode="json")
    # A comparison against the matched uniform requires a separate, authorized reader.
    # Local failure of the original stop/volume certificate triggers the fallback stop.
    volume_error = abs(float(np.mean(result.physical_density)) - opt.volume_fraction)
    if not result.converged or volume_error > 0.005:
        packet["fallback_triggered"] = role != "reference"
        packet["outcome"] = "FALLBACK_TRIGGERED" if role != "reference" else "INDETERMINATE"
        packet["error"] = {"converged": result.converged, "volume_error": volume_error}
        return
    if reduced:
        metrics = BaselineMetrics(
            iterations=len(result.history),
            final_compliance=result.compliance,
            physical_volume_error=volume_error,
        )
    else:
        progress("full_terminal_check_start")
        metrics = validate_refinement_quality(case, result, None)
    packet["own_terminal_metrics"] = metrics.model_dump(mode="json")
    progress("full_terminal_check_passed", compliance=metrics.final_compliance)
    packet["outcome"] = "TERMINAL_FOR_INDEPENDENT_REVIEW"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("reference", "candidate"))
    parser.add_argument("--problem", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--weights", type=Path)
    args = parser.parse_args()
    if (args.role == "candidate") != (args.weights is not None):
        parser.error("only candidate accepts and requires --weights")
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError("row output already present")
    start = perf_counter()
    packet = {
        "schema": "topolab.p17-y-midplane.row.v1",
        "role": args.role,
        "outcome": "INDETERMINATE",
        "fallback_triggered": False,
        "continuation": None,
    }
    journal_path = args.output.with_suffix(args.output.suffix + ".progress.jsonl")
    with journal_path.open("x", encoding="utf-8", buffering=1) as journal:

        def progress(event, **fields):
            if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss > 4 * 1024**3:
                raise MemoryError("4 GiB role RSS cap exceeded")
            print(
                json.dumps(
                    {"event": event, "elapsed": perf_counter() - start, **fields}, allow_nan=False
                ),
                file=journal,
            )

        try:
            progress("started", role=args.role)
            compute(args, packet, progress)
        except Exception as e:
            packet["outcome"] = "INDETERMINATE"
            packet["error"] = {"type": type(e).__name__, "message": str(e)}
        journal.flush()
        os.fsync(journal.fileno())
    packet["peak_rss_bytes_before_filing"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    packet["compute_wall_before_filing"] = perf_counter() - start
    atomic_new(args.output, packet)
    print(
        json.dumps(
            {
                "role": args.role,
                "outcome": packet["outcome"],
                "row_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return 0 if packet["outcome"] == "TERMINAL_FOR_INDEPENDENT_REVIEW" else 1


if __name__ == "__main__":
    sys.exit(main())
