"""One answer-blind E1 row. Its sandbox supplies the sole problem and selected P weight."""

import argparse
import hashlib
import json
import os
import resource
import sys
from contextlib import ExitStack, contextmanager
from pathlib import Path
from time import monotonic, perf_counter

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "scripts"), str(REPO / "src")]

from p17_m2_homotopy import atomic_new  # noqa: E402
from p17_m2_scientific_control import (  # noqa: E402
    MeasuredQueries,
    decode_checkpoint,
    parameter_digest,
)
from p17_y_midplane_science import ENV_THREADS, compute_first, read_regular  # noqa: E402

METHODS = ("Y/17", "Y/29", "Y/43", "uniform-y-midplane")
SCHEMA = "topolab.p17-y-midplane.exposed18-query.v1"
UNIFORM_SCHEMA = "topolab.v2.m2-scientific-query.v1"
WORKER_METHODS = (*METHODS, "uniform")


def checked_weight(raw, identity, seed):
    if (
        identity["family"] != "P"
        or identity["seed"] != seed
        or hashlib.sha256(raw).hexdigest() != identity["checkpoint_sha256"]
    ):
        raise ValueError("wrong candidate checkpoint or source identity")
    model = decode_checkpoint(raw, identity)
    if parameter_digest(model) != identity["parameter_sha256"]:
        raise ValueError("candidate parameter words differ from custody")
    return model


@contextmanager
def count_operations(counts, checkpoint):
    from topolab import b4_polish, baselines, simp, y_midplane, y_midplane_trajectory

    def counted(function, counter):
        def call(*args, **kwargs):
            checkpoint()
            if counter.endswith("_FEM") and counts["full_FEM"] + counts["half_FEM"] >= 726:
                raise RuntimeError("E1 new row FEM cap exhausted before next solve")
            if counter == "OC_updates" and counts[counter] >= 720:
                raise RuntimeError("E1 new row update cap exhausted before next update")
            counts[counter] += 1
            return function(*args, **kwargs)

        return call

    with ExitStack() as stack:

        def wrap(module, name, counter):
            original = getattr(module, name)
            stack.callback(setattr, module, name, original)
            setattr(module, name, counted(original, counter))

        for module in (simp, b4_polish, baselines, y_midplane, y_midplane_trajectory):
            counter = "half_FEM" if module is y_midplane else "full_FEM"
            wrap(module, "evaluate_compliance", counter)
        for module in (simp, b4_polish, y_midplane_trajectory):
            wrap(module, "optimality_criteria_update", "OC_updates")
        yield


def evaluate_arm(case, method, weight_loader, output, checkpoint):
    """Compute the frozen A5 first attempt and any fresh local fallback, on this row only."""
    if method not in METHODS:
        raise ValueError("unregistered E1 method")
    learned = method.startswith("Y/")
    if learned != (weight_loader is not None):
        raise PermissionError("only the selected learned arm receives a weight")
    seed = int(method.split("/")[1]) if learned else None
    operations = dict(full_FEM=0, half_FEM=0, OC_updates=0)
    started = perf_counter()
    packet = {
        "schema": SCHEMA,
        "method": method,
        "case_id": case.case_id,
        "role": "candidate" if learned else "half-uniform",
        "seed": seed,
        "continuation": None,
        "fallback_triggered": False,
        "fallback": None,
        "selected_weight_identity": None,
        "parameter_sha256": None,
        "weight_sha256": None,
        "weight_loads": 0,
        "fallback_seconds": 0.0,
        "measured_operations": operations,
    }

    def load_selected():
        raw, identity = weight_loader()
        model = checked_weight(raw, identity, seed)
        packet.update(
            selected_weight_identity=identity,
            parameter_sha256=identity["parameter_sha256"],
            weight_sha256=identity["checkpoint_sha256"],
            weight_loads=1,
        )
        return model

    def progress(event, **_):
        checkpoint()

    with count_operations(operations, checkpoint):
        compute_first(
            case.problem,
            packet,
            progress,
            role=packet["role"],
            seed=seed,
            load_model=load_selected if learned else None,
            output=output,
        )
        packet["first_attempt_seconds"] = perf_counter() - started
        packet["first_attempt_operations"] = operations.copy()
        if packet["fallback_triggered"]:
            fallback_started = perf_counter()
            fallback = {"role": "reference", "continuation": None, "fallback_triggered": False}
            compute_first(
                case.problem,
                fallback,
                progress,
                role="reference",
                seed=None,
                load_model=None,
                output=output,
            )
            packet["fallback"] = fallback
            packet["fallback_seconds"] = perf_counter() - fallback_started
    checkpoint()
    return packet


def main(argv=None):
    file_cap = 16 * 1024**2
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(
        resource.RLIMIT_FSIZE,
        tuple(
            file_cap if bound == resource.RLIM_INFINITY else min(bound, file_cap)
            for bound in (soft, hard)
        ),
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--problem", type=Path, required=True)
    parser.add_argument("--method", choices=WORKER_METHODS, required=True)
    parser.add_argument("--weight", type=Path)
    parser.add_argument("--weight-id", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if (args.weight is None) != (args.weight_id is None) or (
        args.method.startswith("Y/") != (args.weight is not None)
    ):
        parser.error("weight and checked identity belong only to a selected P arm")
    if any(os.environ.get(k) != "1" for k in ENV_THREADS):
        raise RuntimeError("native thread environment differs")
    import torch

    from topolab.experiment import ExperimentCase
    from topolab.problem import TopologyProblem

    torch.set_num_threads(1)
    torch.set_num_interop_threads(8)

    def checkpoint():
        if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss > 4 * 1024**3:
            raise MemoryError("4 GiB role RSS exceeded")

    def weight_loader():
        return read_regular(args.weight, 1024**2), json.loads(read_regular(args.weight_id, 8192))

    ready = monotonic()
    raw_problem = read_regular(args.problem, 64 * 1024)
    problem = TopologyProblem.model_validate_json(raw_problem)
    if problem.initial_density is not None:
        raise ValueError("E1 row supplied an initial answer in place of physical input")
    case = ExperimentCase.from_problem(problem)
    if args.method == "uniform":
        # The exact R5 query, with its own FEM/window witnesses and no reference input.
        measured = MeasuredQueries({}, None, checkpoint=checkpoint, fem_cap=362)
        packet = measured.evaluate(case, "uniform", None, phase="query")
        packet.pop("software_only")  # The parent binds actual contract scope.
        packet["weight_loads"] = 0
        packet["outcome"] = (
            "TERMINAL_FOR_INDEPENDENT_REVIEW"
            if packet["attempt"]["succeeded"] and packet["fallback"] is None
            else "UNIFORM_QUERY_FAILED"
        )
    else:
        packet = evaluate_arm(
            case, args.method, weight_loader if args.weight else None, args.output, checkpoint
        )
    packet["problem_sha256"] = hashlib.sha256(raw_problem).hexdigest()
    packet["worker_ready_monotonic_seconds"] = ready
    checkpoint()
    atomic_new(args.output, packet)
    raw_digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
    result_ready = monotonic()
    print(
        json.dumps(
            {
                "schema": packet["schema"],
                "method": args.method,
                "case_id": case.case_id,
                "outcome": packet["outcome"],
                "row_sha256": raw_digest,
                "worker_result_ready_monotonic_seconds": result_ready,
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
