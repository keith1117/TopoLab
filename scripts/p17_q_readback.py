"""Rebuild disjoint clocks and independently examine raw Q results at the role boundary."""

import time
from pathlib import Path

import p17_e5_native as n
import p17_e5_pressure as pressure
import p17_q_rows as rows
from p17_e5_selector import choose_worker

NS = 10**9


def disjoint(clock, receipt, packet, line):
    begin, end = clock["start_ns"], clock["end_ns"]
    full = clock["kind"] == "Y"
    if full:
        ready = round(packet["worker_ready_monotonic_seconds"] * NS)
        done = round(line["worker_result_ready_monotonic_seconds"] * NS)
    else:
        ready, done = line["ready_ns"], line["finished_ns"]
    start = round(receipt["start"] * NS)
    wait = round(receipt["wait4_return_monotonic_seconds"] * NS)
    closed = round(receipt["end"] * NS)
    n.require(begin <= start <= ready <= done <= wait <= closed <= end, "worker clock order")
    n.require(end - begin == clock["wall_ns"] == clock["charged_ns"] - NS, "fixed fee")
    ns = dict(
        pre=start - begin,
        cold=ready - start,
        input=0,
        model=0,
        project=0,
        solve=0,
        polish=0,
        verify=0,
        emit=0,
        exit=wait - done,
        close=closed - wait,
        write=end - closed,
    )
    events = line["e5_clocks_ns"]
    keys = []
    cursor = ready
    opens = []
    fallback = round(packet["fallback_seconds"] * NS)
    repeat = False
    nested = 0
    for tag, lo, hi in events:
        n.require(type(lo) is type(hi) is int and ready <= lo <= hi <= done, "event range")
        if tag == "open":
            opens.append((lo, hi))
            continue
        n.require(
            tag in ("input", "weights", "predict", "project", "solve", "polish", "verify", "emit")
            and lo >= cursor,
            "event name or overlap",
        )
        cursor = hi
        if tag == "project" and tag in keys:
            repeat = True
        keys.append(tag)
        if repeat and tag != "emit":
            nested += hi - lo
        else:
            ns["model" if tag in ("weights", "predict") else tag] += hi - lo
    expected = ["input"]
    if full:
        expected.extend(["weights", "predict"])
    expected.extend(["project", "solve"])
    if packet["branch"] != "y_midplane":
        expected.append("polish")
        if not packet["fallback_triggered"]:
            expected.append("verify")
    if packet["fallback_triggered"]:
        expected.extend(["project", "solve"])
        if packet["fallback"]["outcome"] == "TERMINAL_FOR_INDEPENDENT_REVIEW":
            expected.append("verify")
    expected.append("emit")
    n.require(
        keys == expected
        and len(opens) == int(full)
        and nested <= fallback
        and (fallback > 0) == packet["fallback_triggered"],
        "incomplete or duplicated worker computation",
    )
    for x, y in opens:
        n.require(
            any(t == "predict" and u <= x <= y <= v for t, u, v in events), "unbound library load"
        )
    ns["fallback"] = fallback
    ns["other"] = end - begin - sum(ns.values())
    n.require(
        all(type(t) is int and t >= 0 for t in ns.values())
        and sum(ns.values()) == clock["wall_ns"],
        "timing residual",
    )
    ns.update(guard=clock["guard_ns"], selector=clock["selector_ns"])
    n.require(
        ns["guard"] + ns["selector"] <= ns["pre"] and ns["guard"] > 0 and ns["selector"] >= 0,
        "admission or selector outside query",
    )
    return ns


def normalized(packet):
    keys = {
        "first_attempt_seconds",
        "fallback_seconds",
        "parameter_sha256",
        "weight_sha256",
        "selected_weight_identity",
        "weight_loads",
        "worker_ready_monotonic_seconds",
        "problem_sha256",
    }
    return n.digest(n.canonical({k: v for k, v in packet.items() if k not in keys}))


def compare_guard(guard, first, last, paid, prior, total, limit):
    n.require(
        guard["ok"] and guard["flags"] == pressure.pressure_flags(guard["entry"], *prior),
        "guard trigger",
    )
    windows = guard["windows"]
    n.require(
        bool(guard["flags"]) == bool(windows)
        and len(windows) <= 30
        and total + len(windows) <= limit,
        "guard count",
    )
    cur = guard["entry"]
    good = 0
    for item in windows:
        n.require(
            good < 2 and item["stable"] == pressure.stable(cur, item["after"]),
            "invalid host recovery",
        )
        good = good + 1 if item["stable"] else 0
        cur = item["after"]
    n.require(
        (not windows or good == 2)
        and paid["start_ns"]
        <= guard["entry"]["mono_ns"]
        <= cur["mono_ns"]
        <= first["mono_ns"]
        <= last["mono_ns"]
        <= paid["end_ns"]
        and first["mono_ns"] - guard["entry"]["mono_ns"] <= paid["guard_ns"],
        "host wait clock",
    )
    return total + len(windows)


def inspect(folder, scope, material, full, worker, bundle):
    case, seed, source, receipt, _ = material
    bound = n.packet(folder / "binding.json")
    method = f"Y/{seed}"
    private = Path(bound["private"])
    n.require(
        not private.exists()
        and private.parent == Path("/private/tmp")
        and private.name.startswith("topolab-q-arm-"),
        "unreleased temporary data",
    )
    cmd, _, profile = rows.launch_spec(full, worker, method, private, folder, bundle)
    payload = (
        n.canonical(case.problem.model_dump(mode="json")),
        source,
        n.canonical(receipt["model"] if full else rows.meta(case, seed, source)),
    )
    n.require(
        bound
        == dict(
            scope=scope,
            method=method,
            case_id=case.case_id,
            worker=worker,
            full=full,
            source=receipt,
            private=str(private),
            profile=n.digest(profile),
            inputs=[n.digest(b) for b in payload],
        )
        and n.read(folder / "role.sb") == profile,
        "unverified worker permissions",
    )
    obs = n.audit_observation(folder)
    n.require(obs["argv"] == cmd and obs["cwd"] == str(private / "tmp"), "actual worker command")
    p, line, side, size = rows.read_packet(folder, obs)
    n.require(
        p["method"] == method
        and p["case_id"] == case.case_id
        and p["seed"] == seed
        and p["role"] == "candidate",
        "row identity",
    )
    if full:
        model = receipt["model"]
        n.require(
            p["selected_weight_identity"] == model
            and p["parameter_sha256"] == model["parameter_sha256"]
            and p["weight_sha256"] == model["checkpoint_sha256"] == n.digest(source)
            and p["weight_loads"] == 1
            and p["problem_sha256"] == receipt["problem_sha256"]
            and line["schema"] == p["schema"],
            "model identity",
        )
    else:
        n.require(
            line["schema"] == "topolab.e5.q.worker.v1"
            and p["initialization"]["raw_sha256"] == receipt["raw_sha256"] == n.digest(source),
            "pre-projection replay identity",
        )
    return p, line, side, size, obs


def review(batch, directory, out, archive, bundle, scope, checkpoint):
    import numpy as np
    from p17_q_audit import verify

    from topolab.y_midplane import uses_y_midplane

    public = batch != "producer"
    n.require(public == (archive is None), "wrong review scope")
    labels = rows.activity_labels(batch)
    prior = (None, None)
    previous = total = polls = production_paid = audit_paid = 0
    pairs = []
    pending = {}
    reviewed = []
    for ix, (label, kind) in enumerate(labels):
        checkpoint()
        before = time.monotonic_ns()
        n.put(out / f"start-{ix:03}.json", dict(index=ix, start_ns=before))
        full = kind == "Y"
        if public:
            material = rows.public_source(
                rows.ROOT.parent / "public", label, full=full, audit=not full
            )
        else:
            material = archive.next(ix)
        case, seed, blob, receipt, ref = material
        worker = choose_worker(f"Y/{seed}", case.problem, uses_y_midplane)
        folder = directory / "rows" / f"{ix:03}"
        packet, line, side, size, obs = inspect(folder, scope, material, full, worker, bundle)
        paid = n.packet(folder / "clock.json")
        n.require(
            (paid["label"], paid["kind"], paid["index"]) == (label, kind, ix)
            and paid["output_bytes"] == size
            and paid["start_ns"] >= previous
            and n.packet(folder / "started.json")
            == dict(index=ix, label=label, kind=kind, start_ns=paid["start_ns"]),
            "closed ordinal or byte count",
        )
        previous = paid["end_ns"]
        production_paid += paid["charged_ns"]
        first, last = paid["first"], paid["last"]
        polls = compare_guard(
            n.packet(folder / "guard.json"), first, last, paid, prior, polls, 45 if public else 240
        )
        prior = first, last
        delivered = dict(
            scope=scope,
            worker=worker,
            index=ix,
            kind=kind,
            packet=packet,
            packet_sha256=line["row_sha256"],
            exit_sha256=n.digest(n.read(folder / "exit.json")),
        )
        n.require(
            n.read(folder / "delivery.json", rows.CAP) == n.canonical(delivered),
            "changed compact receipt",
        )
        ns = disjoint(paid, obs, packet, line)
        row = dict(
            case_id=case.case_id,
            seed=seed,
            branch=packet["branch"],
            raw_sha256=packet["initialization"]["raw_sha256"],
            packet_numerical_sha256=normalized(packet),
            fallback=packet["fallback_triggered"],
            wall_ns=paid["wall_ns"],
            output_bytes=size,
            ns=ns,
            **packet["measured_operations"],
        )
        detail = None
        if not full:
            raw = np.frombuffer(blob, dtype="<f4").reshape(
                1, *reversed(case.problem.mesh.element_counts)
            )
            detail = verify(case, seed, raw, packet, side, ref, checkpoint)
            n.require(
                detail["raw_sha256"] == row["raw_sha256"]
                and detail["measured_operations"] == packet["measured_operations"],
                "independent row disagreement",
            )
            row.update(
                first_ratio=detail["first_ratio"],
                converged=detail["first_converged"],
                first_volume_error=detail["first_volume_error"],
                audited=True,
                fallback_passed=detail["fallback_passed"],
                alpha=detail["alpha"],
                polish_updates=detail["polish_updates"],
            )
            if not public:
                n.require(
                    (row["branch"] == "y_midplane") == (receipt["layout"]["route"] == "half"),
                    "historical route",
                )
            total += detail["independent_FEM"]
            reviewed.append(row)
        if public:
            pending[kind] = row
            if ix % 2:
                y, r = pending["Y"], pending["R"]
                n.require(
                    all(
                        y[k] == r[k]
                        for k in (
                            "case_id",
                            "seed",
                            "branch",
                            "fallback",
                            "raw_sha256",
                            "packet_numerical_sha256",
                            "OC_updates",
                            "full_FEM",
                            "half_FEM",
                        )
                    )
                    and not r["fallback"],
                    "calibration is not paired",
                )
                y = dict(y, alpha=r["alpha"], polish_updates=r["polish_updates"])
                pairs.append(
                    dict(
                        id=f"{batch}-{label}",
                        stratum=rows.ROUTES[label],
                        order=labels[ix - 1][1] + kind,
                        full=y,
                        replay=r,
                    )
                )
                pending = {}
        result = dict(
            index=ix,
            source=receipt,
            row=row,
            packet=line["row_sha256"],
            worker_exit=obs["exit"],
            wait_status=obs["wait_status"],
            physics=detail,
        )
        n.put(out / f"verified-{ix:03}.json", result)
        end = time.monotonic_ns()
        charge = end - before + NS
        audit_paid += charge
        n.put(
            out / f"fee-{ix:03}.json",
            dict(
                index=ix,
                end_ns=end,
                start_ns=before,
                charged_ns=charge,
                receipt=n.digest(n.read(out / f"verified-{ix:03}.json")),
            ),
        )
        checkpoint()
        print("verified", ix, total, flush=True)
    production = n.packet(directory / "result.json")["result"]
    n.require(
        production["paid_ns"] == production_paid and production["count"] == len(labels),
        "reviewed production total differs from its row receipts",
    )
    reference = archive.finish() if archive else None
    n.require(
        not pending
        and 0 < total <= 48 * len(reviewed)
        and len(reviewed) == (len(labels) // 2 if public else 54),
        "missing review",
    )
    n.put(out / "reviewed.json", dict(rows=reviewed))
    if public:
        n.put(out / "calibration.json", dict(pairs=pairs))
    return dict(
        count=len(labels),
        replays=len(reviewed),
        pairs=len(pairs),
        independent_FEM=total,
        custody=reference,
        paid_ns=audit_paid,
        production_paid_ns=production_paid,
        guard_windows=polls,
    )
