"""One charged row per isolated worker. Keep model and historical interfaces disjoint."""

import json
import tempfile
import time
from collections import namedtuple
from pathlib import Path

import p17_e5_native as n
import p17_e5_pressure as pressure
from p17_e5_selector import choose_worker

# Custody metadata stays in the controller. A producer never receives a reference.
RowInput = namedtuple("RowInput", ("case", "seed", "blob", "source", "reference"))
ROOT = Path(__file__).resolve().parents[1]
WORKERS = ROOT.parent / "workers"
PYTHON = ROOT / ".venv/bin/python"
REPLAY = ROOT / "scripts/p17_q_replay.py"
CAP = 16 * 1024**2
MAX_SIDE = 361 * 3 * 1728 * 8
ROUTES = {"s0": "s", "l2": "l", "h4": "h-", "h2": "h+", "h3": "h+"}
# One fresh full worker and one separate historical probe per pair.
BATCHES = {
    "candidate": (("s0", "YR"), ("h2", "RY"), ("h4", "YR")),
    "exact": (("h2", "YR"), ("l2", "RY"), ("s0", "RY")),
    "preflight": (("h3", "RY"),),
}


def public_source(public, label, *, full, audit):
    """The public prediction is unavailable to a full worker, including in reverse order."""
    from topolab.experiment import ExperimentCase

    n.require(label in ROUTES, "unknown calibration problem")
    manifest = n.read(public.parent / "public-files.json")
    n.require(
        n.digest(manifest) == "df8fb4c69567f49b4cd653bf69a1ab164595b2121367a4cb87d27dfc782cb4cd",
        "public fixture manifest",
    )

    def confirmed(name):
        raw = n.read(public / name, 1024**2)
        n.require(n.digest(raw) == json.loads(manifest)[name], "public fixture identity")
        return raw

    case = ExperimentCase.model_validate_json(confirmed(label + ".json"))
    model = json.loads(confirmed("identity.json"))
    blob = confirmed("public.safetensors" if full else label + ".f32")
    source = dict(
        model=model, problem_sha256=n.digest(n.canonical(case.problem.model_dump(mode="json")))
    )
    if full:
        n.require(n.digest(blob) == model["checkpoint_sha256"], "synthetic model mismatch")
    else:
        source["raw_sha256"] = n.digest(blob)
    ref = None
    if audit:
        note = json.loads(confirmed(label + ".audit.json"))
        n.require(
            note["case_id"] == case.case_id and note["raw_sha256"] == n.digest(blob),
            "public calibration prediction or case differs",
        )
        ref = note["reference"]
    return RowInput(case, 17, blob, source, ref)


def profile(sources, inputs, tmp, output):
    def rules(kind, paths):
        return "\n".join(f"({kind} {json.dumps(str(p))})" for p in paths)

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
    return (
        '(version 1)\n(deny default)\n(import "dyld-support.sb")\n'
        "(allow mach-bootstrap syscall*)\n(allow signal (target self))\n"
        "(allow sysctl-read)\n(allow process-exec)\n(allow file-read-metadata)\n"
        "(allow mach-lookup)\n(allow ipc-posix-shm-read* ipc-posix-shm-write*)\n"
        "(allow file-read* file-map-executable\n" + rules("subpath", runtime) + ")\n"
        "(allow file-read*\n" + rules("literal", [*inputs, *sources]) + ")\n"
        "(allow file-read* file-write*\n" + rules("subpath", [output, tmp]) + ")\n"
    ).encode()


def launch_spec(full, worker, method, private, folder, bundle):
    n.require(worker in ("D", "I") and method in ("Y/17", "Y/29", "Y/43"), "worker choice")
    root = WORKERS / worker
    out = folder / "output"
    policy = folder / "role.sb"
    script = root / "scripts/p17_exposed18_arm.py" if full else REPLAY
    inputs = [private / "problem.json"]
    command = [
        "/usr/bin/sandbox-exec",
        "-f",
        str(policy),
        str(PYTHON),
        "-I",
        "-B",
        str(script),
        "--problem",
        str(inputs[0]),
        "--method",
        method,
    ]
    if full:
        inputs.extend([private / "public.safetensors", private / "identity.json"])
        command.extend(["--weight", str(inputs[1]), "--weight-id", str(inputs[2])])
    else:
        inputs.extend([private / "field.f32", private / "binding.json"])
        command.extend(
            ["--prediction", str(inputs[1]), "--binding", str(inputs[2]), "--worker", worker]
        )
    command.extend(["--output", str(out / "packet.json")])
    allow = [
        root / key
        for key in sorted(bundle[worker]["sources"])
        if key.endswith(".py") or key.endswith("p17_m2_input_export_preparation_proposal.json")
    ]
    n.require(all(p.is_relative_to(root) and ".." not in p.parts for p in allow), "source path")
    allow.extend([root / "src", root / "src/topolab", root / "scripts"])
    if not full:
        allow.append(REPLAY)
    sb = profile(allow, inputs, private / "tmp", out)
    return command, inputs, sb


def meta(case, seed, blob):
    return dict(
        seed=seed,
        problem_sha256=n.digest(n.canonical(case.problem.model_dump(mode="json"))),
        raw_sha256=n.digest(blob),
        shape=[1, *reversed(case.problem.mesh.element_counts)],
    )


def observe_worker(folder, material, full, worker, bundle, limit, scope):
    case, seed, blob, source, ref = material
    n.require(ref is None and (not full or seed == 17), "forbidden worker view")
    problem = n.canonical(case.problem.model_dump(mode="json"))
    n.require(source["problem_sha256"] == n.digest(problem), "case binding")
    method = f"Y/{seed}"
    out = folder / "output"
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix="topolab-q-arm-", dir="/private/tmp") as dirname:
        private = Path(dirname)
        tmp = private / "tmp"
        tmp.mkdir(mode=0o700)
        cmd, names, sb = launch_spec(full, worker, method, private, folder, bundle)
        items = (problem, blob, n.canonical(source["model"] if full else meta(case, seed, blob)))
        for p, raw in zip(names, items, strict=True):
            n.write_new(p, raw)
        n.write_new(folder / "role.sb", sb)
        n.put(
            folder / "binding.json",
            dict(
                scope=scope,
                method=method,
                case_id=case.case_id,
                worker=worker,
                full=full,
                source=source,
                private=str(private),
                profile=n.digest(sb),
                inputs=[n.digest(x) for x in items],
            ),
        )
        n.observe(
            cmd,
            cwd=tmp,
            env={"PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp), **n.THREADS},
            directory=folder,
            deadline=limit,
            family=False,
            max_members=1,
        )
    return n.audit_observation(folder)


def read_packet(folder, receipt):
    raw = n.read(folder / "output/packet.json", CAP)
    line = n.packet(folder / "stdout")
    n.require(
        line["row_sha256"] == n.digest(raw) and not n.read(folder / "stderr"),
        "incomplete worker stream or unexpected stderr",
    )
    p = json.loads(raw)
    for key in ("method", "case_id", "outcome"):
        n.require(line[key] == p[key], "worker claim differs")
    side = None
    files = {"packet.json"}
    if p["branch"] == "y_midplane":
        name = "packet.json.density.f64le"
        files.add(name)
        side = n.read(folder / "output" / name, MAX_SIDE)
        n.require(
            p["raw_reduced"]["path"] == name
            and p["raw_reduced"]["sha256"] == n.digest(side)
            and len(side) == p["raw_reduced"]["bytes"],
            "sidecar identity",
        )
    n.require(
        files == {f.name for f in (folder / "output").iterdir()} and receipt["exit"] == 0,
        "unexpected worker output",
    )
    return p, line, side, len(raw) + len(side or b"")


def activity_labels(batch):
    if batch == "producer":
        return [(None, "R") for _ in range(54)]
    return [(label, kind) for label, order in BATCHES[batch] for kind in order]


def produce(batch, root, archive, bundle, scope, checkpoint, deadline):
    from topolab.y_midplane import uses_y_midplane

    rows = root / "rows"
    rows.mkdir(mode=0o700)
    first = last = None
    guards = []
    finished = []
    for ix, (label, kind) in enumerate(activity_labels(batch)):
        checkpoint()
        before = time.monotonic_ns()
        folder = rows / f"{ix:03}"
        folder.mkdir(mode=0o700)
        n.put(folder / "started.json", dict(index=ix, label=label, kind=kind, start_ns=before))
        guard_begin = time.monotonic_ns()
        try:
            pressure.watch_launch(
                pressure.host_counters(),
                first,
                last,
                guards,
                pressure.host_counters,
                time.sleep,
                checkpoint,
                limit=240 if archive else 45,
            )
        finally:
            if len(guards) == ix + 1:
                n.put(folder / "guard.json", guards[ix])
        first = pressure.host_counters()
        guard = time.monotonic_ns() - guard_begin
        full = kind == "Y"
        if archive:
            n.require(not full and label is None and batch == "producer", "formal replay only")
            material = archive.next(ix)
        else:
            material = public_source(ROOT.parent / "public", label, full=full, audit=False)
        case, seed = material.case, material.seed
        mark = time.monotonic_ns()
        worker = choose_worker(f"Y/{seed}", case.problem, uses_y_midplane)
        choice = time.monotonic_ns() - mark
        checkpoint()
        receipt = observe_worker(folder, material, full, worker, bundle, deadline, scope)
        packet, line, side, size = read_packet(folder, receipt)
        n.require(
            packet["case_id"] == case.case_id
            and packet["method"] == f"Y/{seed}"
            and packet["weight_loads"] == int(full)
            and (worker == "I") == ("initialization_rule" in packet),
            "incorrect role or initialization",
        )
        # Pay for durable write of the complete compact record and read it back here.
        delivery = dict(
            scope=scope,
            worker=worker,
            index=ix,
            kind=kind,
            packet=packet,
            packet_sha256=line["row_sha256"],
            exit_sha256=n.digest(n.read(folder / "exit.json")),
        )
        raw = n.canonical(delivery)
        n.require(len(raw) <= CAP, "compact output bound")
        n.write_new(folder / "delivery.json", raw)
        last = pressure.host_counters()
        del side, material, packet, delivery, raw
        end = time.monotonic_ns()
        paid = dict(
            index=ix,
            label=label,
            kind=kind,
            start_ns=before,
            end_ns=end,
            guard_ns=guard,
            selector_ns=choice,
            first=first,
            last=last,
            output_bytes=size,
            wall_ns=end - before,
            charged_ns=end - before + 1_000_000_000,
        )
        n.put(folder / "clock.json", paid)
        finished.append(paid["charged_ns"])
        checkpoint()
        print("returned", ix, worker, kind, flush=True)
    proof = archive.finish() if archive else None
    return dict(
        count=len(finished),
        paid_ns=sum(finished),
        custody=proof,
        guard_windows=sum(len(t["windows"]) for t in guards),
    )
