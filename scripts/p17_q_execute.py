"""One observed E5-Q platform call. No implicit retries and no access to B1."""

import os
import sys
import time
import traceback
from pathlib import Path

FIRST = time.monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import p17_e5_native as n  # noqa: E402
import p17_q_gate as gate  # noqa: E402
import p17_q_rows as rows  # noqa: E402


def check(deadline):
    n.check_cancel()
    if time.monotonic() >= deadline:
        raise TimeoutError("Q job deadline")
    if n.self_rss() > n.LIMIT:
        raise MemoryError("4 GiB Q cap")


def scratch(job):
    return ROOT.parent.parent / "jobs" / job


def payload(folder, signature, role, deadline):
    spec, seal, _ = gate.validate_job(folder, signature)
    batch = spec["batch"]
    loc = scratch(spec["job"])
    root = loc / ("output" if role == "producer" else "review")
    owner = n.packet(folder / "outer-start.json")
    header = n.packet(loc / (role + "-command.json"))
    n.require(
        owner["registration"] == signature
        and owner["pid"] == os.getppid()
        and header["deadline"] == deadline < owner["deadline"]
        and time.monotonic() < deadline
        and header["argv"] == [str(rows.PYTHON), "-I", "-B", *sys.argv]
        and (batch not in gate.FORMAL or role == batch),
        "unregistered payload",
    )
    n.put(
        root / "began.json",
        dict(role=role, ppid=os.getppid(), pid=os.getpid(), registration=signature, first=FIRST),
    )

    def checkpoint():
        check(deadline)

    try:
        bundle = gate.bound(rows.WORKERS / "build.json", seal["workers"])
        checkpoint()
        archive = gate.acquire(folder, signature, role) if batch in gate.FORMAL else None
        checkpoint()
        if role == "producer":
            result = rows.produce(
                batch, root, archive, bundle, spec["freeze"], checkpoint, deadline - 2.0
            )
        else:
            from p17_q_readback import review

            public = batch != "audit"
            producer = loc if public else scratch("producer-01")
            result = review(
                batch if public else "producer",
                producer / "output",
                root,
                archive,
                bundle,
                spec["freeze"],
                checkpoint,
            )
        checkpoint()
        n.put(
            root / "result.json",
            dict(
                result=result,
                registration=signature,
                finished=time.monotonic(),
                rss=n.self_rss(),
                role=role,
            ),
        )
        checkpoint()
        return 0
    except BaseException as exc:
        note = dict(**n.error_record(exc), trace=traceback.format_exc(), when=time.monotonic())
        n.put(root / "error.json", note)
        raise


def verify_role(loc, role, batch, signature):
    outer = n.audit_observation(loc / role)
    cmd = n.packet(loc / (role + "-command.json"))
    n.require(
        outer["argv"] == cmd["argv"]
        and outer["cwd"] == str(ROOT)
        and outer["deadline"] == cmd["deadline"]
        and not n.read(loc / role / "stderr"),
        "unexpected custodian command or warning",
    )
    tasks = rows.activity_labels("producer" if batch == "audit" else batch)
    count = len(tasks)
    root = loc / ("output" if role == "producer" else "review")
    start = n.packet(root / "began.json")
    end = n.packet(root / "result.json")
    n.require(
        start["registration"] == end["registration"] == signature
        and start["role"] == end["role"] == role
        and start["ppid"] == outer["observer_pid"]
        and start["pid"] == outer["pid"]
        and outer["start"]
        <= start["first"]
        < end["finished"]
        <= outer["wait4_return_monotonic_seconds"]
        and end["rss"] <= outer["native_wait4_rss"]
        and end["result"]["count"] == count,
        "role boundary or count",
    )
    stats = dict(
        role=role,
        count=count,
        pid=outer["pid"],
        exit=outer["exit"],
        wait_status=outer["wait_status"],
        peak=outer["peak_rss_bytes"],
    )
    previous = start["first"]
    total = 0
    if role == "producer":
        dirs = [root / "rows" / f"{ix:03}" for ix in range(count)]
        n.require(set(dirs) == set((root / "rows").iterdir()), "unregistered workers")
        stats["family"] = n.audit_family(loc / role, dirs)
        stats["peak"] = stats["family"]["rss_bound"]
    else:
        n.require(
            not outer["cooperative"] and outer["start_new_session"] and outer["max_members"] == 1,
            "review isolation",
        )
    for ix in range(count):
        if role == "producer":
            paid = n.packet(dirs[ix] / "clock.json")
        else:
            paid = n.packet(root / f"fee-{ix:03}.json")
            n.require(
                paid["receipt"] == gate.sha(root / f"verified-{ix:03}.json")
                and paid["start_ns"] == n.packet(root / f"start-{ix:03}.json")["start_ns"],
                "unbound audit row",
            )
        n.require(
            paid["index"] == ix
            and previous <= paid["start_ns"] / 1e9 < paid["end_ns"] / 1e9 <= end["finished"]
            and paid["charged_ns"] == paid["end_ns"] - paid["start_ns"] + 10**9,
            "role fees",
        )
        previous = paid["end_ns"] / 1e9
        total += paid["charged_ns"]
    if role == "producer":
        n.require(total == end["result"]["paid_ns"], "unpaid production")
    stats["internal_charged_ns"] = total
    return stats


def command(loc, folder, role, signature, deadline):
    work = loc / role
    work.mkdir(mode=0o700)
    temp = loc / (role + "-home")
    temp.mkdir(mode=0o700)
    output = loc / ("output" if role == "producer" else "review")
    output.mkdir(mode=0o700)
    env = dict(PATH="/usr/bin:/bin", HOME=str(temp), TMPDIR=str(temp), **n.THREADS)
    argv = [
        str(rows.PYTHON),
        "-I",
        "-B",
        str(Path(__file__).resolve()),
        str(folder),
        signature,
        role,
        str(deadline),
    ]
    n.put(loc / (role + "-command.json"), dict(argv=argv, env=env, deadline=deadline))
    check(deadline - 2)
    n.observe(
        argv,
        cwd=ROOT,
        env=env,
        directory=work,
        deadline=deadline,
        family=True,
        max_members=2 if role == "producer" else 1,
        cooperative=role == "producer",
    )


def dispatch(folder, signature):
    spec, seal, intent = gate.validate_job(folder, signature)
    batch = spec["batch"]
    now = time.time()
    age = now - intent["first"] / 1000
    n.require(-0.01 <= age <= 25, "stale or future platform intent")
    limit = spec["budget"]["deadline_s"]
    deadline = min(FIRST + limit, time.monotonic() + limit - max(0, age))
    loc = scratch(spec["job"])
    n.put(
        folder / "outer-start.json",
        dict(
            first=FIRST,
            pid=os.getpid(),
            ppid=os.getppid(),
            registration=signature,
            deadline=deadline,
            epoch=now,
            age=age,
            python=sys.version,
            loc=str(loc),
        ),
    )
    try:
        loc.mkdir(mode=0o700)
        gate.runtime(seal, folder.parents[1])
        check(deadline)
        if batch == "audit":
            prior = folder.parent / "producer-01"
            index = n.packet(prior / "inventory.json")
            n.require(
                gate.file_set(scratch("producer-01")) == index["files"]
                and index["job"] == "producer-01",
                "changed production",
            )
        stages = [batch] if batch in gate.FORMAL else ["producer", "audit"]
        verified = []
        for role in stages:
            command(loc, folder, role, signature, deadline - 5.0)
            value = verify_role(loc, role, batch, signature)
            n.put(loc / (role + "-verified.json"), value)
            verified.append(value)
            check(deadline)
        n.require(
            len({v["count"] for v in verified}) == 1
            and sum(v["count"] for v in verified) == spec["budget"]["rows"],
            "account count",
        )
        if batch == "audit":
            n.require(gate.file_set(scratch("producer-01")) == index["files"], "producer mutated")
        gate.runtime(seal, folder.parents[1])
        check(deadline)
        result = dict(
            registration=signature,
            peak=max(n.self_rss(), *(v["peak"] for v in verified)),
            started=FIRST,
            finish=time.monotonic(),
            pid=os.getpid(),
            roles=verified,
            batch=batch,
            complete=True,
            epoch=time.time(),
        )
        n.require(result["peak"] <= n.LIMIT, "4 GiB envelope")
        n.put(folder / "outer-end.json", result)
        print(n.canonical(result).decode(), end="", flush=True)
    except BaseException as exc:
        note = dict(
            **n.error_record(exc),
            trace=traceback.format_exc(),
            when=time.monotonic(),
            pid=os.getpid(),
            registration=signature,
            peak=n.self_rss(),
        )
        n.put(folder / "outer-error.json", note)
        raise
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 3:
        sys.exit(dispatch(Path(sys.argv[1]), sys.argv[2]))
    n.require(len(sys.argv) == 5 and sys.argv[3] in gate.FORMAL, "unregistered payload role")
    sys.exit(payload(Path(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4])))
