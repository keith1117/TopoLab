"""One isolated development replay. This module is absent from both deployment workers."""

import argparse
import hashlib
import json
import os
import resource
import sys
from pathlib import Path
from time import monotonic_ns


def require(value, reason):
    if not value:
        raise ValueError(reason)


def field(case, seed, problem, raw, binding):
    import numpy as np

    nx, ny, nz = case.problem.mesh.element_counts
    shape = [1, nz, ny, nx]
    require((nx, ny, nz) in ((12, 6, 3), (24, 12, 6)), "physical dimensions")
    require(type(seed) is int and seed in (17, 29, 43), "unexpected seed")
    expected = dict(
        seed=seed,
        raw_sha256=hashlib.sha256(raw).hexdigest(),
        shape=shape,
        problem_sha256=hashlib.sha256(problem).hexdigest(),
    )
    require(
        type(binding) is dict
        and binding == expected
        and type(binding["seed"]) is int
        and all(type(x) is int for x in binding["shape"]),
        "prediction identity",
    )
    require(type(raw) is bytes and len(raw) == 4 * nx * ny * nz, "prediction size")
    data = np.frombuffer(raw, dtype="<f4").reshape(shape)
    require(np.all((0 <= data) & (data <= 1)), "prediction range")
    return data


class ArchivedPrediction:
    """Replace only the two inference events. No binding to a deployment checkpoint."""

    def __init__(self, case, data):
        self.case = case
        self.data = data
        self.ticket = object()
        self.step = 0
        self.events = []

    def __call__(self, name, operation, *args, **kwargs):
        if name == "weights":
            require(self.step == 0 and not args and not kwargs, "duplicate checkpoint event")
            self.step = 1
            return self.ticket
        if name == "predict":
            require(
                self.step == 1
                and len(args) == 2
                and args[0] == self.case
                and args[1] is self.ticket,
                "prediction scope",
            )
            self.step = 2
            return self.data
        require(
            self.step == 2 and name in ("project", "solve", "polish", "verify"),
            "unknown computation event",
        )
        start = monotonic_ns()
        try:
            return operation(*args, **kwargs)
        finally:
            self.events.append((name, start, monotonic_ns()))


def unavailable():
    raise PermissionError("no checkpoint inputs in historical development replay")


def checkpoint():
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss > 2**32:
        raise MemoryError("4 GiB replay limit")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--problem", type=Path, required=True)
    parser.add_argument("--prediction", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--method", choices=("Y/17", "Y/29", "Y/43"), required=True)
    parser.add_argument("--worker", choices=("I", "D"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    require(
        sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,
        "isolated, checked interpreter required",
    )
    runtime = Path(__file__).resolve().parents[2] / "workers" / args.worker
    sys.path[:0] = [str(runtime / "scripts"), str(runtime / "src")]
    import p17_exposed18_arm as arm

    from topolab.experiment import ExperimentCase
    from topolab.problem import TopologyProblem
    from topolab.y_midplane import uses_y_midplane

    require(
        Path(arm.__file__).resolve() == runtime / "scripts/p17_exposed18_arm.py",
        "wrong worker package",
    )
    require(all(os.environ.get(k) == "1" for k in arm.ENV_THREADS), "worker threads")
    cap = 16 * 1024**2
    bounds = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(
        resource.RLIMIT_FSIZE,
        tuple(cap if v == resource.RLIM_INFINITY else min(cap, v) for v in bounds),
    )
    started = monotonic_ns()
    problem = arm.read_regular(args.problem, 64 * 1024)
    spec = TopologyProblem.model_validate_json(problem)
    require(spec.initial_density is None, "unexpected initial density")
    case = ExperimentCase.from_problem(spec)
    opt = spec.optimization
    active = (
        uses_y_midplane(spec) and opt.volume_fraction - opt.minimum_density < 2 * opt.move_limit
    )
    require(args.worker == ("I" if active else "D"), "wrong physical route")
    seed = int(args.method.split("/")[1])
    data = field(
        case,
        seed,
        problem,
        arm.read_regular(args.prediction, 1728 * 4),
        json.loads(arm.read_regular(args.binding, 1024)),
    )
    access = ArchivedPrediction(case, data)
    access.events.append(("input", started, monotonic_ns()))
    sys._e5_call = access
    packet = arm.evaluate_arm(case, args.method, unavailable, args.output, checkpoint)
    require(
        access.step == 2 and packet["weight_loads"] == 0 and "torch" not in sys.modules,
        "non-replay computation",
    )
    checkpoint()
    before = monotonic_ns()
    arm.atomic_new(args.output, packet)
    digest = hashlib.sha256(arm.read_regular(args.output, cap)).hexdigest()
    access.events.append(("emit", before, monotonic_ns()))
    finished = monotonic_ns()
    print(
        json.dumps(
            dict(
                schema="topolab.e5.q.worker.v1",
                row_sha256=digest,
                method=args.method,
                case_id=case.case_id,
                outcome=packet["outcome"],
                ready_ns=started,
                finished_ns=finished,
                e5_clocks_ns=access.events,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
