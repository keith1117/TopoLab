"""Darwin outer observer. Preserve bounded output and wait4 even on an overrun."""

import hashlib
import json
import os
import resource
import selectors
import signal
import stat
import subprocess
import tempfile
import time
from pathlib import Path

LIMIT = 2**32
OUTPUT_CAP = 4 * 1024**2
THREADS = dict.fromkeys(
    (
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ),
    "1",
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (
        json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
        + "\n"
    ).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, raw):
    path = Path(path)
    fd = os.open(path, os.O_NOFOLLOW | os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    require(read(path, len(raw)) == raw, "durable write readback differs")


def put(path, obj):
    write_new(path, canonical(obj))


def read(path, cap=OUTPUT_CAP):
    path = Path(path)
    require(path.resolve(strict=True) == path, "aliased evidence path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(fd)
        require(
            stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            "invalid evidence member",
        )
        raw = stream.read(before.st_size + 1)
        after = os.fstat(fd)
        closed = path.lstat()
    keys = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns")
    require(
        len(raw) == before.st_size
        and all(getattr(before, k) == getattr(after, k) == getattr(closed, k) for k in keys),
        "member changed during read",
    )
    return raw


def packet(path):
    return json.loads(read(path, 32 * 1024**2))


def self_rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def owned_tree(rows, child, pgid, known):
    """Follow ancestry across sessions; retain orphans only under the same sampled identity."""
    children = {}
    owned = {r[0] for r in rows if known.get(r[0]) == (r[2], r[4])}
    for row in rows:
        children.setdefault(row[1], []).append(row[0])
    if child is not None:
        owned.add(child)  # direct child is unreaped, so its pid cannot have been recycled
        if pgid is not None:
            owned.update(r[0] for r in rows if r[2] == pgid)
    pending = list(owned)
    while pending:
        for pid in children.get(pending.pop(), ()):
            if pid not in owned:
                owned.add(pid)
                pending.append(pid)
    return [r for r in rows if r[0] in owned]


def snapshot(pgid, controller, child, known):
    """Observe the child and registered descendants, including separately timed B groups."""
    identity = None
    with tempfile.TemporaryFile() as stream:
        ps = subprocess.Popen(
            ["/bin/ps", "-axo", "pid=,ppid=,pgid=,rss=,ruid=,uid=,rgid=,gid=,lstart="],
            stdout=stream,
            stdin=subprocess.DEVNULL,
            env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"},
        )
        until = time.monotonic() + 2
        timed_out = False
        signal_error = None
        while True:
            got, status, usage = os.wait4(ps.pid, os.WNOHANG)
            if got:
                break
            if time.monotonic() >= until:
                if timed_out:
                    raise TimeoutError(f"RSS sampler pid={ps.pid} wait4 unknown: {signal_error}")
                timed_out = True
                try:
                    os.kill(ps.pid, signal.SIGKILL)
                except OSError as exc:
                    signal_error = str(exc)
                until = time.monotonic() + 1
            time.sleep(0.005)
        ps.returncode = os.waitstatus_to_exitcode(status)
        require(
            not timed_out and ps.returncode == 0 and usage.ru_maxrss > 0,
            f"RSS sampler pid={ps.pid} wait_status={status} timed_out={timed_out}: {signal_error}",
        )
        stream.seek(0)
        rows = []
        for line in stream:
            pid, parent, group, rss, uid, euid, gid, egid, started = line.strip().split(None, 8)
            if int(pid) == child:
                identity = dict(
                    pid=child,
                    ppid=int(parent),
                    pgid=int(group),
                    uid=int(uid),
                    euid=int(euid),
                    gid=int(gid),
                    egid=int(egid),
                    birth=started.decode("ascii"),
                )
            if int(pid) not in (ps.pid, controller):
                rows.append(
                    [int(pid), int(parent), int(group), int(rss) * 1024, started.decode("ascii")]
                )
        rows = owned_tree(rows, child, pgid, known)
    return {
        "mono": time.monotonic(),
        "direct_child": identity,
        "sampler_pid": ps.pid,
        "sampler_wait_status": status,
        "sampler_rss": usage.ru_maxrss,
        "observer_rss": self_rss(),
        "members": rows,
    }


def error_record(exc):
    return {
        "error_type": type(exc).__name__,
        "error": str(exc),
        "errno": getattr(exc, "errno", None),
    }


def observe(argv, *, cwd, env, directory, deadline, family, max_members, on_stop_group_check=None):
    """The creating parent owns the wait4 status and directly supervises its held child PID."""
    require(on_stop_group_check is None or family, "group fixture requires a private session")
    # The observer exclusively owns wait4; an auto-reaping SIGCHLD disposition would
    # invalidate the unreaped PID guarantee used for direct-child signalling.
    require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, "exclusive child wait required")
    start, epoch = time.monotonic(), time.time()
    supervisor = dict(
        pid=os.getpid(),
        ppid=os.getppid(),
        pgid=os.getpgrp(),
        sid=os.getsid(0),
        uid=os.getuid(),
        euid=os.geteuid(),
        gid=os.getgid(),
        egid=os.getegid(),
    )
    dispatch = dict(
        argv=argv,
        cwd=str(cwd),
        start=start,
        epoch=epoch,
        observer_pid=os.getpid(),
        supervisor=supervisor,
        start_new_session=family,
    )
    put(directory / "dispatch.json", dispatch)
    state = {
        k: {"bytes": 0, "hash": hashlib.sha256(), "prefix": bytearray()}
        for k in ("stdout", "stderr")
    }
    process = subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
        env=env,
        start_new_session=family,
    )
    group = process.pid if family else supervisor["pgid"]
    child_identity = dict(
        pid=process.pid,
        ppid=os.getpid(),
        pgid=None,
        sid=None,
        uid=None,
        euid=None,
        gid=None,
        egid=None,
        birth=None,
    )
    known = {}
    indirect_cleanup_unconfirmed = False
    samples, attempts, cleanup_errors = [], [], []
    first = group_check = final = status = usage = reaped_at = None
    stopped_child = tree_closed = wait_lost = False
    sampled_bytes = 2
    end_of_stream = set()

    def trigger(reason, exc=None):
        nonlocal first
        if first is None:
            first = dict(
                reason=reason,
                monotonic=time.monotonic(),
                pid=process.pid,
                pgid=group,
                observed_bytes={k: v["bytes"] for k, v in state.items()},
            )
            if exc is not None:
                first.update(error_record(exc))
            # If cleanup itself raises, a reader can already recover the measured first cause.
            try:
                put(directory / "first-trigger.json", first)
            except (OSError, ValueError) as write_error:
                cleanup_errors.append(
                    {"operation": "persist first trigger", **error_record(write_error)}
                )

    def snap(child):
        sample = snapshot(group if family else None, os.getpid(), child, known)
        known.update({r[0]: (r[2], r[4]) for r in sample["members"]})
        if sample["direct_child"] is not None:
            child_identity.update(sample["direct_child"])
        return sample

    def signal_direct_child():
        attempt = dict(
            pid=process.pid,
            target="direct-child",
            signal=int(signal.SIGKILL),
            monotonic=time.monotonic(),
            issuer_pid=os.getpid(),
        )
        # Never call Popen.kill()/poll(): on POSIX either can consume our child's wait status.
        try:
            os.kill(process.pid, signal.SIGKILL)
            attempt["outcome"] = "sent"
        except ProcessLookupError as exc:
            attempt.update(outcome="already-exited", **error_record(exc))
        except OSError as exc:
            attempt.update(
                outcome="denied" if isinstance(exc, PermissionError) else "error",
                **error_record(exc),
            )
            cleanup_errors.append(attempt.copy())
        attempts.append(attempt)

    def retain_sample(sample):
        nonlocal sampled_bytes
        sampled_bytes += len(canonical(sample)) + 1
        if sampled_bytes > 16 * 1024**2 - 1:
            trigger("RSS output exceeds 16 MiB")
        else:
            samples.append(sample)

    def witness_cleanup(sample):
        nonlocal indirect_cleanup_unconfirmed
        # A ps snapshot can establish presence, never wait ownership or a signal-safe PID.
        if any(row[0] != process.pid for row in sample["members"]):
            indirect_cleanup_unconfirmed = True
            retain_sample({**sample, "phase": "indirect cleanup evidence"})

    def stop_child():
        nonlocal stopped_child, group_check
        if stopped_child or status is not None or wait_lost:
            return
        stopped_child = True
        if on_stop_group_check is not None:
            # Public-only restricted actor. Its result is never the supervisor's wait status.
            try:
                group_check = on_stop_group_check(group)
            except Exception as exc:
                group_check = error_record(exc)
                cleanup_errors.append({"operation": "public group check", **group_check})
        try:
            witness_cleanup(snap(process.pid))
        except (OSError, ValueError) as exc:
            cleanup_errors.append({"operation": "sample before cleanup", **error_record(exc)})
        # We haven't reaped this direct child, so its PID cannot refer to another process.
        signal_direct_child()

    def reap():
        nonlocal status, usage, reaped_at, wait_lost
        if status is None and not wait_lost:
            try:
                pid, raw, measured = os.wait4(process.pid, os.WNOHANG)
            except ChildProcessError:
                wait_lost = True
                raise
            if pid:
                reaped_at = time.monotonic()
                status, usage = raw, measured
                process.returncode = os.waitstatus_to_exitcode(raw)

    def collect_sample():
        sample = snap(process.pid)
        retain_sample(sample)
        members = sample["members"]
        if len(members) > max_members:
            trigger("unregistered concurrent process count")
        if sum(r[3] for r in members) + sample["observer_rss"] + sample["sampler_rss"] > LIMIT:
            trigger("group RSS exceeds 4 GiB")

    try:
        child_identity["sid"] = os.getsid(process.pid)
        child_identity["pgid"] = os.getpgid(process.pid)
        require(child_identity["pgid"] == group, "child process group identity differs")
        with selectors.DefaultSelector() as selector:
            for name, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ, name)
            last_sample = start - 1
            while status is None or selector.get_map():
                for key, _ in selector.select(0.025):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if not chunk:
                        end_of_stream.add(key.data)
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                        continue
                    dest = state[key.data]
                    dest["hash"].update(chunk)
                    dest["bytes"] += len(chunk)
                    dest["prefix"].extend(chunk[: OUTPUT_CAP - len(dest["prefix"])])
                    if dest["bytes"] > OUTPUT_CAP:
                        trigger(key.data + " exceeded 4 MiB")
                now = time.monotonic()
                if now - last_sample >= 0.5 and status is None:
                    try:
                        collect_sample()
                    except (OSError, ValueError) as exc:
                        trigger(f"RSS sampler failed: {exc}", exc)
                    last_sample = now
                if now >= deadline:
                    trigger("role deadline")
                if first is not None:
                    stop_child()
                reap()
                if reaped_at is not None and now - reaped_at >= 1.0 and selector.get_map():
                    trigger("open output pipe after native parent exit")
                    witness_cleanup(snap(None))
                if first is not None and now - first["monotonic"] >= 3.0:
                    break
    except Exception as exc:
        if first is None:
            trigger("native observer failed", exc)
        else:
            cleanup_errors.append({"operation": "observe stopped child", **error_record(exc)})
    finally:
        if status is None:
            trigger("missing native terminal status")
            stop_child()
            # No signal escalation or blocking wait if the original authority was denied.
            until = min(time.monotonic() + 2.0, first["monotonic"] + 3.0)
            try:
                while not wait_lost:
                    reap()
                    if status is not None or time.monotonic() >= until:
                        break
                    time.sleep(0.025)
            except ChildProcessError as exc:
                cleanup_errors.append({"operation": "wait4 direct child", **error_record(exc)})
        for stream in (process.stdout, process.stderr):
            if not stream.closed:
                stream.close()

    complete = end_of_stream == {"stdout", "stderr"}
    if not complete:
        trigger("missing output EOF")
    if not samples:
        trigger("missing concurrent role sample")
    try:
        until = time.monotonic() + 2.0
        while True:
            final = snap(process.pid if status is None and not wait_lost else None)
            if not final["members"]:
                tree_closed = status is not None and not indirect_cleanup_unconfirmed
                break
            trigger("observed descendant survived its owning role")
            witness_cleanup(final)
            if time.monotonic() >= until:
                break
            time.sleep(0.025)
    except (OSError, ValueError) as exc:
        trigger("terminal process inventory unavailable", exc)
        cleanup_errors.append({"operation": "terminal inventory", **error_record(exc)})

    streams = {}
    for name, dest in state.items():
        raw = bytes(dest["prefix"])
        try:
            write_new(directory / name, raw)
        except (OSError, ValueError) as exc:
            trigger(f"cannot persist {name}", exc)
            cleanup_errors.append({"operation": f"persist {name}", **error_record(exc)})
        streams[name] = dict(
            bytes=dest["bytes"],
            sha256=dest["hash"].hexdigest(),
            retained=len(raw),
            retained_sha256=digest(raw),
            eof=name in end_of_stream,
        )
    try:
        put(directory / "samples.json", samples)
    except (OSError, ValueError) as exc:
        trigger("cannot persist samples", exc)
        cleanup_errors.append({"operation": "persist samples", **error_record(exc)})
    envelope = None
    if usage is not None and samples:
        envelope = max(
            max(
                s["observer_rss"] + s["sampler_rss"] + sum(x[3] for x in s["members"])
                for s in samples
            ),
            self_rss() + usage.ru_maxrss + max(s["sampler_rss"] for s in samples),
        )
        if envelope > LIMIT:
            trigger("RSS exceeds 4 GiB")
    result = dict(
        **dispatch,
        pid=process.pid,
        pgid=group,
        child_identity=child_identity,
        wait_status=status,
        exit=None if status is None else os.waitstatus_to_exitcode(status),
        native_wait4_rss=usage.ru_maxrss if usage else None,
        wait4_return_monotonic_seconds=reaped_at,
        user_seconds=usage.ru_utime if usage else None,
        system_seconds=usage.ru_stime if usage else None,
        end=time.monotonic(),
        epoch_end=time.time(),
        peak_rss_bytes=envelope,
        observer_rss=self_rss(),
        samples=len(samples),
        observed_tree_closed=tree_closed,
        indirect_cleanup_unconfirmed=indirect_cleanup_unconfirmed,
        complete_output=complete,
        cleanup_signals=attempts,
        termination_attempts=attempts,
        cleanup_errors=cleanup_errors,
        final_tree_sample=final,
        samples_sha256=digest(canonical(samples)),
        streams=streams,
        first_trigger=first,
        group_check=group_check,
        interruption=first["reason"] if first else None,
    )
    try:
        put(directory / "exit.json", result)
    except (OSError, ValueError) as exc:
        raise RuntimeError(
            f"native receipt write failed: {exc}; first={first!r}; "
            f"wait={status!r}; evidence directory={directory}"
        ) from exc
    return result


def audit_observation(directory, *, allowed=(0,)):
    record = packet(directory / "exit.json")
    launch = packet(directory / "dispatch.json")
    samples = packet(directory / "samples.json")
    require(
        record["exit"] in allowed
        and record["exit"] == os.waitstatus_to_exitcode(record["wait_status"])
        and record["interruption"] is None
        and record["first_trigger"] is None
        and record["group_check"] is None
        and record["cleanup_errors"] == []
        and record["termination_attempts"] == []
        and record["supervisor"]["pid"]
        == record["observer_pid"]
        == record["child_identity"]["ppid"]
        and record["child_identity"]["pid"] == record["pid"]
        and record["observed_tree_closed"] is True
        and record["complete_output"] is True
        and record["cleanup_signals"] == []
        and not record["final_tree_sample"]["members"]
        and record["start"] <= record["wait4_return_monotonic_seconds"] <= record["end"]
        and 0 < record["native_wait4_rss"] <= record["peak_rss_bytes"] <= LIMIT
        and len(samples) == record["samples"] > 0
        and digest(canonical(samples)) == record["samples_sha256"]
        and all(launch[k] == record[k] for k in launch),
        "invalid native terminal evidence",
    )
    for s in samples:
        require(
            s["sampler_wait_status"] == 0
            and 0
            < s["sampler_rss"] + s["observer_rss"] + sum(x[3] for x in s["members"])
            <= record["peak_rss_bytes"]
            and record["start"] <= s["mono"] <= record["end"],
            "invalid concurrent role sample",
        )
    for name, facts in record["streams"].items():
        data = read(directory / name)
        require(
            len(data) == facts["bytes"] == facts["retained"]
            and digest(data) == facts["sha256"] == facts["retained_sha256"],
            "incomplete captured stream",
        )
    return record
