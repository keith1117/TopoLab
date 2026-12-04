"""File the formal terminal accounts and certify the measured two-copy archive endpoint."""

import json
import os
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
import p17_exposed18_native as native  # noqa: E402
import p17_exposed18_receipts as proof  # noqa: E402
from p17_exposed18_archive import archive_run, members, sha  # noqa: E402


def pair_record(roots, name, value):
    raw = native.canonical(value)
    for root in roots:
        path = root / name
        if path.exists():
            native.require(native.read(path, len(raw)) == raw, "existing closeout differs")
        else:
            native.write_new(path, raw)
    a, ah = sha(roots[0] / name)
    b, bh = sha(roots[1] / name)
    native.require(ah == bh == native.digest(raw) and a[:2] != b[:2], "closeout copies differ")
    return ah


def first_platform_stop(output, c, commit):
    """Locate the first actual terminal failure, platform exception or late caller refusal."""
    failures = []
    journal = output / "journal"
    allowed = {
        proof.B: ("run", "verify", "gate"),
        proof.P: ("reserve", "run", "ack"),
        proof.A: ("reserve", "run", "ack", "verify", "gate"),
    }
    for role, stages in allowed.items():
        for action in stages:
            directory = journal / (role + "-" + action)
            if not os.path.lexists(directory):
                continue
            header = native.packet(directory / "start.json")
            binding = dict(
                role=role,
                action=action,
                contract_sha256=proof.FORMAL_CONTRACT_SHA,
                commit=commit,
                author=c["e3"]["producer_caller" if role == proof.P else "independent_caller"],
            )
            native.require(
                all(header.get(k) == v for k, v in binding.items())
                and header["cmd"] == proof.request_cmd(role, action)
                and header["cwd"] == str(proof.ROOT)
                and type(header["first_ms"]) is int,
                "unbound terminal-stop source",
            )
            for path in sorted(directory.iterdir()):
                if path.name.endswith("-returned.json"):
                    rec = native.packet(path)
                    code = rec["result"].get("exit_code")
                    if code in (None, 0):
                        continue
                    i = int(path.name.split("-", 1)[0])
                    intent = native.packet(directory / f"{i:04}-intent.json")
                    args = intent["arguments"]
                    native.require(
                        rec["arguments"] == args
                        and rec["tool"] == intent["tool"]
                        and header["first_ms"]
                        <= intent["ms"]
                        <= rec["requested_ms"]
                        <= rec["returned_ms"]
                        and type(code) is int
                        and rec["result"].get("session_id") is None
                        and isinstance(rec["result"]["output"], str),
                        "wrong raw failed tool return",
                    )
                    if i == 0:
                        native.require(
                            rec["tool"] == "exec_command"
                            and args["cmd"] == header["cmd"]
                            and args["workdir"] == header["cwd"]
                            and args["sandbox_permissions"] == "require_escalated",
                            "failed platform request differs",
                        )
                    else:
                        prior = native.packet(directory / f"{i - 1:04}-returned.json")["result"]
                        native.require(
                            rec["tool"] == "write_stdin"
                            and prior["session_id"] == args["session_id"]
                            and args["chars"] == ""
                            and prior.get("exit_code") is None,
                            "wrong failed poll session",
                        )
                    failures.append((rec["returned_ms"], str(path.relative_to(output)), code))
                elif path.name == "decision.json":
                    rec = native.packet(path)
                    if rec["status"] == "ACCEPT":
                        continue
                    native.require(
                        action == "gate"
                        and rec["status"] == "REJECT"
                        and all(rec.get(k) == v for k, v in binding.items()),
                        "unbound caller refusal",
                    )
                    row, _, _, arrived = proof.original(role, "gate", c, commit)
                    bad_native = (
                        role == proof.A
                        and max(
                            row["preceding_shared_native_ms"] + row["helper_native_ms"] + 14000,
                            row["preceding_helper_charge_ms"] + 10000,
                        )
                        > 240000
                    )
                    native.require(
                        rec["terminal_ms"] == arrived
                        and rec["original"] == row
                        and rec["deadline_ms"] == row["deadline_ms"]
                        and type(rec["received_ms"]) is int
                        and (not arrived <= rec["received_ms"] <= rec["deadline_ms"] or bad_native),
                        "unsubstantiated caller clock refusal",
                    )
                    failures.append(
                        (rec["received_ms"], str(path.relative_to(output)), rec["reason"])
                    )
                elif path.name == "exception.json":
                    rec = native.packet(path)
                    native.require(
                        all(rec.get(k) == v for k, v in binding.items())
                        and isinstance(rec["error"], str)
                        and type(rec["observed_ms"]) is int
                        and rec["observed_ms"] >= header["first_ms"]
                        and rec["error_kind"] in ("PLATFORM_EXCEPTION", "CALLER_STOP"),
                        "unbound original caller exception",
                    )
                    failures.append(
                        (rec["observed_ms"], str(path.relative_to(output)), rec["error"])
                    )
    native.require(bool(failures), "no original platform stop recorded")
    return min(failures)


def existing_lease(c, output):
    starts = list(output.glob("roles/*/lease-acquired.json"))
    issued = list(output.glob("roles/*/*lease*.json"))
    # The cooperative lease is an E1 control object, separate from source members.
    source = Path(c["acquisition"]["content_root"])
    lease = source.with_name(source.name + "." + proof.FORMAL_ATTEMPT + ".cooperative-reader.lease")
    if not issued and not any(
        (output / "journal" / (r + "-run")).exists() for r in (proof.P, proof.A)
    ):
        return {"state": "NOT_ACQUIRED", "observed_role_records": 0}
    if os.path.lexists(lease):
        return {
            "state": "HELD_NO_MANUAL_RELEASE",
            "path": str(lease),
            "sha256": sha(lease)[1],
            "observed_role_records": len(issued),
        }
    returned = list(output.glob("roles/*/ack/exit.json"))
    return {
        "state": "RELEASED" if returned and issued else "NO_ACTIVE_E3_LEASE",
        "observed_open_records": len(starts),
        "observed_role_records": len(issued),
        "observed_ack_records": len(returned),
    }


def stopped_role(output, role):
    root = output / "roles" / role
    evidence = {}
    for name in (
        "quota.json",
        "lease-acquired.json",
        "held-reader-stop.json",
        "native/exit.json",
        "native/stderr",
        "rows/producer-failure.json",
        "rows/auditor-failure.json",
        "result.json",
    ):
        path = root / name
        if not path.is_file():
            continue
        record = {"path": str(path.relative_to(output)), "sha256": sha(path)[1]}
        if name.endswith(".json"):
            try:
                item = native.packet(path)
                if name == "result.json":
                    item = item.get("result", item)
                for key in (
                    "error_type",
                    "reason",
                    "exit",
                    "wait_status",
                    "interruption",
                    "native_wait4_rss",
                    "peak_rss_bytes",
                    "start",
                    "end",
                    "attempted_rows",
                    "unattempted_rows",
                    "current_row",
                    "internal_row_charge_seconds",
                    "known_role_charge_lower_bound_seconds",
                    "secondary_errors",
                ):
                    if key in item:
                        record[key] = item[key]
                if isinstance(item.get("completed_rows"), list):
                    record["complete_count"] = len(item["completed_rows"])
                if "start" in record and "end" in record:
                    record["native_wall_seconds"] = record["end"] - record["start"]
            except (KeyError, ValueError, OSError) as error:
                record["parse_error"] = type(error).__name__ + ": " + str(error)
        evidence[name] = record
    attempted = next(
        (
            row["attempted_rows"]
            for row in evidence.values()
            if isinstance(row.get("attempted_rows"), int)
        ),
        None,
    )
    return {
        "receipts": evidence,
        "run_request": (output / "journal" / (role + "-run")).is_dir(),
        "attempted_rows": attempted,
        "unattempted_rows": 419 - attempted
        if attempted is not None
        else (419 if not (output / "journal" / (role + "-run")).is_dir() else None),
        "missing_native_exit": "native/exit.json" not in evidence,
    }


def archive_controls(roots, active):
    left, right = roots

    def current(root):
        # When a fragment index exists, both observed sides of the interrupted tree have
        # themselves been copied and verified. Preserve their original asymmetric paths.
        return {
            p
            for p in members(root)
            if p != "formal-control-index.json" and not (active != "run" and p.startswith("run/"))
        }

    paths = current(left)
    native.require(paths == current(right), "terminal file sets differ")
    controls = {}
    for name in sorted(n for n in paths if not n.startswith(active + "/")):
        a, ah = sha(left / name)
        b, bh = sha(right / name)
        native.require(a[:2] != b[:2] and a[2] == b[2] and ah == bh, "terminal controls differ")
        controls[name] = {"bytes": a[2], "sha256": ah}
    return controls


def close(mode):
    if mode == "stop":
        raw = native.read(proof.FORMAL_CONTRACT)
        native.require(native.digest(raw) == proof.FORMAL_CONTRACT_SHA, "forensic contract differs")
        c = json.loads(raw)
        commit = proof.git("rev-parse", "HEAD").decode().strip()
    else:
        c = proof.frozen()
        commit = proof.release(c)
    output = proof.OUTPUT
    roots = tuple(Path(c["e3"][key]) for key in ("evidence_root", "evidence_backup"))
    opened = proof.pair(roots[0], "ledger-open.json")
    if mode == "complete":
        decision = proof.terminal(c, commit)
        returned_ms = decision["terminal_returned_ms"]
        progress = {"producer_references": 18, "producer_queries": 401, "audited_rows": 419}
        status = "COMPLETE_INDEPENDENT_REVIEW"
        first = None
    elif mode == "stop":
        returned_ms, original_path, error = first_platform_stop(output, c, commit)
        first = {"source": original_path, "error": error, "original_return_ms": returned_ms}
        decision = {"complete_method": "INDETERMINATE", "learned_half_gain": "INDETERMINATE"}
        producer = output / "roles" / proof.P / "rows" / "row-costs"
        audited = output / "roles" / proof.A / "rows" / "audit-costs"
        progress = {
            "producer_references": len(list(producer.glob("reference-*.json"))),
            "producer_queries": len(list(producer.glob("query-*.json"))),
            "audited_rows": len(list(audited.glob("*.json"))),
        }
        status = "STOP_PROCESS"
    else:
        raise ValueError("unregistered terminal classification")
    native.require(
        type(returned_ms) is int and returned_ms <= time.time_ns() // 1000000,
        "invalid platform endpoint",
    )
    caps = c["fee_verification"]["cap_ms"]
    native.require(
        opened["caps_ms"] == caps
        and all(type(v) is int for v in caps.values())
        and all(opened["opening_charge_ms"][k] == 0 for k in caps),
        "opening balances or integer caps differ",
    )
    charged = dict.fromkeys(caps, 0)
    rel = proof.pair(roots[0], "release.json")
    native.require(
        rel["commit"] == commit and rel["contract_sha256"] == proof.FORMAL_CONTRACT_SHA,
        "public charge release differs",
    )
    charged.update(proof.public_accounts(c, roots[0], rel))
    journal = output / "journal"
    charged["B_FULL"] = caps["B_FULL"]
    c_started = (journal / (proof.P + "-reserve")).is_dir()
    if c_started:
        charged["C_shared_FULL"] = caps["C_shared_FULL"]
        charged["C_archive_FULL"] = caps["C_archive_FULL"]
    for role, name in ((proof.P, "C_producer_FULL"), (proof.A, "C_independent_FULL")):
        if (output / "roles" / role / "quota.json").exists():
            charged[name] = caps[name]
    inventory = archive_run(output, *roots, proof.FORMAL_ATTEMPT)
    lease = existing_lease(c, output)
    if mode == "complete":
        native.require(lease["state"] == "RELEASED", "missing successful E1 lease release")
    ledger = {
        "attempt": proof.FORMAL_ATTEMPT,
        "commit": commit,
        "contract_sha256": proof.FORMAL_CONTRACT_SHA,
        "charged_ms": charged,
        "caps_ms": caps,
        "current_charge_ms": sum(charged.values()),
        "unused_closed_ms": {k: caps[k] - v for k, v in charged.items()},
        "exact_known_floor_decimal_seconds": str(
            Decimal(opened["known_start_decimal_seconds"]) + Decimal(sum(charged.values())) / 1000
        ),
        "historical_unpriced": opened["unpriced"],
        "lease": lease,
        "progress": progress,
        "original_return_ms": returned_ms,
        "first_error": first,
        "stopped_role_evidence": {r: stopped_role(output, r) for r in (proof.B, proof.P, proof.A)}
        if mode == "stop"
        else {},
        "two_copy_run": {k: v for k, v in inventory.items() if k != "observed_seconds"},
        "status": status,
    }
    ledger_sha = pair_record(roots, "formal-closed-ledger.json", ledger)
    decision_sha = pair_record(roots, "formal-independent-outcome.json", decision)
    pair_record(
        roots,
        "formal-closed-handoff.json",
        {
            "status": status,
            "commit": commit,
            "contract_sha256": proof.FORMAL_CONTRACT_SHA,
            "ledger_sha256": ledger_sha,
            "independent_outcome_sha256": decision_sha,
            "first_error": first,
            "progress": progress,
            "lease": lease,
            "next": "independent evidence and publication only",
            "new_sample_opens": 0,
        },
    )
    controls = archive_controls(roots, inventory["archive_tree"])
    control_sha = pair_record(roots, "formal-control-index.json", controls)
    elapsed_ms = time.time_ns() // 1000000 - returned_ms
    return {
        "status": "PASS_ARCHIVE"
        if not c_started or elapsed_ms <= caps["C_archive_FULL"]
        else "STOP_ARCHIVE_CLOCK",
        "original_return_ms": returned_ms,
        "through_verified_last_control_ms": elapsed_ms,
        "through_verified_last_control_seconds": elapsed_ms / 1000,
        "ledger_sha256": ledger_sha,
        "formal_result_status": status,
        "control_index_sha256": control_sha,
        "run_index_sha256": inventory["index_sha256"],
        "progress": progress,
    }


if __name__ == "__main__":
    result = close(sys.argv[1])
    print(json.dumps(result, allow_nan=False), flush=True)
    raise SystemExit(0 if result["status"] == "PASS_ARCHIVE" else 1)
