"""Run one candidate or exact-merge public lane against synthetic data on native M2."""

import json
import math
import os
import platform
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
import p17_exposed18_native as native  # noqa: E402
import p17_exposed18_public_controls as controls  # noqa: E402
import p17_exposed18_receipts as receipts  # noqa: E402
from p17_exposed18_public_observer_audit import audit_control  # noqa: E402

EXE = ROOT / ".venv/bin/python"
ENTRY = Path(__file__).resolve()
PREFIX = "topolab-exposed18-public-"
SLOTS = {"candidate": "topolab-exposed18-dev-e2", "exact": "topolab-exposed18-run-e2"}


def git(*args):
    return subprocess.check_output(
        ["/usr/bin/git", "--no-replace-objects", *args], cwd=ROOT
    ).strip()


def checkpoint(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("public suite reached its own deadline")


def branch_controls():
    from p17_exposed18_metrics import half_problem
    from p17_y_midplane_public import fixture

    from topolab.b3_queries import policy_route
    from topolab.experiment import ExperimentCase
    from topolab.problem import TopologyProblem
    from topolab.y_midplane import uses_y_midplane

    cases = {
        key: fixture(key).model_dump(mode="json")
        for key in ("symmetric", "eccentric", "asymmetric_support")
    }
    for label, vol in (("boundary", 0.55), ("above", 0.60)):
        data = fixture("symmetric").model_dump(mode="json")
        data["optimization"]["volume_fraction"] = vol
        cases[label] = data
    z = fixture("symmetric").model_dump(mode="json")
    z["loads"][0]["direction"] = "z"
    cases["z"] = z
    s = fixture("symmetric").model_dump(mode="json")
    s["mesh"] = {"element_counts": [12, 6, 3], "lengths": [6, 3, 1.5]}
    s["loads"][0]["node"] = 12 + 13 * (3 + 7)
    cases["small"] = s
    result = {}
    for name, spec in cases.items():
        problem = TopologyProblem.model_validate(spec)
        branch = uses_y_midplane(problem)
        if branch != (name == "symmetric") or half_problem(problem) != branch:
            raise ValueError("producer and independent physical branch decision: " + name)
        old = policy_route(ExperimentCase.from_problem(problem), "P")
        if name in ("boundary", "above") and old != "specialist":
            raise ValueError("registered legacy specialist branch lost")
        result[name] = {"half": branch, "old_P_route": old}
    return result


def work(stage, task):
    from p17_exposed18_archive import public_capacity
    from p17_exposed18_arm_runtime import isolated_runner
    from p17_exposed18_public_audit import public_matrix, review_public_rows
    from p17_exposed18_public_producer import public_panel
    from p17_exposed18_writer import scientific_writer

    lane = Path("/private/tmp") / (PREFIX + stage + "-e2")
    context = native.packet(lane / "context.json")
    known = receipts.CONTRACT_SHA
    if (
        context["commit"] != git("rev-parse", "HEAD").decode()
        or context["contract_sha256"] != known
    ):
        raise ValueError("public worker source mismatch")
    contract = native.packet(receipts.CONTRACT)
    deadline = context["deadline_monotonic"]
    role_root = lane / "producer-output"

    def check():
        checkpoint(deadline)

    if task == "producer":
        role_root.mkdir(mode=0o700)
        writer = scientific_writer(role_root, receipts.P, contract["output_caps"][receipts.P])
        result = public_panel(
            role_root=role_root,
            contract_sha256=known,
            commit=context["commit"],
            checkpoint=check,
            writer=writer,
            run_candidate=isolated_runner(
                role_root / "rows", known, context["commit"], deadline, writer=writer
            ),
        )
        native.put(lane / "public-summary.json", result)
        interrupted = lane / "interrupted-producer"
        interrupted.mkdir(mode=0o700)
        real_writer = scientific_writer(
            interrupted, receipts.P, contract["output_caps"][receipts.P]
        )

        def occupied_second_reference(relative, packet):
            if relative.startswith("references/002-"):
                native.write_new(interrupted / "rows" / relative, b"registered occupied target")
            return real_writer(relative, packet)

        try:
            public_panel(
                role_root=interrupted,
                contract_sha256=known,
                commit=context["commit"],
                checkpoint=check,
                writer=occupied_second_reference,
                run_candidate=isolated_runner(
                    interrupted / "rows", known, context["commit"], deadline, writer=real_writer
                ),
            )
        except FileExistsError:
            pass
        else:
            raise ValueError("interrupted stream did not preserve its first write failure")
        return {"summary_sha256": native.digest(native.read(lane / "public-summary.json"))}
    if task == "auditor":
        first_stop = native.packet(lane / "interrupted-producer/rows/producer-failure.json")
        saved = first_stop["completed_rows"]
        if not (
            first_stop["error_type"] == "FileExistsError"
            and first_stop["attempted_rows"] == 2
            and len(saved) == 1
            and saved[0]["phase"] == "reference"
            and saved[0]["ordinal"] == 1
            and first_stop["unattempted_rows"] == 5
            and first_stop["current_row"]["ordinal"] == 2
            and first_stop["known_role_charge_lower_bound_seconds"]
            >= max(first_stop["internal_row_charge_seconds"], 2 + 10)
            and saved[0]["charged_seconds"] == first_stop["internal_row_charge_seconds"]
        ):
            raise ValueError("interrupted row sequence or charge not reconstructible")
        for member in ("packet", "cost"):
            desc = saved[0][member]
            raw = native.read(lane / "interrupted-producer/rows" / desc["path"], 16 * 2**20)
            if len(raw) != desc["byte_size"] or native.digest(raw) != desc["sha256"]:
                raise ValueError("completed row changed after stop")
        matrix = public_matrix()
        result = review_public_rows(
            role_root=role_root,
            contract_sha256=known,
            commit=context["commit"],
            checkpoint=check,
            producer_summary=native.packet(lane / "public-summary.json"),
        )
        registered_roots = tuple(
            Path(contract["e2"][key]) for key in ("evidence_root", "evidence_backup")
        )
        capacity = public_capacity(lane, registered_roots)
        native.put(lane / "archive-capacity.json", capacity)
        if capacity["status"] != "PASS":
            raise ValueError("public archive throughput has insufficient registered headroom")
        return {
            "interrupted_rows": {"attempted": 2, "completed": 1, "unattempted": 5},
            "branch_controls": branch_controls(),
            "metrics": matrix,
            "rows": result,
            "archive_capacity": capacity,
        }
    raise ValueError("unknown public task")


def run(stage):
    start = time.monotonic()
    if (
        ROOT.name != SLOTS[stage]
        or Path.cwd() != ROOT
        or platform.system() != "Darwin"
        or platform.machine() != "arm64"
        or subprocess.check_output(
            ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
        != "Apple M2"
    ):
        raise ValueError("public native identity mismatch")
    if any(os.environ.get(k) != v for k, v in native.THREADS.items()):
        raise ValueError("public thread settings mismatch")
    if (
        git("status", "--porcelain")
        or native.digest(native.read(receipts.CONTRACT)) != receipts.CONTRACT_SHA
    ):
        raise ValueError("protected public source or contract is dirty")
    lane = Path("/private/tmp") / (PREFIX + stage + "-e2")
    lane.mkdir(mode=0o700)
    commit = git("rev-parse", "HEAD").decode()
    registered = receipts.public_registration()["per_stage"]
    maximum = registered["max_native_dispatches"]
    deadline = start + registered["native_work_deadline_seconds"]
    context = {
        "stage": stage,
        "commit": commit,
        "contract_sha256": receipts.CONTRACT_SHA,
        "start_monotonic": start,
        "deadline_monotonic": deadline,
        "public_registration_sha256": receipts.PUBLIC_REGISTRATION_SHA,
        "registered_native_dispatches_max": maximum,
        "caller_margin_seconds": registered["caller_margin_seconds"],
        "public_cap_seconds": registered["budget_billed_seconds"],
    }
    native.put(lane / "context.json", context)
    try:
        results = {}
        for task in ("producer", "auditor"):
            path = lane / task
            path.mkdir(mode=0o700)
            child = [str(EXE), "-I", "-B", str(ENTRY), stage, task]
            native.observe(
                child,
                cwd=ROOT,
                env=dict(os.environ),
                directory=path,
                deadline=deadline,
                family=True,
                max_members=5,
            )
            seen = native.audit_observation(path)
            results[task] = {
                "stdout": native.packet(path / "stdout"),
                "exit": seen["exit"],
                "rss": seen["peak_rss_bytes"],
            }
        for kind in controls.KINDS:
            path = lane / kind
            path.mkdir(mode=0o700)
            child = [str(EXE), "-I", "-B", str(ENTRY), stage, kind]
            native.observe(
                child,
                cwd=ROOT,
                env=dict(os.environ),
                directory=path,
                deadline=deadline,
                family=True,
                max_members=5,
            )
            results[kind] = audit_control(lane, kind, context, ROOT)
        result = {**context, "status": "PASS_PUBLIC_REAL_ENTRY", "results": results}
    except Exception as exc:
        result = {
            **context,
            "status": "STOP_PUBLIC_REAL_ENTRY",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "traceback": traceback.format_exc(),
        }
    count = 1 + sum(1 for p in lane.rglob("dispatch.json") if p.is_file())
    result.update(local_wall_seconds=time.monotonic() - start, native_dispatches=count)
    if (
        not math.isfinite(result["local_wall_seconds"])
        or count > maximum
        or (result["status"] == "PASS_PUBLIC_REAL_ENTRY" and count != maximum)
        or result["local_wall_seconds"] + registered["native_launch_surcharge_seconds"] * count
        > context["public_cap_seconds"]
    ):
        result["status"] = "STOP_PUBLIC_COST"
    native.put(lane / "complete.json", result)
    return result


if __name__ == "__main__":
    stage = sys.argv[1]
    if stage not in SLOTS or len(sys.argv) not in (2, 3):
        raise SystemExit("registered stage and operation required")
    if len(sys.argv) == 3:
        task = sys.argv[2]
        if task in controls.KINDS:
            lane = Path("/private/tmp") / (PREFIX + stage + "-e2")
            ctx = native.packet(lane / "context.json")
            if (
                ctx["commit"] != git("rev-parse", "HEAD").decode()
                or ctx["contract_sha256"] != receipts.CONTRACT_SHA
            ):
                raise ValueError("control wrapper source mismatch")
            observed = controls.observe_control(lane, task, ctx)
            print(json.dumps(observed, allow_nan=False), flush=True)
            raise SystemExit(
                controls.CONTROL_EXIT if observed["status"] == "STOPPED_PUBLIC_SUBJECT" else 0
            )
        print(json.dumps(work(stage, task), allow_nan=False), flush=True)
    else:
        outcome = run(stage)
        print(
            json.dumps(
                {
                    "status": outcome["status"],
                    "contract_sha256": outcome["contract_sha256"],
                    "commit": outcome["commit"],
                    "native_dispatches": outcome["native_dispatches"],
                    "complete_sha256": native.digest(native.canonical(outcome)),
                }
            ),
            flush=True,
        )
        raise SystemExit(0 if outcome["status"] == "PASS_PUBLIC_REAL_ENTRY" else 1)
