"""Reopen the raw negative public controls before returning a public PASS."""

import errno
import os
import signal
from pathlib import Path

import p17_exposed18_native as n
import p17_exposed18_public_controls as control


def check_overrun(facts, first, raw):
    """Derive both stream hashes from the bounded, registered writer byte sequence."""
    count = facts["bytes"]
    maximum = len(control.MARKER) + control.BLOCKS * control.BLOCK_BYTES
    n.require(
        first["reason"] == "stderr exceeded 4 MiB"
        and n.OUTPUT_CAP < first["observed_bytes"]["stderr"] <= count <= maximum
        and len(raw) == facts["retained"] == n.OUTPUT_CAP,
        "real stderr threshold or retained length differs",
    )
    expected = control.MARKER + b"q" * (count - len(control.MARKER))
    n.require(
        raw == expected[: n.OUTPUT_CAP]
        and n.digest(expected) == facts["sha256"]
        and n.digest(raw) == facts["retained_sha256"],
        "registered emitted and retained stderr bytes differ",
    )


def check_denial(helper, seen, first, deadline, native_lane, exe):
    directory = helper.parent
    initial = n.audit_observation(helper, allowed=(control.DENIAL_EXIT,))
    proof = n.packet(helper / "stdout")
    group = seen["pid"]
    scope = n.read(helper / "role.sb")
    note = seen["group_check"]
    n.require(
        first["reason"] == "role deadline"
        and first["monotonic"] >= deadline
        and scope == control.denial_profile(exe.parents[2])
        and note["target_pgid"] == group
        and note["policy_sha256"] == n.digest(scope)
        and note["helper_exit_sha256"] == n.digest(n.read(helper / "exit.json"))
        and note["helper_stdout_sha256"] == n.digest(n.read(helper / "stdout"))
        and note["helper_wait_status"] == initial["wait_status"],
        "group control first trigger, restricted profile or raw receipt binding differs",
    )
    n.require(
        initial["argv"]
        == control.denial_argv(exe, native_lane / directory.name / "restricted/role.sb", group)
        and initial["observer_pid"] == proof["ppid"] == seen["observer_pid"]
        and initial["pid"] == initial["pgid"] == proof["pid"] == proof["pgid"] == proof["sid"]
        and proof["pgid"] != proof["target_pgid"] == group
        and proof["uid"] == seen["supervisor"]["uid"]
        and proof["euid"] == seen["supervisor"]["euid"]
        and (proof["operation"], proof["signal"], proof["outcome"])
        == ("killpg", signal.SIGKILL, "error")
        and (proof["error_type"], proof["errno"]) == ("PermissionError", errno.EPERM)
        and first["monotonic"]
        <= initial["start"]
        <= initial["end"]
        <= seen["wait4_return_monotonic_seconds"]
        and initial["peak_rss_bytes"] + seen["peak_rss_bytes"] <= n.LIMIT,
        "real restricted role, denied operation or supervision differs",
    )
    return proof


def audit_control(lane, kind, context, checkout):
    """Accept only a complete terminal captured at the registered caller and its subject."""
    root = lane / kind
    subject = root / "subject"
    outer = n.audit_observation(root, allowed=(control.CONTROL_EXIT,))
    returned = n.packet(root / "stdout")
    seen = n.packet(subject / "exit.json")
    launch = n.packet(subject / "dispatch.json")
    identity = n.packet(subject / "stdout")
    scope = n.packet(subject / "scope.json")
    samples = n.packet(subject / "samples.json")
    exe = Path(checkout) / ".venv/bin/python"
    native_lane = Path("/private/tmp") / ("topolab-exposed18-public-" + context["stage"] + "-e2")
    n.require(
        outer["argv"]
        == [
            str(exe),
            "-I",
            "-B",
            str(checkout / "scripts/p17_exposed18_public_lane.py"),
            context["stage"],
            kind,
        ]
        and returned["subject_original_sha256"] == n.digest(n.read(subject / "exit.json"))
        and returned["status"] == "STOPPED_PUBLIC_SUBJECT"
        and returned["stage"] == context["stage"]
        and returned["kind"] == scope["kind"] == kind
        and all(returned[k] == scope[k] == context[k] for k in ("commit", "contract_sha256"))
        and outer["cwd"] == seen["cwd"] == str(checkout)
        and seen["argv"] == control.subject_argv(exe, kind)
        and all(seen[k] == v for k, v in launch.items())
        and outer["pid"] == seen["supervisor"]["pid"] == seen["observer_pid"] == identity["ppid"]
        and identity["pid"] == identity["pgid"] == identity["sid"] == seen["pid"] == seen["pgid"]
        and identity["uid"] == seen["supervisor"]["uid"]
        and identity["euid"] == seen["supervisor"]["euid"]
        and seen["pid"] != outer["pid"],
        "control, source, launch or private process group identity differs",
    )
    first = seen["first_trigger"]
    n.require(
        n.packet(subject / "first-trigger.json") == first
        and seen["interruption"] == first["reason"]
        and first["pid"] == seen["pid"]
        and first["pgid"] == seen["pgid"]
        and seen["start_new_session"]
        and not seen["cleanup_errors"]
        and all(seen["child_identity"][k] == v for k, v in identity.items())
        and seen["complete_output"] is True
        and seen["observed_tree_closed"] is True
        and not seen["final_tree_sample"]["members"]
        and outer["start"]
        <= seen["start"]
        <= seen["wait4_return_monotonic_seconds"]
        <= seen["end"]
        <= outer["end"]
        and seen["start"] <= first["monotonic"] <= seen["end"]
        and seen["exit"] == os.waitstatus_to_exitcode(seen["wait_status"])
        and seen["exit"] in (-signal.SIGKILL, 7 if kind == "output-overrun" else 0)
        and 0 < seen["native_wait4_rss"] <= seen["peak_rss_bytes"] <= n.LIMIT
        and len(samples) == seen["samples"] > 0
        and seen["samples_sha256"] == n.digest(n.canonical(samples)),
        "subject first error, native wait, output, closure or RSS missing",
    )
    for sample in samples:
        total = (
            sample["sampler_rss"] + sample["observer_rss"] + sum(r[3] for r in sample["members"])
        )
        n.require(
            sample["sampler_wait_status"] == 0
            and 0 < total <= seen["peak_rss_bytes"]
            and seen["start"] <= sample["mono"] <= seen["end"],
            "subject role RSS evidence",
        )
    actions = seen["termination_attempts"]
    natural_exit = seen["exit"] >= 0
    if actions:
        n.require(
            len(actions) == 1
            and actions[0]["target"] == "direct-child"
            and actions[0]["issuer_pid"] == seen["observer_pid"]
            and actions[0]["pid"] == seen["pid"]
            and actions[0]["signal"] == signal.SIGKILL
            and (
                actions[0]["outcome"] == "sent"
                or (natural_exit and actions[0]["outcome"] == "already-exited")
            )
            and first["monotonic"]
            <= actions[0]["monotonic"]
            <= seen["wait4_return_monotonic_seconds"],
            "direct owner termination evidence",
        )
    else:
        n.require(
            natural_exit and seen["wait4_return_monotonic_seconds"] <= first["monotonic"],
            "no owner termination or previously reaped native status",
        )
    for name, facts in seen["streams"].items():
        raw = n.read(subject / name)
        if name == "stderr" and kind == "output-overrun":
            check_overrun(facts, first, raw)
        else:
            n.require(
                len(raw) == facts["bytes"] == facts["retained"]
                and n.digest(raw) == facts["sha256"] == facts["retained_sha256"],
                "complete control stream differs",
            )
    n.require(set(seen["streams"]) == {"stdout", "stderr"}, "incomplete stream set")
    if kind == "group-denied":
        denied = check_denial(
            root / "restricted", seen, first, scope["deadline_monotonic"], native_lane, exe
        )
        n.require(seen["streams"]["stderr"]["bytes"] == 0, "unexpected subject stderr")
    else:
        n.require(
            kind == "output-overrun" and seen["group_check"] is None, "unexpected group request"
        )
        denied = None
    return {
        "outer_exit": outer["exit"],
        "outer_exit_sha256": n.digest(n.read(root / "exit.json")),
        "subject_exit": seen["exit"],
        "subject_original_sha256": returned["subject_original_sha256"],
        "elapsed_seconds": seen["end"] - seen["start"],
        "peak_rss_bytes": seen["peak_rss_bytes"],
        "first_trigger": first,
        "cleanup_errors": seen["cleanup_errors"],
        "denied": denied,
        "observed_stderr_bytes": seen["streams"]["stderr"]["bytes"],
        "retained_stderr_bytes": seen["streams"]["stderr"]["retained"],
        "termination_attempts": actions,
    }
