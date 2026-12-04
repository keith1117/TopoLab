"""Run an answer-blind arm with just its physical problem and selected checkpoint."""

import json
import tempfile
from pathlib import Path

import p17_exposed18_native as native
from p17_y_midplane_cases import code_closure

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ENTRY = SCRIPTS / "p17_exposed18_arm.py"
PYTHON = ROOT / ".venv/bin/python"
METHODS = ("Y/17", "Y/29", "Y/43", "uniform-y-midplane", "uniform")


def profile(inputs, writable):
    sources = code_closure(
        ENTRY,
        [
            SCRIPTS / name
            for name in (
                "p17_y_midplane_science.py",
                "p17_m2_scientific_control.py",
                "p17_m2_homotopy.py",
                "p17_m2_input_export.py",
            )
        ],
    )
    literals = [
        *inputs,
        *sources,
        SCRIPTS,
        ROOT / "src",
        ROOT / "src/topolab",
        ROOT / ".venv/pyvenv.cfg",
        ROOT / "docs/planning/p17_m2_input_export_preparation_proposal.json",
    ]
    runtime = [
        "/Library/Frameworks/Python.framework/Versions/3.12",
        ROOT / ".venv",
        "/System",
        "/usr/lib",
        "/usr/share",
        "/Library/Apple",
        "/private/var/db/dyld",
        "/private/var/db/timezone",
        "/dev",
    ]

    def rules(kind, paths):
        return "\n".join(f"({kind} {json.dumps(str(path))})" for path in paths)

    return (
        '(version 1)\n(deny default)\n(import "dyld-support.sb")\n'
        "(allow mach-bootstrap syscall*)\n(allow signal (target self))\n"
        "(allow sysctl-read)\n(allow process-exec)\n(allow file-read-metadata)\n"
        "(allow mach-lookup)\n(allow ipc-posix-shm-read* ipc-posix-shm-write*)\n"
        "(allow file-read* file-map-executable\n" + rules("subpath", runtime) + ")\n"
        "(allow file-read*\n" + rules("literal", literals) + ")\n"
        "(allow file-read* file-write*\n" + rules("subpath", writable) + ")\n"
    ).encode("utf-8")


def worker_argv(method, private, target, policy):
    names = [private / "problem.json"]
    args = [
        "/usr/bin/sandbox-exec",
        "-f",
        str(policy),
        str(PYTHON),
        "-I",
        "-B",
        str(ENTRY),
        "--problem",
        str(names[0]),
        "--method",
        method,
    ]
    if method.startswith("Y/"):
        names.extend((private / "weight.safetensors", private / "weight-id.json"))
        args.extend(("--weight", str(names[1]), "--weight-id", str(names[2])))
    args.extend(("--output", str(target)))
    return args, names


def file_ref(path, rows, cap):
    raw = native.read(path, cap)
    return {
        "path": str(path.relative_to(rows)),
        "byte_size": len(raw),
        "sha256": native.digest(raw),
    }


def isolated_runner(rows, contract_sha256, commit, deadline, *, writer):
    def execute(case, method, checkpoint_view, row_dir):
        row_dir = Path(row_dir)
        native.require(
            row_dir.parent == rows / "arms"
            and method in METHODS
            and (checkpoint_view is not None) == method.startswith("Y/"),
            "candidate view or method differs",
        )
        row_dir.mkdir(mode=0o700)
        out = row_dir / "output"
        out.mkdir(mode=0o700)
        target = out / "packet.json"
        with tempfile.TemporaryDirectory(prefix="topolab-e2-arm-", dir="/private/tmp") as d:
            private = Path(d)
            tmp = private / "tmp"
            tmp.mkdir(mode=0o700)
            policy = row_dir / "role.sb"
            argv, names = worker_argv(method, private, target, policy)
            raw_problem = native.canonical(case.problem.model_dump(mode="json"))
            native.write_new(names[0], raw_problem)
            if checkpoint_view is not None:
                raw, identity = checkpoint_view
                native.require(
                    identity["family"] == "P"
                    and identity["seed"] == int(method.split("/")[1])
                    and native.digest(raw) == identity["checkpoint_sha256"],
                    "unbound selected weight",
                )
                native.write_new(names[1], raw)
                native.put(names[2], identity)
            sb = profile(names, (out, tmp))
            native.write_new(policy, sb)
            facts = dict(
                contract_sha256=contract_sha256,
                commit=commit,
                method=method,
                case_id=case.case_id,
                problem_sha256=native.digest(raw_problem),
                weight_sha256=None if checkpoint_view is None else native.digest(raw),
                profile_sha256=native.digest(sb),
                private_root=str(private),
            )
            native.put(row_dir / "binding.json", facts)
            native.observe(
                argv,
                cwd=tmp,
                env={
                    "PATH": "/usr/bin:/bin",
                    "HOME": str(tmp),
                    "TMPDIR": str(tmp),
                    **native.THREADS,
                },
                directory=row_dir,
                deadline=deadline,
                family=False,
                max_members=1,
            )
        receipt = audit_return(
            row_dir,
            expected_method=method,
            expected_case_id=case.case_id,
            contract_sha256=contract_sha256,
            commit=commit,
        )
        arm = json.loads(native.read(target, 16 * 1024**2))
        sidecar = target.with_name("packet.json.density.f64le")
        return dict(
            packet=arm,
            receipt=receipt,
            packet_file=file_ref(target, rows, 16 * 1024**2),
            sidecar_file=file_ref(sidecar, rows, 14971392) if sidecar.exists() else None,
        )

    def run_candidate(case, method, checkpoint_view, row_dir):
        writer.reserve_arm(row_dir)
        try:
            result = execute(case, method, checkpoint_view, row_dir)
        except BaseException as first:
            try:
                writer.finish_arm(row_dir)
            except BaseException as secondary:
                first.add_note(f"partial output accounting also failed: {secondary}")
            raise
        writer.finish_arm(row_dir)
        return result

    return run_candidate


def audit_return(row_root, *, expected_method, expected_case_id, contract_sha256, commit):
    d = Path(row_root)
    facts = native.packet(d / "binding.json")
    native.require(
        facts["method"] == expected_method
        and facts["case_id"] == expected_case_id
        and facts["contract_sha256"] == contract_sha256
        and facts["commit"] == commit,
        "candidate original binding differs",
    )
    private = Path(facts["private_root"])
    out, tmp = d / "output", private / "tmp"
    native.require(
        private.parent == Path("/private/tmp") and private.name.startswith("topolab-e2-arm-"),
        "invalid candidate input root",
    )
    target = out / "packet.json"
    argv, inputs = worker_argv(expected_method, private, target, d / "role.sb")
    native.require(
        native.read(d / "role.sb") == profile(inputs, (out, tmp))
        and facts["profile_sha256"] == native.digest(native.read(d / "role.sb")),
        "candidate sandbox differs",
    )
    raw = native.read(target, 16 * 1024**2)
    arm = json.loads(raw)
    identity = arm["selected_weight_identity"]
    learned = expected_method.startswith("Y/")
    native.require(
        arm["case_id"] == expected_case_id
        and arm["method"] == expected_method
        and facts["problem_sha256"] == arm["problem_sha256"]
        and (
            (
                learned
                and isinstance(identity, dict)
                and identity["family"] == "P"
                and identity["seed"] == int(expected_method.split("/")[1])
                and facts["weight_sha256"] == identity["checkpoint_sha256"] == arm["weight_sha256"]
            )
            or (
                not learned
                and identity is None
                and facts["weight_sha256"] is None
                and arm.get("weight_sha256") is None
            )
        ),
        "isolated source/problem or selected-weight readback differs",
    )
    record = native.audit_observation(d)
    stdout = native.packet(d / "stdout")
    raw_schema = (
        "topolab.v2.m2-scientific-query.v1"
        if expected_method == "uniform"
        else "topolab.p17-y-midplane.exposed18-query.v1"
    )
    ready = arm["worker_ready_monotonic_seconds"]
    result_ready = stdout["worker_result_ready_monotonic_seconds"]
    native.require(
        stdout["schema"] == arm["schema"] == raw_schema
        and stdout["outcome"] == arm["outcome"]
        and record["start"]
        <= ready
        <= result_ready
        <= record["wait4_return_monotonic_seconds"]
        <= record["end"]
        and record["argv"] == argv
        and record["cwd"] == str(tmp)
        and stdout["method"] == expected_method
        and stdout["case_id"] == expected_case_id
        and stdout["row_sha256"] == native.digest(raw),
        "candidate original exit/output differs",
    )
    return {
        **record,
        "contract_sha256": contract_sha256,
        "commit": commit,
        "method": expected_method,
        "case_id": expected_case_id,
        "profile_sha256": facts["profile_sha256"],
        "worker_output_sha256": stdout["row_sha256"],
        "worker_ready_monotonic_seconds": ready,
        "worker_result_ready_monotonic_seconds": result_ready,
    }
