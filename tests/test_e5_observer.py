"""Software-only tests with synthetic syscall buffers and childless pipe endpoints."""

import ctypes
import errno
import os
import signal
import struct
import sys
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "scripts" if ROOT.name == "tests" else ROOT))
import p17_e5_native as n  # noqa: E402


class Kernel:
    def __init__(self, entries):
        self.entries = entries

    def proc_listpids(self, selector, number, buf, capacity):
        j = 0
        for pid, (ppid, pgid, _rss, _birth) in self.entries.items():
            if (ppid if selector == n._CHILDREN else pgid) == number:
                buf[j] = pid
                j += 1
        return j * 4

    def proc_pidinfo(self, pid, kind, flags, buf, size):
        if pid not in self.entries:
            ctypes.set_errno(errno.ESRCH)
            return 0
        ppid, pgid, rss, birth = self.entries[pid]
        struct.pack_into("=I", buf, 12, pid)
        struct.pack_into("=I", buf, 16, ppid)
        struct.pack_into("=4I", buf, 20, os.geteuid(), os.getegid(), os.getuid(), os.getgid())
        struct.pack_into("=I", buf, 100, pgid)
        struct.pack_into("=QQ", buf, 120, birth, 123)
        struct.pack_into("=Q", buf, 144, rss)
        return size


def test_origins_and_reuse(monkeypatch):
    items = {
        42: (33, 42, 45, 100),
        43: (42, 43, 67, 110),
        44: (43, 44, 89, 120),
        45: (1, 42, 13, 90),
    }
    monkeypatch.setattr(n, "_libproc", lambda: Kernel(items))
    sample = n.snapshot(42, 33, 42, {})
    assert [r[0] for r in sample["members"]] == [42, 43, 44, 45]
    assert sum(r[3] for r in sample["members"]) == 214
    known = {r[0]: (r[2], r[4]) for r in sample["members"]}
    del items[42]
    items[43] = (1, 43, 67, 110)
    items[44] = (1, 44, 1, 140)
    assert [r[0] for r in n.snapshot(42, 33, None, known)["members"]] == [43, 45]
    assert n.snapshot(None, 33, None, {})["members"] == []


def test_refuses_truncation_and_denial(monkeypatch):
    monkeypatch.setattr(n, "_libproc", lambda: Kernel({i: (1, 5, 2, 10) for i in range(1, 513)}))
    with pytest.raises(ValueError, match="buffer"):
        n._list(2, 5)

    def error(*args):
        ctypes.set_errno(errno.EPERM)
        return 0

    monkeypatch.setattr(
        n, "_libproc", lambda: SimpleNamespace(proc_listpids=error, proc_pidinfo=error)
    )
    with pytest.raises(OSError):
        n._list(2, 5)
    with pytest.raises(OSError):
        n._process(42)


def test_cancel_channel(tmp_path, monkeypatch):
    channel = n._StopChannel(tmp_path)
    try:
        monkeypatch.setenv(n._CONTROL, f"{channel.reader},{channel.guard.fileno()}")
        n.check_cancel()
        channel.request()
        with pytest.raises(InterruptedError):
            n.check_cancel()
        with pytest.raises(InterruptedError), n._hold(n._control()):
            pytest.fail("cancelled launch")
    finally:
        channel.close()


@pytest.mark.parametrize("failure", [None, "inject", "cancel", "rss", "denied"])
def test_wait4_and_faults(tmp_path, failure):
    root = tmp_path.resolve()
    pid = 9991
    observer = os.getpid()
    child = SimpleNamespace(pid=pid, returncode=None)
    kernel = Kernel({pid: (observer, pid, 55 if failure != "rss" else n.LIMIT, 24)})
    usage = SimpleNamespace(ru_maxrss=100, ru_utime=0.4, ru_stime=0.05)
    calls = []
    trigger = False
    ch = None

    def fake_launch(*args, **kwargs):
        nonlocal ch
        assert n._CONTROL not in kwargs["env"] or failure == "inject"
        if failure == "cancel":
            ch.request()
        return child

    def fake_wait(target, flag):
        assert target == pid and flag == os.WNOHANG
        if failure == "denied" and not calls:
            return 0, 0, None
        kernel.entries.clear()
        return pid, (9 if calls and failure != "denied" else 0), usage

    def fake_signal(target, sig):
        assert target == pid and sig == signal.SIGKILL
        calls.append(target)
        if failure == "denied":
            raise PermissionError(errno.EPERM, "unit denial")

    raw = n.snapshot

    def sample(*args):
        nonlocal trigger
        if failure == "inject" and args[2] and trigger is False:
            trigger = True
            raise TimeoutError("unit timeout")
        return raw(*args)

    with ExitStack() as stack:
        for name in ("stdout", "stderr"):
            rd, wr = os.pipe()
            os.write(wr, b"first failure" if name == "stdout" and failure == "denied" else b"a")
            os.close(wr)
            setattr(child, name, stack.enter_context(os.fdopen(rd, "rb", buffering=0)))
        stack.enter_context(patch.object(n, "_libproc", lambda: kernel))
        stack.enter_context(patch.object(n, "snapshot", sample))
        stack.enter_context(patch.object(n, "self_rss", lambda: 40))
        stack.enter_context(patch.object(n.subprocess, "Popen", fake_launch))
        stack.enter_context(patch.object(os, "getpgid", lambda _: pid))
        stack.enter_context(patch.object(os, "getsid", lambda _: pid))
        stack.enter_context(patch.object(os, "wait4", fake_wait))
        stack.enter_context(patch.object(os, "kill", fake_signal))
        if failure == "denied":
            stack.enter_context(patch.object(n, "OUTPUT_CAP", 4))
        if failure == "cancel":
            ch = n._StopChannel(root)
            stack.callback(ch.close)
            stack.enter_context(
                patch.dict(os.environ, {n._CONTROL: f"{ch.reader},{ch.guard.fileno()}"})
            )
        z = n.observe(
            ["dummy"],
            cwd=root,
            env={},
            directory=root,
            deadline=n.time.monotonic() + 3,
            family=True,
            max_members=1,
            cooperative=failure == "inject",
        )
        assert z["wait_status"] is not None and z["observed_tree_closed"] and z["complete_output"]
        if not failure:
            assert not calls and n.audit_observation(root) == z
            assert z["peak_rss_bytes"] == 140
            assert z["native_wait4_rss"] == 100
        elif failure == "inject":
            assert not calls and z["first_trigger"]["error_type"] == "TimeoutError"
            assert z["cancel_requested_at"] is not None
        elif failure == "denied":
            assert calls == [pid] and z["cleanup_errors"][0]["errno"] == errno.EPERM
            assert z["first_trigger"]["reason"] == "stdout exceeded 4 MiB"
        else:
            assert calls == [pid] and z["exit"] == -signal.SIGKILL
            if failure == "cancel":
                assert n.audit_terminal(root) == z
                with pytest.raises(ValueError):
                    n.audit_observation(root, allowed=(-9,))
            else:
                assert z["peak_rss_bytes"] > n.LIMIT


@pytest.mark.parametrize("scenario", ["lost", "orphan", "busy", "live", "idle"])
def test_unsettled_or_forced_stop(tmp_path, monkeypatch, scenario):
    """Synthetic kernel only. No signal can reach an actual PID."""
    root = tmp_path.resolve()
    direct, nested, owner = 8811, 8812, os.getpid()
    process = SimpleNamespace(pid=direct, returncode=None)
    group = {direct: (owner, direct, 25, 300)}
    if scenario in ("orphan", "live"):
        group[nested] = (direct, nested, 34, 301)
    kernel = Kernel(group)
    signals = []
    clock = 0.0

    def now():
        nonlocal clock
        clock += 0.25
        return clock

    def wait4(pid, opts):
        assert pid == direct and opts == os.WNOHANG
        if scenario == "lost":
            raise ChildProcessError(errno.ECHILD, "unit wait lost")
        if scenario != "orphan" and not signals:
            return 0, 0, None
        del group[direct]
        if nested in group:
            group[nested] = (1, nested, 34, 301)
        return direct, 9 if signals else 0, SimpleNamespace(ru_maxrss=80, ru_utime=0, ru_stime=0)

    def terminate(pid, sig):
        signals.append((pid, sig, clock))
        assert pid == direct and sig == signal.SIGKILL

    monkeypatch.setattr(n, "time", SimpleNamespace(monotonic=now, time=now, sleep=lambda _: None))
    monkeypatch.setattr(n, "_libproc", lambda: kernel)
    monkeypatch.setattr(n, "self_rss", lambda: 40)
    monkeypatch.setattr(n._StopChannel, "idle", lambda _: scenario != "busy")
    monkeypatch.setattr(n.subprocess, "Popen", lambda *args, **kwargs: process)
    monkeypatch.setattr(os, "getpgid", lambda _: direct)
    monkeypatch.setattr(os, "getsid", lambda _: direct)
    monkeypatch.setattr(os, "wait4", wait4)
    monkeypatch.setattr(os, "kill", terminate)
    with ExitStack() as stack:
        for key in ("stdout", "stderr"):
            rd, wr = os.pipe()
            os.close(wr)
            stream = stack.enter_context(os.fdopen(rd, "rb", buffering=0))
            setattr(process, key, stream)
        receipt = n.observe(
            ["unit"],
            cwd=root,
            env={},
            directory=root,
            deadline=3.5,
            family=True,
            max_members=2,
            cooperative=True,
        )
    assert receipt["first_trigger"] == n.packet(root / "first-trigger.json")
    with pytest.raises(ValueError):
        n.audit_observation(root, allowed=(-signal.SIGKILL, 0))
    if scenario == "idle":
        assert len(signals) == 1 and signals[0][2] >= receipt["cancel_requested_at"] + n._GRACE
        assert receipt["exit"] == -9 and not receipt["tail_open"]
        assert not (root / "tail-open.json").exists()
    else:
        assert not signals and not receipt["observed_tree_closed"] and receipt["tail_open"]
        tail = n.packet(root / "tail-open.json")
        assert tail["direct_pid"] == direct
        if scenario == "orphan":
            assert receipt["wait_status"] == 0 and receipt["indirect_cleanup_unconfirmed"]
            assert [row[0] for row in n.scan_after_stop(root)["members"]] == [nested]
        else:
            assert receipt["wait_status"] is receipt["exit"] is None
            assert tail["wait_status"] is None and n.scan_after_stop(root)["members"]
        group.clear()
        assert not n.scan_after_stop(root)["members"]
        assert n.packet(root / "exit.json") == receipt


@pytest.mark.parametrize("field", ("output", "rss", "birth", "status", "sampler", "eof", "tree"))
def test_rejects_tampering(tmp_path, field):
    root = tmp_path.resolve()
    test_wait4_and_faults(tmp_path, None)
    record = n.packet(root / "exit.json")
    samples = n.packet(root / "samples.json")
    if field == "output":
        (root / "stderr").write_bytes(b"b")
    elif field == "rss":
        record["peak_rss_bytes"] -= 1
    elif field == "birth":
        samples[0]["members"][0][4] = "21.000023"
    elif field == "sampler":
        samples[0]["sampler_wait_status"] = 0
    elif field == "status":
        record["wait_status"] = None
    elif field == "tree":
        record["final_tree_sample"]["members"] = samples[0]["members"]
    else:
        record["streams"]["stdout"]["eof"] = False
    (root / "samples.json").write_bytes(n.canonical(samples))
    record["samples_sha256"] = n.digest(n.canonical(samples))
    (root / "exit.json").write_bytes(n.canonical(record))
    with pytest.raises(ValueError):
        n.audit_observation(root)


class _MockWatch:
    def __init__(self, pid):
        self.pid = pid

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return

    def event(self, timeout):
        return dict(
            pid=self.pid,
            filter=-5,
            flags=32768,
            fflags=1 << 31,
            data=0,
            monotonic=n.time.monotonic(),
        )


@pytest.fixture(autouse=True)
def mock_event(monkeypatch):
    # In particular do not attach a kqueue to any synthetic PID.
    monkeypatch.setattr(n, "_ExitWatch", _MockWatch)


def _transition(root, monkeypatch, scenario):
    """A deterministic WNOHANG trace. All process, clock, watch and signal calls are fake."""
    pid = 9901
    owner = os.getpid()
    entries = {pid: (owner, pid, 40, 300)}
    if scenario == "initial_missing":
        entries.clear()
    child = SimpleNamespace(pid=pid, returncode=None)
    clock = 12.0
    waits = 0
    signals = []
    cancelled = False
    prior_selector = n.selectors.DefaultSelector

    class Select:
        def __init__(self):
            self.real = prior_selector()

        def __enter__(self):
            return self

        def __exit__(self, *_):
            self.real.close()

        def __getattr__(self, name):
            return getattr(self.real, name)

        def select(self, *_):
            nonlocal clock
            clock += 0.126
            return self.real.select(0)

    def now():
        nonlocal clock
        clock += 0.00003
        return clock

    def pause(elapsed):
        nonlocal clock
        clock += elapsed

    class TraceKernel(Kernel):
        def proc_pidinfo(self, target, kind, flags, buf, size):
            if waits == 2 and scenario == "denial" and kind == n._TASK:
                ctypes.set_errno(errno.EPERM)
                return 0
            if waits == 2 and scenario == "bad_errno" and kind == n._TASK:
                ctypes.set_errno(errno.EINVAL)
                return 0
            got = super().proc_pidinfo(target, kind, flags, buf, size)
            if got and waits >= 2 and scenario == "zombie":
                struct.pack_into("=I", buf, 4, 5)
            return got

    class Watch(_MockWatch):
        def event(self, timeout):
            result = super().event(timeout)
            if scenario == "wrong_event":
                result["pid"] += 1
            if scenario == "flags":
                result["flags"] = n._EVENT_ERROR
            if scenario == "post_wait_event" and waits < 4:
                return None
            if scenario == "no_watch" or (scenario == "later_event" and waits <= 2):
                return None
            return result

    def wait4(target, flags):
        nonlocal waits, clock, cancelled
        assert target == pid and flags == os.WNOHANG
        waits += 1
        measured = SimpleNamespace(
            ru_maxrss=n.LIMIT if scenario == "rss" else 100, ru_utime=0.01, ru_stime=0.02
        )
        if signals:
            entries.clear()
            return pid, 9, measured
        if waits == 1:
            return 0, 0, None
        if waits == 2:
            entries.clear()
            if scenario == "already_waitable":
                return pid, 0, measured
            if scenario == "zombie":
                entries[pid] = (owner, pid, 0, 300)
            if scenario == "reused":
                entries[pid] = (owner, pid, 40, 301)
            return 0, 0, None
        if waits == 3:
            if scenario == "expired":
                clock += 0.06
            elif scenario == "wrong_pid":
                return pid + 1, 0, measured
            elif scenario == "restored":
                entries[pid] = (owner, pid, 40, 300)
            elif scenario == "cancelled":
                cancelled = True
            elif scenario == "lost":
                raise ChildProcessError("synthetic ECHILD")
            if scenario not in ("expired", "immediate"):
                return 0, 0, None
        if scenario == "persistent":
            return 0, 0, None
        entries.clear()
        return pid, 256 if scenario == "nonzero" else 0, measured

    def stop(target, sig):
        assert target == pid and sig == signal.SIGKILL
        signals.append(target)

    monkeypatch.setattr(n, "_ExitWatch", Watch)
    monkeypatch.setattr(n, "time", SimpleNamespace(monotonic=now, time=now, sleep=pause))
    monkeypatch.setattr(n, "_libproc", lambda: TraceKernel(entries))
    monkeypatch.setattr(n, "self_rss", lambda: 40)
    monkeypatch.setattr(n, "_cancelled", lambda _: cancelled)
    monkeypatch.setattr(n.selectors, "DefaultSelector", Select)
    monkeypatch.setattr(n.subprocess, "Popen", lambda *args, **kwargs: child)
    monkeypatch.setattr(os, "getpgid", lambda _: pid)
    monkeypatch.setattr(os, "getsid", lambda _: pid)
    monkeypatch.setattr(os, "wait4", wait4)
    monkeypatch.setattr(os, "kill", stop)
    with ExitStack() as stack:
        for key in ("stdout", "stderr"):
            rd, wr = os.pipe()
            os.close(wr)
            setattr(child, key, stack.enter_context(os.fdopen(rd, "rb", buffering=0)))
        receipt = n.observe(
            ["unit"], cwd=root, env={}, directory=root, deadline=20.0, family=True, max_members=1
        )
    return receipt, signals


@pytest.mark.parametrize(
    "scenario",
    [
        "already_waitable",
        "natural",
        "immediate",
        "zombie",
        "later_event",
        "post_wait_event",
        "initial_missing",
        "denial",
        "bad_errno",
        "no_watch",
        "wrong_event",
        "flags",
        "expired",
        "persistent",
        "reused",
        "restored",
        "wrong_pid",
        "lost",
        "nonzero",
        "rss",
        "cancelled",
    ],
)
def test_exit_transition(tmp_path, monkeypatch, scenario):
    root = tmp_path.resolve()
    receipt, signals = _transition(root, monkeypatch, scenario)
    if scenario in (
        "already_waitable",
        "natural",
        "immediate",
        "zombie",
        "later_event",
        "post_wait_event",
    ):
        assert receipt["first_trigger"] is None
        assert receipt == n.audit_observation(root)
        assert not signals and receipt["wait_status"] == 0
        edge = receipt["exit_boundary"]
        if scenario == "already_waitable":
            assert edge is None and receipt["samples"] == 1
        else:
            assert edge["marker"]["kind"] == ("zombie" if scenario == "zombie" else "esrch")
            assert len(edge["polls"]) == (1 if scenario == "immediate" else 2)
            assert edge["before"][1] == 0 and edge["event"]["pid"] == receipt["pid"]
            assert edge["polls"][-1] == [
                receipt["wait4_return_monotonic_seconds"],
                receipt["pid"],
                0,
            ]
    else:
        assert receipt["first_trigger"] == n.packet(root / "first-trigger.json")
        with pytest.raises((ValueError, TypeError)):
            n.audit_observation(root, allowed=(-9, 0, 1))
        if scenario in ("wrong_pid", "lost"):
            assert receipt["wait_status"] is None and receipt["tail_open"] and not signals
        if scenario in (
            "persistent",
            "restored",
            "initial_missing",
            "bad_errno",
            "denial",
            "reused",
            "cancelled",
        ):
            assert signals == [receipt["pid"]]
        if scenario == "rss":
            assert receipt["peak_rss_bytes"] > n.LIMIT


@pytest.mark.parametrize(
    "field", ["birth", "prewait", "event", "status", "terminal", "probe", "last_poll"]
)
def test_reject_boundary_tampering(tmp_path, monkeypatch, field):
    root = tmp_path.resolve()
    record, _ = _transition(root, monkeypatch, "natural")
    proof = record["exit_boundary"]
    if field == "birth":
        proof["marker"]["birth"] = "123.000000"
    elif field == "prewait":
        proof["before"][1] = record["pid"]
    elif field == "event":
        proof["event"]["fflags"] = 0
    elif field == "status":
        proof["marker"]["status"] = 5
    elif field == "terminal":
        record["exit_boundary"] = None
    elif field == "probe":
        proof["probes"][0]["marker"]["task_errno"] = errno.EPERM
    else:
        proof["polls"][-1][1] += 1
    (root / "exit.json").write_bytes(n.canonical(record))
    with pytest.raises(ValueError):
        n.audit_observation(root)


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "birth",
        "late_wait",
        "live_after_absent",
        "wrong_parent",
        "unseen",
        "missing_worker",
        "revived",
        "overcap",
    ],
)
def test_join_inner_held_wait(tmp_path, monkeypatch, fault):
    parent, worker = tmp_path / "producer", tmp_path / "worker"
    common = dict(
        pgid=17,
        exit_boundary=None,
        peak_rss_bytes=150,
        observer_rss=30,
        native_wait4_rss=120,
        sample_period_seconds=0.125,
    )
    own = dict(uid=501, euid=501, gid=20, egid=20, sid=17, birth="11.012345")
    p = dict(
        **common,
        start=8.1,
        pid=17,
        start_new_session=True,
        cooperative=True,
        max_members=2,
        wait4_return_monotonic_seconds=11,
        child_identity=dict(**own, ppid=5),
    )
    w = dict(
        **common,
        start=8.5,
        end=10,
        pid=18,
        observer_pid=17,
        start_new_session=False,
        cooperative=False,
        max_members=1,
        wait4_return_monotonic_seconds=9.5,
        child_identity=dict(**own, ppid=17),
    )
    worker_row = [18, 17, 17, 8, own["birth"]]
    first = dict(began=9.0, mono=9.01, members=[worker_row])
    marker = dict(
        pid=18,
        kind="esrch",
        birth=own["birth"],
        task_size=0,
        bsd_size=0,
        task_errno=errno.ESRCH,
        bsd_errno=errno.ESRCH,
        status=None,
    )
    last = dict(began=9.51, mono=9.52, members=[], indirect_exits=[marker])
    outer = [first, last]
    inner = [dict(began=9.3, direct_child=own)]
    if fault == "birth":
        worker_row[4] = "0.123456"
    elif fault == "late_wait":
        w["wait4_return_monotonic_seconds"] = 9.9
    elif fault == "live_after_absent":
        inner[0]["began"] = 9.53
    elif fault == "wrong_parent":
        worker_row[1] = 3
    elif fault == "unseen":
        first["members"].clear()
    elif fault == "revived":
        outer.append(first)
    elif fault == "overcap":
        p["native_wait4_rss"] = n.LIMIT
    monkeypatch.setattr(n, "audit_observation", lambda d: p if d == parent else w)
    monkeypatch.setattr(n, "packet", lambda path: outer if path.parent == parent else inner)
    if fault == "ok":
        assert n.audit_family(parent, [worker]) == dict(
            workers=1, simultaneous=1, indirect_exits=1, terminal_boundaries=0, rss_bound=270
        )
    else:
        with pytest.raises(ValueError):
            n.audit_family(parent, [] if fault == "missing_worker" else [worker])
