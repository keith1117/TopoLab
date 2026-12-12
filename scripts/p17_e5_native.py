"""E5 Darwin process observation. The E3 observer remains frozen for E3 evidence."""

import ctypes
import errno
import fcntl
import hashlib
import json
import os
import resource
import select
import selectors
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from functools import cache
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


def error_record(exc):
    return {
        "error_type": type(exc).__name__,
        "error": str(exc),
        "errno": getattr(exc, "errno", None),
    }


# Offsets and selectors are checked against the target SDK in darwin_abi.c.
_BACKEND = "darwin.libproc.taskallinfo.v1"
_CONTROL = "TOPOLAB_E5_CANCEL"
_GROUP, _CHILDREN = 2, 6
_TASK, _BSD = 2, 3
_BSD_INFO = struct.Struct("=12I48x6IQQ")
_TASK_BYTES = 232
_MAX_PIDS = 512
_SAMPLE_CAP = 16 * 1024**2
_GRACE = 8.0
_STOP_BOUND = 12.0
# The sole terminal transition is bounded by one normal output poll, never a new role.
_EXIT_WINDOW = 0.0125
_PROC_FILTER = -5
_NOTE_EXIT = 1 << 31
_EVENT_ERROR = 0x4000


class _ExitWatch:
    """An early one-shot NOTE_EXIT registration independent of the later libproc lookup."""

    def __init__(self, pid):
        self.pid = pid
        self.queue = None

    def __enter__(self):
        self.queue = select.kqueue()
        try:
            request = select.kevent(
                self.pid,
                filter=select.KQ_FILTER_PROC,
                flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                fflags=select.KQ_NOTE_EXIT,
            )
            self.queue.control([request], 0, 0)
        except BaseException:
            self.queue.close()
            raise
        return self

    def __exit__(self, *_):
        self.queue.close()

    def event(self, timeout):
        seen = self.queue.control(None, 1, max(0.0, timeout))
        if not seen:
            return None
        item = seen[0]
        result = dict(
            pid=item.ident,
            filter=item.filter,
            flags=item.flags,
            fflags=item.fflags,
            data=item.data,
            monotonic=time.monotonic(),
        )
        _verify_event(result, self.pid)
        return result


def _verify_event(event, pid):
    require(
        event is not None
        and event["pid"] == pid
        and event["filter"] == _PROC_FILTER
        and not event["flags"] & _EVENT_ERROR
        and event["fflags"] & _NOTE_EXIT,
        "missing or unrelated kernel NOTE_EXIT",
    )


@cache
def _libproc():
    require(sys.platform == "darwin" and _BSD_INFO.size == 136, "Darwin libproc required")
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    lib.proc_listpids.argtypes = (ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_int)
    lib.proc_pidinfo.argtypes = (
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint64,
        ctypes.c_void_p,
        ctypes.c_int,
    )
    lib.proc_listpids.restype = lib.proc_pidinfo.restype = ctypes.c_int
    return lib


def _list(selector, number):
    """Do not accept a truncated process list, denied read, or ambiguous partial result."""
    require(selector in (_GROUP, _CHILDREN) and number > 0, "unsafe process inventory selector")
    result = (ctypes.c_int32 * _MAX_PIDS)()
    lib = _libproc()
    ctypes.set_errno(0)
    n = lib.proc_listpids(selector, number, result, ctypes.sizeof(result))
    err = ctypes.get_errno()
    if n <= 0:
        if err == errno.ESRCH or (n == 0 and err == 0):
            return []
        raise OSError(err, f"proc_listpids failed for {selector}/{number}")
    require(n % 4 == 0 and n < ctypes.sizeof(result), "invalid/full libproc PID buffer")
    pids = list(result[: n // 4])
    require(all(p > 0 for p in pids) and len(set(pids)) == len(pids), "invalid PID list")
    return pids


def _process(pid):
    """Return a single kernel packet for identity and RSS. A zombie may have lost its task."""
    require(pid > 0, "invalid process identity")
    buf = ctypes.create_string_buffer(_TASK_BYTES)
    lib = _libproc()
    ctypes.set_errno(0)
    n = lib.proc_pidinfo(pid, _TASK, 0, buf, _TASK_BYTES)
    task_err = ctypes.get_errno()
    details = dict(task_size=n, task_errno=task_err, bsd_size=None, bsd_errno=None, status=None)
    if n == _TASK_BYTES:
        rss = struct.unpack_from("=Q", buf, 144)[0]
    else:
        require(n <= 0, "partial taskallinfo")
        ctypes.set_errno(0)
        size = lib.proc_pidinfo(pid, _BSD, 0, buf, _BSD_INFO.size)
        err = ctypes.get_errno()
        details.update(bsd_size=size, bsd_errno=err)
        if size <= 0 and err == task_err == errno.ESRCH:
            return None, 0, "esrch", details
        if task_err not in (0, errno.ESRCH):
            raise OSError(task_err, f"taskallinfo failed for pid {pid}")
        if size != _BSD_INFO.size:
            raise OSError(err or task_err, f"cannot read pid {pid} task or bsd identity")
        if _BSD_INFO.unpack_from(buf)[1] != 5:
            raise OSError(task_err, f"cannot read pid {pid} live task")
        rss = 0
    fields = _BSD_INFO.unpack_from(buf)
    require(fields[3] == pid and fields[18] > 0 and fields[19] < 1000000, "invalid libproc PID")
    identity = dict(
        pid=pid,
        ppid=fields[4],
        pgid=fields[13],
        uid=fields[7],
        euid=fields[5],
        gid=fields[8],
        egid=fields[6],
        birth=f"{fields[18]}.{fields[19]:06d}",
    )
    details["status"] = fields[1]
    return identity, rss, "zombie" if fields[1] == 5 else None, details


def _marker(pid, kind, facts, birth):
    return dict(pid=pid, kind=kind, birth=birth, **facts)


def _verify_marker(marker, pid, birth):
    require(
        marker["pid"] == pid
        and bool(birth)
        and marker["birth"] == birth
        and (
            marker["kind"] == "esrch"
            and marker["task_errno"] == marker["bsd_errno"] == errno.ESRCH
            and marker["task_size"] <= 0
            and marker["bsd_size"] <= 0
            and marker["status"] is None
            or marker["kind"] == "zombie"
            and marker["status"] == 5
            and (
                marker["task_size"] == _TASK_BYTES
                and marker["task_errno"] == 0
                and marker["bsd_size"] is marker["bsd_errno"] is None
                or marker["task_size"] <= 0
                and marker["task_errno"] in (0, errno.ESRCH)
                and marker["bsd_size"] == _BSD_INFO.size
                and marker["bsd_errno"] == 0
            )
        ),
        "unverified libproc terminal identity",
    )


def snapshot(pgid, controller, child, known):
    """Private group, direct child, known identities and recursive child lists across groups."""
    began = time.monotonic()
    group = set(_list(_GROUP, pgid)) if pgid is not None else set()
    pending = [(pid, None) for pid in group.union(known)]
    if child is not None:
        pending.append((child, controller))
    identities, entries, visited = {}, [], set()
    evidence = {}
    indirect = []
    while pending:
        pid, parent = pending.pop()
        if pid in visited:
            continue
        require(pid != controller and len(visited) < _MAX_PIDS, "invalid process tree")
        ident, rss, terminal, facts = _process(pid)
        if terminal and child is not None:
            birth = ident["birth"] if ident else known.get(pid, (None, None))[1]
            marker = _marker(pid, terminal, facts, birth)
            if pid == child:
                evidence["terminal"] = marker
            elif terminal == "esrch":
                # A parent observer cannot wait for the producer's child. Preserve its
                # disappearance so the producer's original wait4 must be joined in audit_family.
                indirect.append(marker)
        if ident is None:
            visited.add(pid)
            continue
        same_birth = known.get(pid) == (ident["pgid"], ident["birth"])
        if pid != child and pid in known and not same_birth:
            require(
                pid not in group and parent is None and known[pid][1] != ident["birth"],
                "registered descendant identity changed",
            )
        if pid == child:
            require(ident["ppid"] == controller, "direct process parent differs")
            require(pgid is None or ident["pgid"] == pgid, "private process group differs")
            require(pid not in known or same_birth, "unreaped direct child changed identity")
        elif parent is not None and ident["ppid"] != parent and not same_birth:
            # Parentage can change as a child is exiting. Never silently discard a live row.
            require(pid in group and ident["pgid"] == pgid, "unresolved descendant reparenting")
        elif parent is None and not same_birth:
            if pid not in group:
                continue  # a known pid has been reused with a different birth stamp
            require(ident["pgid"] == pgid, "group membership changed during inventory")
        identities[pid] = ident
        visited.add(pid)
        entries.append([pid, ident["ppid"], ident["pgid"], rss, ident["birth"]])
        pending.extend((p, pid) for p in _list(_CHILDREN, pid))
    if indirect:
        evidence["indirect_exits"] = sorted(indirect, key=lambda m: m["pid"])
    return dict(
        **evidence,
        began=began,
        mono=time.monotonic(),
        backend=_BACKEND,
        direct_child=identities.get(child),
        sampler_pid=None,
        sampler_wait_status=None,
        sampler_rss=0,  # libproc runs in the observer, already included in observer_rss
        observer_rss=self_rss(),
        members=sorted(entries),
    )


def _control():
    desc = os.environ.get(_CONTROL)
    if desc is None:
        return None
    fd, guard = map(int, desc.split(","))
    require(
        fd > 2
        and guard > 2
        and fd != guard
        and stat.S_ISFIFO(os.fstat(fd).st_mode)
        and stat.S_ISREG(os.fstat(guard).st_mode)
        and os.fstat(guard).st_nlink == 0,
        "invalid parent cancellation descriptors",
    )
    return fd, guard


def _cancelled(channel):
    return channel is not None and bool(select.select([channel[0]], [], [], 0)[0])


def check_cancel():
    """A cooperative producer must call this at each checkpoint, including before dispatch."""
    if _cancelled(_control()):
        raise InterruptedError("E5 owner cancelled producer")


@contextmanager
def _hold(channel):
    """Bracket nested Popen through durable receipt with a process-owned POSIX record lock."""
    if channel is None:
        yield
        return
    fd = channel[1]
    fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        check_cancel()
        yield
    finally:
        fcntl.lockf(fd, fcntl.LOCK_UN)


class _StopChannel:
    def __init__(self, directory):
        self.guard = tempfile.TemporaryFile(dir=directory)
        try:
            self.reader, self.writer = os.pipe()
        except BaseException:
            self.guard.close()
            raise
        self.sent = None

    def request(self):
        if self.writer is not None:
            requested = time.monotonic()
            os.close(self.writer)
            self.writer = None
            self.sent = requested

    def idle(self):
        try:
            fcntl.lockf(self.guard.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN):
                return False
            raise
        # Keep the lock until the observer returns. No later launch can race the stop.
        return True

    def close(self):
        if self.writer is not None:
            os.close(self.writer)
        os.close(self.reader)
        self.guard.close()


def observe(
    argv,
    *,
    cwd,
    env,
    directory,
    deadline,
    family,
    max_members,
    on_stop_group_check=None,
    cooperative=False,
):
    require(not cooperative or family, "cooperative supervision requires a separate group")
    inherited = _control()
    require(not (cooperative and inherited), "only two levels of supervised roles are allowed")
    with _hold(inherited):
        env = dict(env)
        env.pop(_CONTROL, None)  # never leak the cancellation channel to an isolated worker
        control = _StopChannel(directory) if cooperative else None
        try:
            return _observe(
                argv,
                cwd=cwd,
                env=env,
                directory=directory,
                deadline=deadline,
                family=family,
                max_members=max_members,
                on_stop_group_check=on_stop_group_check,
                control=control,
                inherited=inherited,
            )
        finally:
            if control:
                control.close()


def _observe(
    argv,
    *,
    cwd,
    env,
    directory,
    deadline,
    family,
    max_members,
    on_stop_group_check,
    control,
    inherited,
):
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
    cadence = 0.125 if deadline - start <= 2400 else 0.5
    require(start < deadline and max_members > 0, "no time or memory admission for role")
    dispatch = dict(
        observer_schema="topolab.p17.e5-native.v2",
        sampler_backend=_BACKEND,
        sample_period_seconds=cadence,
        max_members=max_members,
        deadline=deadline,
        cooperative=control is not None,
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
    passed = ()
    if control:
        passed = (control.reader, control.guard.fileno())
        env[_CONTROL] = f"{passed[0]},{passed[1]}"
    try:
        process = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            env=env,
            start_new_session=family,
            pass_fds=passed,
        )
    except Exception as exc:
        put(directory / "launch-error.json", dict(**error_record(exc), monotonic=time.monotonic()))
        raise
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
    boundary = None
    last_live_index = None
    retired = set()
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
            if control is not None:
                try:
                    control.request()
                except OSError as cancel_error:
                    cleanup_errors.append(
                        {"operation": "cancel producer", **error_record(cancel_error)}
                    )
            # If cleanup itself raises, a reader can already recover the measured first cause.
            try:
                put(directory / "first-trigger.json", first)
            except (OSError, ValueError) as write_error:
                cleanup_errors.append(
                    {"operation": "persist first trigger", **error_record(write_error)}
                )

    def snap(child):
        sample = snapshot(group if family else None, os.getpid(), child, known)
        known.clear()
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
        if sampled_bytes > _SAMPLE_CAP - 1:
            trigger("RSS output exceeds 16 MiB")
        else:
            samples.append(sample)

    def witness_cleanup(sample):
        nonlocal indirect_cleanup_unconfirmed
        # Presence does not grant signal or wait ownership of an indirect PID.
        if any(row[0] != process.pid for row in sample["members"]):
            indirect_cleanup_unconfirmed = True
            retain_sample({**sample, "phase": "indirect cleanup evidence"})

    def stop_child():
        nonlocal stopped_child, group_check
        if stopped_child or status is not None or wait_lost:
            return
        if control:
            if control.sent is None or time.monotonic() < control.sent + _GRACE:
                return
            try:
                if not control.idle():
                    return
                last = snap(process.pid)
                retain_sample(last)
                if any(r[0] != process.pid for r in last["members"]):
                    return
            except (OSError, ValueError) as exc:
                cleanup_errors.append({"operation": "confirm producer idle", **error_record(exc)})
                return
        stopped_child = True
        if on_stop_group_check is not None:
            # Public-only restricted actor. Its result is never the supervisor's wait status.
            try:
                group_check = on_stop_group_check(group)
            except Exception as exc:
                group_check = error_record(exc)
                cleanup_errors.append({"operation": "public group check", **group_check})
        if not control:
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
            observed = time.monotonic()
            if pid:
                if pid != process.pid:
                    wait_lost = True
                    raise ChildProcessError("wait4 returned an unrelated PID")
                reaped_at = observed
                status, usage = raw, measured
                process.returncode = os.waitstatus_to_exitcode(raw)
            return [observed, pid, raw]

    def terminal_window(sample, before, watch):
        nonlocal boundary
        if first is not None:
            return
        pid = process.pid
        birth = child_identity["birth"]
        marker = sample["terminal"]
        boundary = dict(
            marker=marker,
            sample_index=len(samples) - 1,
            last_live_index=last_live_index,
            before=before,
            event=None,
            polls=[],
            probes=[],
        )
        require(
            last_live_index is not None
            and last_live_index == len(samples) - 2
            and before is not None
            and before[1] == 0
            and all(row[0] == pid for row in sample["members"])
            and sample["mono"] - samples[last_live_index]["mono"] <= cadence + 2.0,
            "terminal transition lacks an immediately preceding live identity",
        )
        _verify_marker(marker, pid, birth)
        until = min(sample["mono"] + _EXIT_WINDOW, deadline)
        require(not _cancelled(inherited), "owner cancellation at terminal boundary")
        # Never retest a recycled PID. Each repeated PID lookup follows a pending
        # WNOHANG for the still-held child, and must again show ESRCH or the same zombie.
        while status is None:
            require(time.monotonic() < until, "terminal wait4 window exhausted")
            require(not _cancelled(inherited), "owner cancellation during terminal wait")
            if boundary["event"] is None:
                boundary["event"] = watch.event(0)
            poll = reap()
            boundary["polls"].append(poll)
            if status is not None:
                break
            identity, rss, kind, facts = _process(pid)
            probe = _marker(pid, kind, facts, identity["birth"] if identity else birth)
            boundary["probes"].append(
                dict(
                    mono=time.monotonic(),
                    marker=probe,
                    identity=identity,
                    rss=rss,
                )
            )
            _verify_marker(probe, pid, birth)
            require(
                identity is None
                or identity == {k: v for k, v in child_identity.items() if k != "sid"},
                "terminal identity differs on retry",
            )
            require(rss + self_rss() <= LIMIT, "terminal retry exceeds 4 GiB")
            if boundary["event"] is None:
                boundary["event"] = watch.event(min(0.00025, until - time.monotonic()))
            else:
                time.sleep(0.00025)
        # A previously armed one-shot event may become ready between the last
        # nonblocking poll and wait4. Never look up the PID again after reaping.
        if boundary["event"] is None:
            boundary["event"] = watch.event(0)
        _verify_event(boundary["event"], pid)
        require(
            status == 0
            and max(reaped_at, boundary["event"]["monotonic"]) <= until
            and not _cancelled(inherited),
            "terminal window requires timely uncancelled natural exit zero",
        )

    def collect_sample(before, watch):
        nonlocal last_live_index
        sample = snap(process.pid)
        retain_sample(sample)
        members = sample["members"]
        if sample["mono"] - sample["began"] > 2.0:
            trigger("RSS sample exceeded 2 s")
        if len(members) > max_members:
            trigger("unregistered concurrent process count")
        if sum(r[3] for r in members) + sample["observer_rss"] + sample["sampler_rss"] > LIMIT:
            trigger("group RSS exceeds 4 GiB")
        if any(row[0] in retired for row in members):
            trigger("previously absent descendant reappeared")
        for marker in sample.get("indirect_exits", []):
            _verify_marker(marker, marker["pid"], marker["birth"])
            retired.add(marker["pid"])
        if "terminal" in sample:
            terminal_window(sample, before, watch)
        elif sample["direct_child"] is None:
            trigger("direct child unavailable to libproc")
        elif any(r[0] == process.pid and r[3] > 0 for r in members):
            last_live_index = len(samples) - 1

    try:
        child_identity["sid"] = os.getsid(process.pid)
        child_identity["pgid"] = os.getpgid(process.pid)
        require(child_identity["pgid"] == group, "child process group identity differs")
        with selectors.DefaultSelector() as selector, _ExitWatch(process.pid) as watch:
            for name, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ, name)
            last_sample = start - 1
            while status is None or selector.get_map():
                if _cancelled(inherited):
                    trigger("producer cancellation from owner")
                now = time.monotonic()
                if now - last_sample >= cadence and status is None:
                    try:
                        # First obtain the exact held-child status when it is already available.
                        # Always get the initial identity before allowing a successful wait.
                        before = reap() if last_live_index is not None else None
                        if status is None:
                            collect_sample(before, watch)
                    except (OSError, ValueError) as exc:
                        trigger(f"RSS sampler failed: {exc}", exc)
                        if first and first["reason"] != f"RSS sampler failed: {exc}":
                            cleanup_errors.append({"operation": "resample", **error_record(exc)})
                    last_sample = now
                if time.monotonic() >= deadline:
                    trigger("role deadline")
                if first is not None:
                    stop_child()
                for key, _ in selector.select(0.0125):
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
                reap()
                if reaped_at is not None and now - reaped_at >= 1.0 and selector.get_map():
                    trigger("open output pipe after native parent exit")
                    witness_cleanup(snap(None))
                bound = _STOP_BOUND if control else 3.0
                if first is not None and now - first["monotonic"] >= bound:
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
            until = first["monotonic"] + (_STOP_BOUND if control else 3.0)
            try:
                while not wait_lost:
                    reap()
                    if status is not None or time.monotonic() >= until:
                        break
                    stop_child()
                    time.sleep(0.025)
            except ChildProcessError as exc:
                cleanup_errors.append({"operation": "wait4 direct child", **error_record(exc)})
        for stream in (process.stdout, process.stderr):
            if not stream.closed:
                stream.close()

    complete = end_of_stream == {"stdout", "stderr"}
    if not complete:
        trigger("missing output EOF")
    if not samples or child_identity["birth"] is None:
        trigger("missing concurrent role sample")
    try:
        until = time.monotonic() + 2.0
        while True:
            final = snap(process.pid if status is None and not wait_lost else None)
            if final["mono"] - final["began"] > 2.0:
                trigger("terminal RSS sample exceeded 2 s")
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
    if time.monotonic() >= deadline:
        trigger("role deadline")
    observer_peak = self_rss()
    envelope = None
    if usage is not None and samples:
        # Take the larger of sampled tree and direct wait4, then add the full observer peak.
        envelope = observer_peak + max(
            usage.ru_maxrss,
            max(sum(r[3] for r in s["members"]) for s in samples),
            max((p["rss"] for p in boundary["probes"]), default=0) if boundary else 0,
        )
        if envelope > LIMIT:
            trigger("RSS exceeds 4 GiB")
    if not tree_closed:
        trigger("unsettled native process tail")
        try:
            put(
                directory / "tail-open.json",
                dict(
                    mono=time.monotonic(),
                    direct_pid=process.pid,
                    pgid=group,
                    wait_status=status,
                    final_tree_sample=final,
                    action="hold next reservation pending reconciliation",
                ),
            )
        except (OSError, ValueError) as exc:
            cleanup_errors.append({"operation": "record open tail", **error_record(exc)})
    result = dict(
        **dispatch,
        exit_boundary=boundary,
        cancel_requested_at=control.sent if control else None,
        tail_open=not tree_closed,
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
        observer_rss=observer_peak,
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


def scan_after_stop(directory):
    """A later tree census can settle a fee tail. It can never replace an original wait4."""
    result = packet(directory / "exit.json")
    history = packet(directory / "samples.json") + [result["final_tree_sample"]]
    known = {r[0]: (r[2], r[4]) for s in history if s for r in s["members"]}
    ident = result["child_identity"]
    require(ident["birth"] is not None or result["start_new_session"], "no safe tail identity")
    sample = snapshot(
        result["pgid"] if result["start_new_session"] else None, os.getpid(), None, known
    )
    require(sample["mono"] - sample["began"] <= 2.0, "late tail inventory timed out")
    return sample


def _verify_sample(s, start, end, max_members):
    require(
        s["backend"] == _BACKEND
        and s["sampler_pid"] is None
        and s["sampler_wait_status"] is None
        and s["sampler_rss"] == 0
        and type(s["observer_rss"]) is int
        and s["observer_rss"] > 0
        and start <= s["began"] <= s["mono"] <= end
        and s["mono"] - s["began"] <= 2
        and len(s["members"]) <= max_members
        and len({r[0] for r in s["members"]}) == len(s["members"]),
        "invalid in-observer sample, timer or process count",
    )
    for row in s["members"]:
        require(
            len(row) == 5
            and all(type(v) is int and v >= 0 for v in row[:4])
            and row[0] > 0
            and row[2] > 0
            and isinstance(row[4], str)
            and row[4]
            and row[3] <= LIMIT,
            "invalid native process record",
        )


def _audit_boundary(record, samples):
    boundary = record["exit_boundary"]
    indexes = [idx for idx, s in enumerate(samples) if "terminal" in s]
    if boundary is None:
        require(not indexes, "unclaimed terminal transition")
        return 0
    child = record["child_identity"]
    pid, birth = child["pid"], child["birth"]
    require(len(samples) >= 2 and indexes == [len(samples) - 1], "unexpected terminal positions")
    marker = samples[-1]["terminal"]
    _verify_marker(marker, pid, birth)
    before = boundary["before"]
    event = boundary["event"]
    _verify_event(event, pid)
    until = min(record["deadline"], samples[-1]["mono"] + _EXIT_WINDOW)
    require(
        record["wait_status"] == record["exit"] == 0
        and record["end"] <= record["deadline"]
        and record["first_trigger"] is None
        and record["interruption"] is None
        and record["cancel_requested_at"] is None
        and not record["cleanup_signals"]
        and boundary["marker"] == marker
        and boundary["sample_index"] == len(samples) - 1
        and boundary["last_live_index"] == len(samples) - 2
        and any(r[0] == pid and r[3] > 0 for r in samples[-2]["members"])
        and all(row[0] == pid for row in samples[-1]["members"])
        and (samples[-1]["direct_child"] is None) == (marker["kind"] == "esrch")
        and samples[-1]["mono"] - samples[-2]["mono"] <= record["sample_period_seconds"] + 2
        and len(before) == 3
        and before[1] == 0
        and samples[-2]["mono"] <= before[0] <= samples[-1]["began"]
        and samples[-1]["mono"] <= event["monotonic"] <= until
        and event["monotonic"] <= record["final_tree_sample"]["began"],
        "invalid held-child terminal transition or cancellation",
    )
    polls, probes = boundary["polls"], boundary["probes"]
    require(
        polls
        and len(probes) == len(polls) - 1
        and polls[-1] == [record["wait4_return_monotonic_seconds"], pid, 0],
        "missing terminal wait4 chain",
    )
    stamp = samples[-1]["mono"]
    maximum = 0
    for poll, probe in zip(polls[:-1], probes, strict=True):
        _verify_marker(probe["marker"], pid, birth)
        ident = probe["identity"]
        require(
            len(poll) == 3
            and poll[1] == 0
            and stamp <= poll[0] <= probe["mono"] <= until
            and (ident is None) == (probe["marker"]["kind"] == "esrch")
            and (ident is None or ident == {k: v for k, v in child.items() if k != "sid"})
            and type(probe["rss"]) is int
            and 0 <= probe["rss"] <= LIMIT,
            "invalid pending terminal probe",
        )
        stamp = probe["mono"]
        maximum = max(maximum, probe["rss"])
    require(stamp <= polls[-1][0] <= until, "terminal window expired")
    return maximum


def audit_terminal(directory):
    """Read back complete identity, observation and output, even for a controlled stop."""
    record = packet(directory / "exit.json")
    dispatch = packet(directory / "dispatch.json")
    samples = packet(directory / "samples.json")
    ident = record["child_identity"]
    owner = record["supervisor"]
    start, end = record["start"], record["end"]
    waited = record["wait4_return_monotonic_seconds"]
    require(
        dispatch["observer_schema"] == "topolab.p17.e5-native.v2"
        and dispatch["sampler_backend"] == _BACKEND
        and all(record[k] == v for k, v in dispatch.items())
        and owner["pid"] == record["observer_pid"] == ident["ppid"]
        and record["pid"] == ident["pid"]
        and ident["birth"] is not None
        and record["pgid"]
        == ident["pgid"]
        == (record["pid"] if record["start_new_session"] else owner["pgid"])
        and ident["sid"] == (record["pid"] if record["start_new_session"] else owner["sid"])
        and all(ident[k] == owner[k] for k in ("uid", "gid", "euid", "egid"))
        and record["wait_status"] is not None
        and record["exit"] == os.waitstatus_to_exitcode(record["wait_status"])
        and record["observed_tree_closed"] is True
        and record["tail_open"] is False
        and record["indirect_cleanup_unconfirmed"] is False
        and record["complete_output"] is True
        and record["cleanup_errors"] == []
        and record["termination_attempts"] == record["cleanup_signals"]
        and start <= waited <= end
        and 0 < record["native_wait4_rss"] <= record["peak_rss_bytes"] <= LIMIT
        and len(samples) == record["samples"] > 0
        and len(canonical(samples)) <= _SAMPLE_CAP
        and digest(canonical(samples)) == record["samples_sha256"],
        "invalid native terminal evidence",
    )
    retry_peak = _audit_boundary(record, samples)
    previous = start
    seen = False
    members_seen = {}
    retired = set()
    for sample in samples:
        _verify_sample(sample, previous, end, record["max_members"])
        previous = sample["mono"]
        require(sample["observer_rss"] <= record["observer_rss"], "observer peak differs")
        direct = sample["direct_child"]
        match = [r for r in sample["members"] if r[0] == record["pid"]]
        for r in sample["members"]:
            require(r[0] not in retired, "absent descendant reappeared")
            key = r[2], r[4]
            require(
                r[0] not in members_seen or members_seen[r[0]] == key, "sample identity changed"
            )
            members_seen[r[0]] = key
        for lost in sample.get("indirect_exits", []):
            other = lost["pid"]
            require(
                other != record["pid"]
                and other in members_seen
                and other not in retired
                and all(r[0] != other for r in sample["members"])
                and lost["kind"] == "esrch",
                "unknown or repeated indirect disappearance",
            )
            _verify_marker(lost, other, members_seen[other][1])
            retired.add(other)
        if direct is None:
            require(not match and "terminal" in sample, "direct child record absent")
        else:
            seen = True
            require(
                len(match) == 1
                and match[0][1] == ident["ppid"]
                and match[0][2] == ident["pgid"]
                and match[0][4] == ident["birth"]
                and {k: v for k, v in ident.items() if k != "sid"} == direct,
                "inconsistent sampled child identity",
            )
    final = record["final_tree_sample"]
    _verify_sample(final, max(previous, waited), end, 0)
    envelope = record["observer_rss"] + max(
        record["native_wait4_rss"],
        max(sum(r[3] for r in s["members"]) for s in samples),
        retry_peak,
    )
    require(
        seen
        and final["direct_child"] is None
        and "terminal" not in final
        and "indirect_exits" not in final
        and envelope == record["peak_rss_bytes"]
        and record["sample_period_seconds"]
        == (0.125 if record["deadline"] - start <= 2400 else 0.5),
        "missing live identity, empty final inventory or peak evidence",
    )
    require(set(record["streams"]) == {"stdout", "stderr"}, "missing output records")
    for name, facts in record["streams"].items():
        data = read(directory / name)
        require(
            facts["eof"] is True
            and len(data) == facts["bytes"] == facts["retained"]
            and digest(data) == facts["sha256"] == facts["retained_sha256"],
            "incomplete captured stream",
        )
    return record


def audit_observation(directory, *, allowed=(0,)):
    record = audit_terminal(directory)
    require(
        record["exit"] in allowed
        and record["interruption"] is None
        and record["first_trigger"] is None
        and record["group_check"] is None
        and record["cancel_requested_at"] is None
        and record["cleanup_signals"] == []
        and record["end"] <= record["deadline"]
        and not (directory / "first-trigger.json").exists()
        and not (directory / "tail-open.json").exists(),
        "native attempt was stopped or did not return the expected status",
    )
    return record


def audit_family(producer_dir, worker_dirs):
    """Require every outer disappearance to be explained by the real nested wait owner."""
    parent = audit_observation(producer_dir)
    dirs = list(worker_dirs)
    records = [(d, audit_observation(d)) for d in dirs]
    live_until = {
        w["pid"]: max(
            (
                s["began"]
                for s in packet(d / "samples.json")
                if s["direct_child"] is not None and "terminal" not in s
            ),
            default=w["start"],
        )
        for d, w in records
    }
    workers = sorted((w for _, w in records), key=lambda w: w["start"])
    require(
        parent["start_new_session"]
        and parent["cooperative"]
        and parent["max_members"] == 2
        and workers,
        "expected a private serial producer",
    )
    jobs = {}
    previous = parent["start"]
    for w in workers:
        pid = w["pid"]
        require(
            not w["start_new_session"]
            and not w["cooperative"]
            and w["max_members"] == 1
            and previous
            <= w["start"]
            <= w["wait4_return_monotonic_seconds"]
            <= w["end"]
            <= parent["wait4_return_monotonic_seconds"]
            and pid not in jobs
            and pid != parent["pid"]
            and w["observer_pid"] == parent["pid"] == w["child_identity"]["ppid"]
            and w["pgid"] == parent["pgid"]
            and w["child_identity"]["sid"] == parent["child_identity"]["sid"]
            and all(
                w["child_identity"][key] == parent["child_identity"][key]
                for key in ("uid", "euid", "gid", "egid")
            ),
            "serial worker identity, ownership or time mismatch",
        )
        jobs[pid] = w
        previous = w["end"]
    seen = set()
    lost = set()
    simultaneous = 0
    for sample in packet(producer_dir / "samples.json"):
        for pid, ppid, pgid, _rss, birth in sample["members"]:
            if pid == parent["pid"]:
                continue
            require(pid in jobs and pid not in lost, "unregistered or revived worker")
            w = jobs[pid]
            require(
                ppid == parent["pid"]
                and pgid == parent["pgid"]
                and w["child_identity"]["birth"] == birth
                and sample["mono"] >= w["start"]
                and sample["began"] <= w["wait4_return_monotonic_seconds"],
                "outer member differs from held worker",
            )
            seen.add(pid)
            simultaneous += 1
        for item in sample.get("indirect_exits", []):
            pid = item["pid"]
            require(pid in seen and pid not in lost, "indirect exit lacks joint observations")
            w = jobs[pid]
            _verify_marker(item, pid, w["child_identity"]["birth"])
            require(
                live_until[pid] <= sample["mono"]
                and w["wait4_return_monotonic_seconds"]
                <= sample["mono"] + parent["sample_period_seconds"],
                "indirect disappearance precedes original worker closure",
            )
            lost.add(pid)
    require(seen == set(jobs), "not every worker was observed by both levels")
    bound = max(
        parent["peak_rss_bytes"],
        parent["observer_rss"]
        + max(parent["native_wait4_rss"], max(w["observer_rss"] for w in workers))
        + max(w["peak_rss_bytes"] - w["observer_rss"] for w in workers),
    )
    require(bound <= LIMIT, "combined observer/producer/worker RSS exceeds 4 GiB")
    return dict(
        workers=len(workers),
        simultaneous=simultaneous,
        indirect_exits=len(lost),
        terminal_boundaries=sum(w["exit_boundary"] is not None for w in (parent, *workers)),
        rss_bound=bound,
    )
