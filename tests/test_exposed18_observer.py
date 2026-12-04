"""In-process fault tests. The native parent, signal, sampler and wait are test doubles."""

import errno
import hashlib
import os
import signal
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("finished", [True, False])
def test_first_cause_survives_cleanup_denial_and_unknown_wait(tmp_path, monkeypatch, finished):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import p17_exposed18_native as native

    root = tmp_path.resolve()
    child = SimpleNamespace(pid=7123, returncode=None)
    for name, contents in [("stdout", b""), ("stderr", b"first failure")]:
        rd, wr = os.pipe()
        os.write(wr, contents)
        os.close(wr)
        setattr(child, name, os.fdopen(rd, "rb", buffering=0))
    monkeypatch.setattr(native.subprocess, "Popen", lambda *_a, **_k: child)
    monkeypatch.setattr(os, "getpgid", lambda unused: child.pid)
    monkeypatch.setattr(os, "getsid", lambda pid: child.pid if pid else 111)
    monkeypatch.setattr(native, "OUTPUT_CAP", 5)
    clock = iter(i / 10 for i in range(5000))
    monkeypatch.setattr(native.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(native.time, "sleep", lambda _: None)
    monkeypatch.setattr(native, "self_rss", lambda: 20)
    usage = SimpleNamespace(ru_maxrss=25, ru_stime=0.0, ru_utime=0.01)
    calls = []

    def signal_direct(pid, sig):
        assert (pid, sig) == (child.pid, signal.SIGKILL)
        assert native.packet(root / "first-trigger.json")["reason"] == "stderr exceeded 4 MiB"
        calls.append("direct signal")
        raise PermissionError(errno.EPERM, "unit owner denied")

    def wait(pid, flags):
        assert pid == child.pid and flags == os.WNOHANG
        if finished and "direct signal" in calls:
            return child.pid, 7 << 8, usage
        return 0, 0, None

    def check_group(group):
        assert group == child.pid
        calls.append("restricted group check")
        raise PermissionError(errno.EPERM, "unit group denied")

    def sample(group, owner, pid, known):
        members = [[pid, owner, group, 25, "birth"]] if pid else []
        if finished and pid and "restricted group check" in calls:
            members.append([5555, pid, group, 0, "indirect birth"])
        return dict(
            mono=native.time.monotonic(),
            sampler_pid=8123,
            sampler_wait_status=0,
            sampler_rss=10,
            observer_rss=20,
            direct_child=None,
            members=members,
        )

    monkeypatch.setattr(native, "snapshot", sample)
    monkeypatch.setattr(os, "kill", signal_direct)
    monkeypatch.setattr(os, "wait4", wait)
    result = native.observe(
        ["test-worker"],
        cwd=root,
        env={},
        directory=root,
        deadline=100,
        family=True,
        max_members=1,
        on_stop_group_check=check_group,
    )
    assert calls == ["restricted group check", "direct signal"]
    assert result == native.packet(root / "exit.json")
    assert result["first_trigger"] == native.packet(root / "first-trigger.json")
    assert result["first_trigger"]["observed_bytes"]["stderr"] == len(b"first failure")
    assert result["streams"]["stderr"]["retained"] == len(native.read(root / "stderr")) == 5
    assert result["streams"]["stderr"]["sha256"] == hashlib.sha256(b"first failure").hexdigest()
    assert result["interruption"] == "stderr exceeded 4 MiB"
    assert result["group_check"]["errno"] == errno.EPERM
    assert result["termination_attempts"][0]["errno"] == errno.EPERM
    assert result["termination_attempts"][0]["outcome"] == "denied"
    assert result["exit"] == (7 if finished else None)
    assert result["wait_status"] == (7 << 8 if finished else None)
    assert result["peak_rss_bytes"] == (55 if finished else None)
    assert result["observed_tree_closed"] is False
    assert result["indirect_cleanup_unconfirmed"] is finished
    if finished:
        samples = native.packet(root / "samples.json")
        assert any(row[0] == 5555 for s in samples for row in s["members"])
        assert result["final_tree_sample"]["members"] == []
