"""Independently reopen E2's two public synthetic rows sets and both retained controls."""

import json
import shlex
from collections import Counter
from pathlib import Path

import p17_exposed18_native as native
from p17_exposed18_public_observer_audit import audit_control

E2_STAGES = {
    "candidate": "0915475c7a65f6e739e7ec9415d01e93b43690db",
    "exact": "5cfbd3844da25f3e75ee1a02b6ace8614526fe66",
}
E2_CONTRACT = "76f42976df70502dbb1d91f52e80c456b3f96ea5b686425cba02fde1bf027605"


class Paired:
    """Accept a control only when its two distinct durable copies agree."""

    def __init__(self, primary):
        self.primary = primary
        self.backup = primary.with_name(primary.name + "-backup")
        self.index = None

    def read(self, name):
        relative = Path(name)
        native.require(
            relative.as_posix() == name
            and not relative.is_absolute()
            and ".." not in relative.parts,
            "unsafe control name",
        )
        left, right = (r / name for r in (self.primary, self.backup))
        raw = native.read(left, 32 * 1024**2)
        native.require(
            raw == native.read(right, 32 * 1024**2) and not left.samefile(right),
            "distinct matching primary/backup required: " + name,
        )
        if self.index is not None:
            expected = self.index[name]
            native.require(
                len(raw) == expected["bytes"] and native.digest(raw) == expected["sha256"],
                "sealed publication index differs: " + name,
            )
        return raw

    def json(self, name):
        return json.loads(self.read(name))


def public_rows(archive, label, commit):
    lane = archive.primary / label
    stations = {role: native.audit_observation(lane / role) for role in ("producer", "auditor")}
    summary_raw = archive.read(label + "/public-summary.json")
    summary = json.loads(summary_raw)
    audit = archive.json(label + "/auditor/stdout")
    verified = audit["rows"]
    native.require(
        archive.json(label + "/producer/stdout")["summary_sha256"] == native.digest(summary_raw)
        and summary["attempted_rows"] == len(summary["rows"]) == 7
        and verified["commit"] == commit
        and verified["contract_sha256"] == E2_CONTRACT,
        "original public roles or seven-row return differs",
    )

    def read_row(role, info):
        raw = archive.read(f"{label}/{role}-output/rows/" + info["path"])
        native.require(
            len(raw) == info["byte_size"] and native.digest(raw) == info["sha256"],
            "public row or cost digest differs",
        )
        return json.loads(raw)

    phases = Counter()
    for row, auditor in zip(summary["rows"], verified["public_rows"], strict=True):
        packet = read_row("producer", row["packet"])
        cost = read_row("producer", row["cost"])
        physical = read_row("auditor", auditor["audit"]["report"])
        fee = read_row("auditor", auditor["audit"]["cost"])
        names = ("case_id", "method", "phase", "ordinal")
        native.require(
            all(
                item[k] == row[k] for k in names for item in (auditor, cost, physical, fee, packet)
            ),
            "reopened row identity differs",
        )
        phases[row["phase"]] += 1
        start, end = (
            cost["row_start_monotonic_seconds"],
            cost["packet_writer_return_monotonic_seconds"],
        )
        native.require(
            row["cost"] == auditor["cost"] == physical["cost"]
            and row["packet"] == auditor["packet"] == cost["writer_receipt"]
            and cost["packet_sha256"] == row["packet"]["sha256"]
            and stations["producer"]["start"] <= start < end <= stations["producer"]["end"]
            and row["charged_seconds"]
            == cost["charged_seconds"]
            == auditor["charge"]
            == physical["charged_seconds"]
            == end - start + 1
            and fee["audited_packet"] == auditor["audit"]["report"]
            and fee["charged_seconds"]
            == auditor["audit_charged_seconds"]
            == fee["through_actual_packet_writer_return_seconds"] + 1,
            "producer or audit fee differs from its original",
        )
        if row["phase"] == "query":
            worker_dir = lane / "producer-output/rows/arms" / f"{row['ordinal']:03d}"
            worker = native.audit_observation(worker_dir)
            native.require(
                worker["pid"] == auditor["row_clock"]["worker_pid"]
                and worker["wait_status"] == packet["arm_runtime"]["wait_status"]
                and worker["peak_rss_bytes"] == packet["arm_runtime"]["peak_rss_bytes"],
                "public query actual worker terminal differs",
            )
    native.require(
        phases == {"reference": 2, "query": 5}
        and audit["interrupted_rows"] == {"completed": 1, "attempted": 2, "unattempted": 5},
        "public row count or interrupted write evidence differs",
    )
    return {
        "rows": dict(phases),
        "cost_rows": sum(phases.values()),
        "raw_exits": {k: s["exit"] for k, s in stations.items()},
        "peak_rss_bytes": {k: s["peak_rss_bytes"] for k, s in stations.items()},
        "summary_sha256": native.digest(summary_raw),
    }


def replay_controls(archive, stage, fees, threads):
    label = "public-" + stage
    root = archive.primary / label
    checkout = Path(
        "/private/tmp/topolab-exposed18-" + ("dev" if stage == "candidate" else "run") + "-e2"
    )
    commit = E2_STAGES[stage]
    context = archive.json(label + "/context.json")
    original = archive.json(label + "-original.json")
    intent = archive.json(label + "-intent.json")
    complete_raw = archive.read(label + "/complete.json")
    complete = json.loads(complete_raw)
    returned = json.loads(original["raw_combined_output"])
    argv = shlex.split(original["chain"][0]["args"]["cmd"])
    expected = [
        "exec",
        "env",
        *(name + "=" + value for name, value in sorted(threads.items())),
        str(checkout / ".venv/bin/python"),
        "-I",
        "-B",
        str(checkout / "scripts/p17_exposed18_public_lane.py"),
        stage,
    ]
    native.require(
        argv == expected
        and original["chain"][0]["args"] == intent["request"]
        and intent["request"]["workdir"] == str(checkout)
        and intent["request"]["sandbox_permissions"] == "require_escalated"
        and returned["complete_sha256"] == native.digest(complete_raw)
        and original["exit_code"] == 0
        and complete["status"] == "PASS_PUBLIC_REAL_ENTRY"
        and context["contract_sha256"] == returned["contract_sha256"] == E2_CONTRACT
        and context["commit"] == returned["commit"] == commit
        and context["deadline_monotonic"] - context["start_monotonic"] == 98
        and context["caller_margin_seconds"] == 12
        and complete["local_wall_seconds"] * 1000 <= fees["wall_ms"],
        "original caller, permission, completed data or timing scope differs",
    )
    index = archive.json(label + "-index.json")
    for path, desc in index.items():
        raw = archive.read(label + "/" + path)
        native.require(
            len(raw) == desc["bytes"] and native.digest(raw) == desc["sha256"],
            "public stage index or raw bytes differ",
        )
    n = public_rows(archive, label, commit)
    results = {"normal": n}
    for kind in ("output-overrun", "group-denied"):
        a = audit_control(root, kind, context, checkout)
        native.require(a == complete["results"][kind], "published native control differs: " + kind)
        results[kind] = {
            k: a[k]
            for k in (
                "outer_exit",
                "subject_exit",
                "subject_original_sha256",
                "elapsed_seconds",
                "peak_rss_bytes",
                "observed_stderr_bytes",
                "retained_stderr_bytes",
                "cleanup_errors",
            )
        }
        results[kind]["trigger"] = a["first_trigger"]["reason"]
        if a["denied"] is not None:
            results[kind]["denied_errno"] = a["denied"]["errno"]
    return dict(
        original_sha256=fees["original_sha256"],
        software=commit,
        index_members=len(index),
        complete_sha256=native.digest(complete_raw),
        controls=results,
    )
