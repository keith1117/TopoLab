"""Artificial event logs for cost closure and isolated public calibration."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import p17_q_readback as readback  # noqa: E402
import p17_q_rows as rows  # noqa: E402


def specimen(full=True, recovery=False):
    unit = 10**6
    first = 630 if full else 230
    finish = first + 100 + 400 * recovery
    events = [("input", 200, 205)]
    if full:
        events.extend([("weights", 205, 450), ("open", 480, 490), ("predict", 470, 620)])
    events.extend(
        [
            ("project", first, first + 10),
            ("solve", first + 10, first + 65),
            ("polish", first + 70, first + 76),
        ]
    )
    if not recovery:
        events.append(("verify", first + 80, first + 85))
    if recovery:
        events.extend([("project", first + 100, first + 116), ("solve", first + 120, first + 480)])
    events.append(("emit", finish - 10, finish - 1))
    paid = dict(
        start_ns=0,
        end_ns=1200 * unit,
        charged_ns=2200 * unit,
        wall_ns=1200 * unit,
        guard_ns=5,
        selector_ns=10,
        kind="Y" if full else "R",
    )
    packet = dict(
        worker_ready_monotonic_seconds=0.2,
        fallback_triggered=recovery,
        branch="P-keep/17",
        fallback={"outcome": "INDETERMINATE"},
        fallback_seconds=0.4 if recovery else 0.0,
    )
    obs = dict(start=0.05, end=1.18, wait4_return_monotonic_seconds=1.17)
    line = dict(
        e5_clocks_ns=[(tag, a * unit, b * unit) for tag, a, b in events],
        worker_result_ready_monotonic_seconds=finish * 0.001,
        ready_ns=200 * unit,
        finished_ns=finish * unit,
    )
    return paid, obs, packet, line


@pytest.mark.parametrize("full", [True, False])
@pytest.mark.parametrize("fallback", [True, False])
def test_disjoint_costs(full, fallback):
    cost = readback.disjoint(*specimen(full, fallback))
    assert cost["model"] == (395 * 10**6 if full else 0)
    assert cost["fallback"] == (400 * 10**6 if fallback else 0)
    assert cost["project"] == 10**7 and cost["solve"] == 55 * 10**6
    assert sum(v for k, v in cost.items() if k not in ("guard", "selector")) == 1200 * 10**6


@pytest.mark.parametrize(
    "bad",
    [
        "open",
        "solve",
        "overlap",
        "fee",
        "post",
        "unknown",
        "float",
        "cold",
        "repeat",
        "fallback",
        "input",
        "extra",
    ],
)
def test_invalid_timing_evidence(bad):
    paid, obs, packet, line = specimen()
    events = line["e5_clocks_ns"]
    if bad in ("open", "solve", "input"):
        events[:] = [t for t in events if t[0] != bad]
    elif bad == "overlap":
        events[1] = ("weights", 201000000, 450000000)
    elif bad == "post":
        obs["end"] = 1.21
    elif bad == "fee":
        paid["charged_ns"] -= 1
    elif bad == "unknown":
        events[1] = ("misc", *events[1][1:])
    elif bad == "cold":
        packet["worker_ready_monotonic_seconds"] = 0.3
    elif bad == "repeat":
        events.insert(2, events[2])
    elif bad == "float":
        events[1] = ("weights", 205000000.0, 200000000)
    elif bad == "extra":
        events.insert(-1, ("verify", 716000000, 717000000))
    else:
        packet.update(fallback_seconds=0.0001, fallback_triggered=True)
    with pytest.raises(ValueError):
        readback.disjoint(paid, obs, packet, line)


def test_pairs():
    assert rows.activity_labels("candidate") == [
        ("s0", "Y"),
        ("s0", "R"),
        ("h2", "R"),
        ("h2", "Y"),
        ("h4", "Y"),
        ("h4", "R"),
    ]
    assert rows.activity_labels("exact") == [
        ("h2", "Y"),
        ("h2", "R"),
        ("l2", "R"),
        ("l2", "Y"),
        ("s0", "R"),
        ("s0", "Y"),
    ]
    assert rows.activity_labels("preflight") == [("h3", "R"), ("h3", "Y")]
    assert rows.activity_labels("producer") == [(None, "R")] * 54


@pytest.mark.parametrize("full", [True, False])
def test_public_and_history_arguments_never_mix(tmp_path, full):
    bundle = {
        "D": {"sources": {"scripts/p17_exposed18_arm.py": "a", "src/topolab/__init__.py": "b"}}
    }
    cmd, inputs, policy = rows.launch_spec(
        full, "D", "Y/17", tmp_path / "in", tmp_path / "work", bundle
    )
    assert (str(rows.REPLAY) in cmd) == (not full)
    assert ("--weight" in cmd) == full
    assert ("--prediction" in cmd) == (not full)
    assert len(inputs) == 3 and all(str(f) in cmd and str(f).encode() in policy for f in inputs)
    assert (b"public.safetensors" in policy) == full
    assert (b"field.f32" in policy) == (not full)
    assert all(x not in policy for x in (b"audit.json", b"reference", b"leases", b"public/"))
    assert b"(deny default)" in policy


@pytest.mark.parametrize("use_producer_price", [True, False])
def test_verify_reader_uses_own_charge(tmp_path, monkeypatch, use_producer_price):
    import p17_q_execute as entry

    role = tmp_path / "audit"
    role.mkdir()
    (role / "stderr").touch()
    output = tmp_path / "review"
    output.mkdir()
    native = entry.n
    native.put(tmp_path / "audit-command.json", dict(argv=["audit"], deadline=20))
    outer = dict(
        argv=["audit"],
        deadline=20,
        cwd=str(entry.ROOT),
        observer_pid=1,
        pid=2,
        start=1,
        wait4_return_monotonic_seconds=10,
        native_wait4_rss=11,
        exit=0,
        wait_status=0,
        peak_rss_bytes=22,
        start_new_session=True,
        cooperative=False,
        max_members=1,
    )
    monkeypatch.setattr(native, "audit_observation", lambda path: outer)
    header = dict(registration="test", role="audit")
    native.put(output / "began.json", dict(header, first=2, ppid=1, pid=2))
    total = 0
    for ix in range(2):
        start = (3 + ix) * 10**9
        native.put(output / f"start-{ix:03}.json", dict(index=ix, start_ns=start))
        sealed = output / f"verified-{ix:03}.json"
        native.put(sealed, dict(index=ix))
        fee = dict(
            index=ix,
            start_ns=start,
            end_ns=start + 15,
            charged_ns=10**9 + 15,
            receipt=entry.gate.sha(sealed),
        )
        native.put(output / f"fee-{ix:03}.json", fee)
        total += fee["charged_ns"]
    production = total + 1000
    result = dict(
        count=2, production_paid_ns=production, paid_ns=production if use_producer_price else total
    )
    native.put(output / "result.json", dict(header, finished=9, rss=10, result=result))
    if use_producer_price:
        with pytest.raises(ValueError, match="role charge"):
            entry.verify_role(tmp_path, "audit", "preflight", "test")
    else:
        record = entry.verify_role(tmp_path, "audit", "preflight", "test")
        assert record["internal_charged_ns"] == total
