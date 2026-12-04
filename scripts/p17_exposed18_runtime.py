"""One formal E1 B, one C producer, one independent C auditor, each on a fresh reservation."""

import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
import p17_exposed18_native as n  # noqa: E402
import p17_exposed18_receipts as proof  # noqa: E402

B, P, A = proof.ROLES


def start_record(role, action):
    return n.packet(proof.OUTPUT / "journal" / f"{role}-{action}" / "start.json")


def check_start(c, commit, role, action):
    header = start_record(role, action)
    expected = c["e3"]["producer_caller" if role == P else "independent_caller"]
    n.require(
        header["author"] == expected
        and header["cwd"] == str(ROOT)
        and header["contract_sha256"] == proof.FORMAL_CONTRACT_SHA
        and header["commit"] == commit
        and header["cmd"] == proof.request_cmd(role, action)
        and header["role"] == role
        and header["action"] == action,
        "unregistered operation or caller",
    )
    return header


def budget_deadline(c, role, action):
    now_ms = time.time_ns() // 1000000
    if role == B:
        mark = start_record(B, "run")["first_ms"]
        allowance_ms = 170000 - (now_ms - mark)
    elif action == "run":
        mark = start_record(role, "run")["first_ms"]
        allowance_ms = 1000 * (c["roles"][role]["FULL_seconds"] - 419 - 10) - (now_ms - mark)
    else:
        shared = proof.shared_account(c, start_record(role, action)["commit"], now_ms)
        allowance_ms = 240000 - shared["charge_ms"]
    n.require(allowance_ms > 0, "no budget for the registered operation")
    return time.monotonic() + allowance_ms / 1000


def storage(c):
    # The 12 GiB preregistered working-space minimum applies with room to retain two archives.
    free = {}
    for path in (proof.OUTPUT, Path(c["e3"]["evidence_root"]), Path(c["e3"]["evidence_backup"])):
        dev = path.stat().st_dev
        free.setdefault(dev, [shutil.disk_usage(path).free, 0])
        free[dev][1] += c["scientific_available_bytes_min"]
    n.require(
        all(available >= need for available, need in free.values()),
        "insufficient co-resident work and dual-archive volume capacity",
    )
    return {str(dev): facts for dev, facts in free.items()}


def payload(c, commit, role, directory):
    import p17_m2_scientific_orchestration as old

    if role == B:
        result = old.public_preflight(directory / "public-fixture")
    else:
        import p17_exposed18_reader as readers
        import torch
        from p17_exposed18_writer import scientific_writer

        torch.set_num_threads(1)
        torch.set_num_interop_threads(8)
        n.require(
            {"intraop": torch.get_num_threads(), "interop": torch.get_num_interop_threads()}
            == c["runtime"]["torch_threads_policy"],
            "runtime Torch thread policy differs",
        )
        grant = readers.grant(c, commit, role)
        lease = grant.acquire_reader(role)
        n.put(
            directory / "lease-acquired.json",
            {
                "role": role,
                "commit": commit,
                "contract_sha256": proof.FORMAL_CONTRACT_SHA,
                "path": lease.path,
                "state": lease.state,
            },
        )
        consumer = readers.verified.VerifiedAcquisitionInput(grant, role, reader_lease=lease)
        try:
            deadline = budget_deadline(c, role, "run")

            def checkpoint():
                n.require(
                    time.monotonic() < deadline and n.self_rss() <= n.LIMIT,
                    "role clock or RSS exceeds cap",
                )

            writer = scientific_writer(directory, role, c["output_caps"][role])
            if role == P:
                import p17_exposed18_arm_runtime as arms
                import p17_exposed18_producer as producer

                runner = arms.isolated_runner(
                    directory / "rows", proof.FORMAL_CONTRACT_SHA, commit, deadline, writer=writer
                )
                result = producer.produce(
                    c,
                    consumer,
                    contract_sha256=proof.FORMAL_CONTRACT_SHA,
                    checkpoint=checkpoint,
                    writer=writer,
                    role_root=directory,
                    run_candidate=runner,
                )
            else:
                import p17_exposed18_independent as auditor

                accepted = proof.role_return(c, commit, P, ack=True)
                result = auditor.audit_panel(
                    c,
                    consumer,
                    contract_sha256=proof.FORMAL_CONTRACT_SHA,
                    checkpoint=checkpoint,
                    writer=writer,
                    producer_root=proof.controlled_root(P) / "rows",
                    producer_return=accepted,
                )
            checkpoint()
            result["torch_threads"] = c["runtime"]["torch_threads_policy"]
            result["output_inventory"] = writer.closed_inventory()
        except BaseException as exc:
            n.put(
                directory / "held-reader-stop.json",
                dict(
                    role=role,
                    reason=str(exc),
                    error_type=type(exc).__name__,
                    reader_path=lease.path,
                    state=lease.state,
                    failed_member=consumer.failure,
                    contract_sha256=proof.FORMAL_CONTRACT_SHA,
                ),
            )
            raise
    raw = n.canonical(result)
    n.write_new(directory / "result.json", raw)
    return dict(result_sha256=n.digest(raw))


def child(role, action):
    c = proof.frozen()
    commit = proof.release(c)
    root = proof.controlled_root(role)
    outer_action = "run" if action == "payload" else action.removesuffix("-child")
    check_start(c, commit, role, outer_action)
    launch = n.packet(root / ("native" if action == "payload" else outer_action) / "dispatch.json")
    n.require(
        launch["observer_pid"] == os.getppid()
        and launch["argv"] == proof.argv(role, action)
        and launch["cwd"] == str(ROOT)
        and sys.orig_argv == [c["runtime"]["python_startup_entry"], *launch["argv"][1:]],
        "actual observed parent/role start differs",
    )
    if action == "payload":
        if role != B:
            reserved, _, _, _, _ = proof.helper_return(c, commit, role, "reserve")
            n.require(
                reserved["quota_state"] == "CONSUMED_BEFORE_PAYLOAD",
                "fresh successful reservation required",
            )
        result = payload(c, commit, role, root)
    elif action == "reserve-child":
        n.require(role in (A, P), "separate C reservation required")
        b = proof.b_admission(c, commit)
        if role == A:
            proof.role_return(c, commit, P, ack=True)
        result = dict(
            quota_state="CONSUMED_BEFORE_PAYLOAD", B_sha256=b["raw_sha256"], capacity=storage(c)
        )
        n.put(
            root / "quota.json",
            {
                **result,
                "role": role,
                "commit": commit,
                "contract_sha256": proof.FORMAL_CONTRACT_SHA,
            },
        )
    elif action == "verify-child" and role == B:
        observation, raw, _, _, _ = proof.observed_payload(c, commit, B)
        proof.b_cases(root)
        result = dict(
            status="PASS_PREFLIGHT_RSS_EXIT_EMPIRICAL",
            result_sha256=n.digest(raw),
            input_version=c["input_version_id"],
            plan_sha256=c["acquisition"]["plan_sha256"],
            native_observer_sha256=n.digest(n.canonical(observation)),
            verifier_self_rss=n.self_rss(),
            fixture_exits=[0, 7, -15],
        )
    elif action == "gate-child":
        result = proof.gate_packet(c, commit, role)
    elif action == "ack-child" and role in (P, A):
        import p17_exposed18_reader as reader

        checked = proof.role_return(c, commit, role)
        result = reader.acknowledge(c, commit, role, checked)
    elif action == "verify-child" and role == A:
        producer = proof.role_return(c, commit, P, ack=True)
        auditor = proof.role_return(c, commit, A, ack=True)
        decision = json.loads(auditor.command_log)["result"]["decision"]
        result = dict(
            status="COMPLETE_EXPOSED_C_NUMERICAL_REVIEW",
            decision_sha256=n.digest(n.canonical(decision)),
            producer_original_sha256=producer.proof["raw_sha256"],
            audit_original_sha256=auditor.proof["raw_sha256"],
        )
    else:
        raise ValueError("role/action not registered")
    return {
        **result,
        "contract_sha256": proof.FORMAL_CONTRACT_SHA,
        "commit": commit,
        "role": role,
        "action": outer_action,
    }


def run(role, action):
    if action.endswith("-child") or action == "payload":
        return child(role, action)
    c = proof.frozen()
    commit = proof.release(c)
    check_start(c, commit, role, action)
    root = proof.controlled_root(role)
    if (role, action) == (B, "run") or (role in (P, A) and action == "reserve"):
        if role == B:
            (proof.OUTPUT / "roles").mkdir(mode=0o700)
        else:
            # Consume a reservation only after the true B clock and prior lease are checked.
            proof.b_admission(c, commit)
            if role == A:
                proof.role_return(c, commit, P, ack=True)
        root.mkdir(mode=0o700)
        if role == B:
            n.put(
                root / "quota.json",
                dict(
                    role=role,
                    commit=commit,
                    contract_sha256=proof.FORMAL_CONTRACT_SHA,
                    quota_state="CONSUMED_BEFORE_PAYLOAD",
                ),
            )
    if (
        role not in proof.ROLES
        or action
        not in (
            ("run", "verify", "gate") if role == B else ("reserve", "run", "ack", "verify", "gate")
        )
        or (role == P and action in ("verify", "gate"))
    ):
        raise ValueError("unregistered outer role action")
    if action == "run" and role in (P, A):
        proof.helper_return(c, commit, role, "reserve")
        proof.shared_account(c, commit, time.time_ns() // 1000000)
    directory = root / ("native" if action == "run" else action)
    directory.mkdir(mode=0o700)
    status = n.observe(
        proof.argv(role, "payload" if action == "run" else action + "-child"),
        cwd=ROOT,
        env={**os.environ, **n.THREADS},
        directory=directory,
        deadline=budget_deadline(c, role, action),
        family=True,
        max_members=9,
    )
    n.require(
        status["exit"] == 0 and status["interruption"] is None,
        f"{role}/{action} stopped; original in {directory}",
    )
    n.audit_observation(directory)
    inner = n.packet(directory / "stdout")
    n.require(
        inner["commit"] == commit
        and inner["contract_sha256"] == proof.FORMAL_CONTRACT_SHA
        and inner["role"] == role
        and inner["action"] == action,
        "inner original binding differs",
    )
    if action == "run":
        return {
            **inner,
            "native_sha256": n.digest(n.canonical(status)),
            "native_pid": status["pid"],
        }
    return {
        **inner,
        "helper_native_sha256": n.digest(n.canonical(status)),
        "helper_native_seconds": status["end"] - status["start"],
        "helper_native_ms": proof.native_duration_ms(status["end"] - status["start"]),
    }


def main():
    os.umask(0o077)
    if len(sys.argv) != 3 or not (sys.flags.isolated and sys.dont_write_bytecode):
        raise ValueError("registered isolated actor entry required")
    value = run(sys.argv[1], sys.argv[2])
    sys.stdout.buffer.write(n.canonical(value))
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
