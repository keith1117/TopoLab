"""Reconstruct formal admission and resource decisions from journaled platform returns."""

import hashlib
import json
import math
import platform
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

import p17_exposed18_native as n

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs/planning/p17_y_midplane_exposed18_e2_contract.json"
CONTRACT_SHA = "76f42976df70502dbb1d91f52e80c456b3f96ea5b686425cba02fde1bf027605"
PUBLIC_REGISTRATION = ROOT / "docs/planning/p17_y_midplane_exposed18_e2_public_registration.json"
PUBLIC_REGISTRATION_SHA = "3f7ce3c4935f765f21c1effe674873f812867562bb654102c0416b1dfcd1e73e"
ATTEMPT = "p17-y-midplane-exposed18-20261204-e2"
B = "resource-preflight"
P = "scientific-producer"
A = "scientific-auditor"
ROLES = (B, P, A)
# The archived E2 public lane still imports the names above. The formal entry only
# admits the new session below.
FORMAL_CONTRACT = ROOT / "docs/planning/p17_y_midplane_exposed18_e3_contract.json"
FORMAL_CONTRACT_SHA = "f46fc0113f4c6857d991599872569f57fff6e5b69f56f2d89d044fbdefb6c36b"
FORMAL_PUBLIC_REGISTRATION = (
    ROOT / "docs/planning/p17_y_midplane_exposed18_e3_public_registration.json"
)
FORMAL_PUBLIC_REGISTRATION_SHA = "e88c08d69e2d0dd9a2e2b6df5458f8230426a24cf0f2386ed91e7640e0a4da8a"
FORMAL_ATTEMPT = "p17-y-midplane-exposed18-20261204-e3"
OUTPUT = Path("/private/tmp/topolab-exposed18-output-e3")
ENTRY = ROOT / "scripts/p17_exposed18_runtime.py"


def argv(role, action):
    n.require(
        role in ROLES
        and action
        in (
            "reserve",
            "run",
            "payload",
            "verify",
            "ack",
            "gate",
            "gate-child",
            "reserve-child",
            "verify-child",
            "ack-child",
        ),
        "unregistered role operation",
    )
    return [str(ROOT / ".venv/bin/python"), "-I", "-B", str(ENTRY), role, action]


def request_cmd(role, action):
    return "exec " + shlex.join(["env", *(f"{k}=1" for k in n.THREADS), *argv(role, action)])


def git(*args):
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *args], cwd=ROOT)


def pair(root, name, expected=None):
    a, b = root / name, root.with_name(root.name + "-backup") / name
    raw, copy = n.read(a, 32 * 1024**2), n.read(b, 32 * 1024**2)
    first, second = a.lstat(), b.lstat()
    n.require(
        raw == copy
        and (first.st_dev, first.st_ino) != (second.st_dev, second.st_ino)
        and (not expected or n.digest(raw) == expected),
        "sealed originals differ: " + name,
    )
    return json.loads(raw)


def public_registration():
    raw = n.read(PUBLIC_REGISTRATION)
    n.require(n.digest(raw) == PUBLIC_REGISTRATION_SHA, "public observer registration differs")
    registered = json.loads(raw)
    n.require(
        registered["contract_sha256"] == CONTRACT_SHA and registered["attempt"] == ATTEMPT,
        "public observer registration belongs to a different contract",
    )
    return registered


def public_original(evidence, stage, commit):
    limits = public_registration()["per_stage"]
    original = pair(evidence, f"public-{stage}-original.json")
    chain = original["chain"]
    final = chain[-1]["result"]
    stdout = original["raw_combined_output"]
    status = json.loads(stdout)
    seconds = (original["return_ms"] - original["start_ms"]) / 1000
    count = status["native_dispatches"]
    n.require(
        original["stage"] == stage
        and original["commit"] == status["commit"] == commit
        and original["contract_sha256"] == status["contract_sha256"] == CONTRACT_SHA
        and original["exit_code"] == final["exit_code"] == 0
        and final.get("session_id") is None
        and stdout == "".join(part["result"]["output"] for part in chain)
        and status["status"] == "PASS_PUBLIC_REAL_ENTRY"
        and type(count) is int
        and count == limits["max_native_dispatches"]
        and 0 < seconds == original["elapsed_seconds"]
        and seconds + limits["native_launch_surcharge_seconds"] * count
        <= limits["budget_billed_seconds"],
        "public original, dispatch count, or caller clock differs",
    )
    pair(evidence, f"public-{stage}/complete.json", status["complete_sha256"])
    return seconds + limits["native_launch_surcharge_seconds"] * count


def native_duration_ms(seconds):
    """Budget a sub-millisecond native interval upward, retaining the original separately."""
    n.require(
        type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0,
        "invalid native interval",
    )
    return math.ceil(seconds * 1000)


def frozen():
    import p17_m2_scientific_orchestration as old

    raw = n.read(FORMAL_CONTRACT, 8 * 1024**2)
    c = json.loads(raw)
    n.require(
        n.digest(raw) == FORMAL_CONTRACT_SHA
        and c["attempt_id"] == FORMAL_ATTEMPT
        and Path.cwd() == ROOT == Path(c["e3"]["runtime_root"])
        and platform.system() == "Darwin"
        and platform.machine() == "arm64"
        and subprocess.check_output(
            ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
        == "Apple M2",
        "formal contract, checkout or native host differs",
    )
    n.require(old.scientific_runtime() == c["runtime"], "locked native runtime differs")
    return c


def public_release_transcript(evidence, stage, checkout, original, intent):
    """Reconstruct the independent stdout and caller wall milliseconds from all chunks."""
    chain = original["chain"]
    n.require(isinstance(chain, list) and 1 <= len(chain) <= 4096, "incomplete public transcript")
    words = [
        "exec",
        "env",
        *(f"{k}=1" for k in n.THREADS),
        str(checkout / ".venv/bin/python"),
        "-I",
        "-B",
        str(checkout / "scripts/p17_exposed18_fee_release.py"),
        stage,
    ]
    start = original["start_ms"]
    n.require(type(start) is int and start >= 0 and start == intent["start"], "public start clock")
    session = None
    previous = start
    chunks = []
    for i, row in enumerate(chain):
        args, result = row["args"], row["result"]
        n.require(
            row == pair(evidence, f"public-{stage}-return-{i + 1:03}.json")
            and type(row["t"]) is int
            and type(row["last"]) is int
            and previous <= row["t"] <= row["last"],
            "public original chunk or clock differs",
        )
        if i == 0:
            n.require(
                row["method"] == "exec_command"
                and args == intent["request"]
                and args["cmd"] == shlex.join(words)
                and args["workdir"] == str(checkout)
                and args["sandbox_permissions"] == "require_escalated",
                "unregistered public verifier command or checkout",
            )
        else:
            n.require(
                row["method"] == "write_stdin"
                and type(args["session_id"]) is int
                and args["session_id"] == session
                and args["chars"] == "",
                "public verifier poll differs",
            )
        if i == len(chain) - 1:
            n.require(
                type(result.get("exit_code")) is int
                and result["exit_code"] == 0
                and result.get("session_id") is None,
                "required independent original exit 0 missing",
            )
        else:
            next_session = result.get("session_id")
            n.require(
                result.get("exit_code") is None
                and type(next_session) is int
                and (session is None or session == next_session),
                "invalid public session",
            )
            session = next_session
        previous = row["last"]
        chunks.append(result["output"])
    raw = "".join(chunks)
    n.require(
        type(original["exit_code"]) is int
        and original["exit_code"] == 0
        and type(original["return_ms"]) is int
        and original["return_ms"] == previous
        and raw == original["raw_combined_output"],
        "public exit, caller end or complete stdout differs",
    )
    return json.loads(raw), previous - start


def public_release_charge(c, evidence, stage, commit, preceding_ms, original_sha, sign_sha):
    from p17_exposed18_public_fees import verify_public_total, verify_stage_fee

    prefix = "public-" + stage
    signed = pair(evidence, f"independent-public-{stage}.json", sign_sha)
    original = pair(evidence, prefix + "-original.json", original_sha)
    account = pair(evidence, prefix + "-account.json", signed["public_account_sha256"])
    intent = pair(evidence, prefix + "-intent.json")
    checkout = (
        Path(c["e3"]["runtime_root"])
        if stage == "exact"
        else Path("/private/tmp/topolab-exposed18-dev-e3")
    )
    report, wall_ms = public_release_transcript(evidence, stage, checkout, original, intent)
    author = c["e3"]["independent_caller"]
    binding = dict(stage=stage, commit=commit, contract_sha256=FORMAL_CONTRACT_SHA, author=author)
    boundaries = report["fee_boundaries"]
    n.require(
        all(
            all(record[k] == v for k, v in binding.items())
            for record in (original, intent, account, report)
        )
        and report["status"] == f"PASS_PUBLIC_{stage.upper()}_REAL_ENTRY"
        and report["B1_plan_sha256"] == c["acquisition"]["plan_sha256"]
        and report["input_version_id"] == c["input_version_id"]
        and report["public_registration_sha256"] == FORMAL_PUBLIC_REGISTRATION_SHA
        and report["e2_fee_replay"]["total_fee_ms"] == 336229
        and report["e2_fee_replay"]["stages"]["candidate"]["fee_ms"] == 156398
        and report["e2_fee_replay"]["stages"]["exact"]["fee_ms"] == 179831
        and report["e2_fee_replay"]["stages"]["exact"]["operator_binary64_hex"]
        == "0x1.67a978d4fdf3cp+7"
        and all(
            report["e2_originals"][prior]["original_sha256"]
            == c["predecessor"]["evidence_sha256"][f"public-{prior}-original.json"]
            and set(report["e2_originals"][prior]["controls"])
            == {"normal", "output-overrun", "group-denied"}
            for prior in ("candidate", "exact")
        )
        and boundaries["e2_exact_integer"] == {"decision": "ACCEPT", "fee_ms": 179831}
        and boundaries["stage_at_cap"] == {"decision": "ACCEPT", "fee_ms": 240000}
        and all(
            boundaries[name]["decision"] == "REJECT" and boundaries[name]["recorded_ms"] == value
            for name, value in (
                ("stage_above_cap", 240001),
                ("ledger_plus_one_ms", 179832),
                ("ledger_minus_one_ms", 179830),
            )
        )
        and boundaries["public_total_at_cap_ms"] == 480000
        and report["historical_independent_exit"] == 1
        and report["prior_unused_balance_carried_ms"] == 0
        and 0 < report["peak_rss_bytes"] <= n.LIMIT,
        "public review bindings, historical evidence or fees differ",
    )
    plan = c["fee_verification"]
    cap_ms = plan["cap_ms"]["public_" + stage + "_actual"]
    fee_ms = verify_stage_fee(
        original["start_ms"],
        original["return_ms"],
        1,
        plan["native_launch_ms"],
        account["fee_ms"],
        cap_ms,
    )
    total_ms = verify_public_total(
        (preceding_ms, fee_ms), account["public_total_ms"], plan["public_combined_cap_ms"]
    )
    measures = dict(
        start_ms=original["start_ms"],
        observed_return_ms=original["return_ms"],
        original_exit=0,
        native_dispatches=1,
        wall_ms=wall_ms,
        fee_ms=fee_ms,
        stage_cap_ms=cap_ms,
        combined_cap_ms=plan["public_combined_cap_ms"],
        public_total_ms=total_ms,
    )
    n.require(
        all(type(account[k]) is int and account[k] == v for k, v in measures.items())
        and fee_ms <= cap_ms
        and total_ms <= plan["public_combined_cap_ms"]
        and account["status"] == "PASS_PUBLIC"
        and account["original_sha256"] == original_sha
        and signed
        == dict(
            report,
            public_original_sha256=original_sha,
            public_account_sha256=signed["public_account_sha256"],
            fresh_fee_ms=fee_ms,
            fresh_public_total_ms=total_ms,
            original_exit=0,
        ),
        "public original, signed report or integer fee differs",
    )
    return fee_ms


def public_accounts(c, evidence, rel):
    candidate = public_release_charge(
        c,
        evidence,
        "candidate",
        rel["pr_head"],
        0,
        rel["candidate_original_sha256"],
        rel["candidate_independent_sha256"],
    )
    exact = public_release_charge(
        c,
        evidence,
        "exact",
        rel["commit"],
        candidate,
        rel["public_original_sha256"],
        rel["independent_public_sha256"],
    )
    return {"public_candidate_actual": candidate, "public_exact_actual": exact}


def release(c):
    from p17_y_midplane_inputs import verify_ci

    evidence = Path(c["e3"]["evidence_root"])
    rel = pair(evidence, "release.json")
    commit = git("rev-parse", "HEAD").decode().strip()
    n.require(
        rel["status"] == "PASS_EXACT_MERGE_REAL_ENTRY"
        and rel["commit"] == commit
        and rel["contract_sha256"] == FORMAL_CONTRACT_SHA
        and rel["author"] == c["e3"]["independent_caller"]
        and rel["B1_plan_sha256"] == c["acquisition"]["plan_sha256"]
        and rel["input_version_id"] == c["input_version_id"]
        and rel["public_registration_sha256"] == FORMAL_PUBLIC_REGISTRATION_SHA
        and n.digest(n.read(FORMAL_PUBLIC_REGISTRATION)) == FORMAL_PUBLIC_REGISTRATION_SHA
        and git("rev-parse", "HEAD^").decode().strip() == c["e3"]["release_parent"]
        and not git("status", "--porcelain", "--untracked-files=no")
        and not git("ls-files", "--others", "--exclude-standard", "--", "scripts", "src"),
        "exact protected checkout release or source differs",
    )
    pair(evidence, "contract.json", FORMAL_CONTRACT_SHA)
    pair(evidence, "public-registration.json", FORMAL_PUBLIC_REGISTRATION_SHA)
    pr = pair(evidence, "pr-checks.json", rel["pr_checks_sha256"])
    main = pair(evidence, "main-checks.json", rel["main_checks_sha256"])
    verify_ci(pr, main, commit)
    n.require(rel["pr_head"] == pr["pr_head"], "protected PR head differs")
    public_accounts(c, evidence, rel)
    return commit


def controlled_root(role):
    n.require(role in ROLES, "unregistered role")
    return OUTPUT / "roles" / role


def original(role, action, c, commit):
    """Read the actual tool session, including every poll and the caller's arrival time."""
    name = role + "-" + action
    d = OUTPUT / "journal" / name
    header = n.packet(d / "start.json")
    author = c["e3"]["producer_caller" if role == P else "independent_caller"]
    n.require(
        header["contract_sha256"] == FORMAL_CONTRACT_SHA
        and type(header["first_ms"]) is int
        and header["first_ms"] >= 0
        and header["commit"] == commit
        and header["author"] == author
        and header["role"] == role
        and header["action"] == action
        and header["cmd"] == request_cmd(role, action)
        and header["cwd"] == str(ROOT),
        "original role/command/author binding differs",
    )
    end = n.packet(d / "terminal.json")
    count = end["count"]
    n.require(type(count) is int and 1 <= count <= 4096, "original session length invalid")
    chunks, session, last_ms = [], None, header["first_ms"]
    chain = hashlib.sha256(n.canonical(header))
    for index in range(count):
        req = n.packet(d / f"{index:04}-intent.json")
        row = n.packet(d / f"{index:04}-returned.json")
        chain.update(n.canonical(req))
        chain.update(n.canonical(row))
        n.require(
            all(type(v) is int for v in (row["requested_ms"], req["ms"], row["returned_ms"]))
            and row["requested_ms"] >= req["ms"] >= last_ms
            and row["returned_ms"] >= row["requested_ms"]
            and row["tool"] == req["tool"]
            and row["arguments"] == req["arguments"],
            "tool journal order differs",
        )
        args = req["arguments"]
        if index == 0:
            n.require(
                req["tool"] == "exec_command"
                and args["cmd"] == header["cmd"]
                and args["workdir"] == str(ROOT)
                and args["sandbox_permissions"] == "require_escalated",
                "unexpected platform reservation",
            )
        else:
            n.require(
                req["tool"] == "write_stdin"
                and session is not None
                and args["session_id"] == session
                and args["chars"] == "",
                "wrong poll/session",
            )
        result = row["result"]
        last_ms = row["returned_ms"]
        chunks.append(result["output"])
        if index < count - 1:
            n.require(
                result.get("exit_code") is None
                and type(result.get("session_id")) is int
                and (session is None or result["session_id"] == session),
                "broken poll sequence",
            )
            session = result["session_id"]
        else:
            n.require(
                type(result.get("exit_code")) is int
                and result["exit_code"] == 0
                and result.get("session_id") is None,
                "original terminal unsuccessful",
            )
    n.require(
        chain.hexdigest() == end["sha256"] and end["returned_ms"] == last_ms,
        "completed command journal commitment differs",
    )
    stdout = "".join(chunks).encode()
    packet = json.loads(stdout)
    n.require(
        packet["role"] == role
        and packet["action"] == action
        and packet["contract_sha256"] == FORMAL_CONTRACT_SHA
        and packet["commit"] == commit,
        "original caller stdout binding differs",
    )
    return packet, stdout, header["first_ms"], last_ms


def b_cases(role_root):
    import p17_m2_independent_audit as audit

    root = role_root / "public-fixture"
    public = n.packet(root / "public-preflight.json")
    trials = public["cases"]
    n.require(
        public["status"] == "PUBLIC_PREFLIGHT_CONTROLS_OBSERVED"
        and public["old_input_reads"] == 0
        and [r["name"] for r in trials] == ["success", "exit-seven", "timeout"],
        "three fresh public B fixtures required",
    )
    program = str(ROOT / "scripts/p17_m2_scientific_orchestration.py")
    python = str(ROOT / ".venv/bin/python")
    expected = [
        [
            python,
            "-I",
            str(ROOT / "scripts/p17_m2_homotopy.py"),
            "--public-fixture",
            "tiny-prefix",
            "--output",
            str(root / "public-success.json"),
        ],
        [python, "-I", program, "public-fixture", "--case", "exit-seven"],
        [python, "-I", program, "public-fixture", "--case", "timeout"],
    ]
    peaks = []
    for case, code, words in zip(trials, (0, 7, -15), expected, strict=True):
        d = root / case["name"]
        record = n.packet(d / "command.json")
        n.require(
            record == case["record"]
            and record["exit_code"] == code
            and record["cleanup"]["group_gone"] is True
            and case["argv"] == words,
            "public native status/registered command differs",
        )
        helper = {
            r["profile"]: n.read(d / r["profile"]) for r in record["helpers"] if r.get("profile")
        }
        replay = audit.audit_resource_record(
            record,
            profile=n.read(d / "command.time"),
            log=n.read(d / "command.log"),
            helper_profiles=helper,
            expected_role=case["name"],
            expected_argv=words,
            platform="darwin",
            require_success=(code == 0),
        )
        n.require(case["independent_audit"] == replay, "public fixture independent RSS differs")
        n.require(
            0 < replay["empirical_recorded_peak_bytes"] <= n.LIMIT, "B inner role RSS exceeds cap"
        )
        peaks.append(replay)
    return peaks


def observed_payload(c, commit, role):
    root = controlled_root(role)
    original_return, stdout, start, end = original(role, "run", c, commit)
    obs = n.audit_observation(root / "native")
    n.require(
        obs["argv"] == argv(role, "payload")
        and obs["cwd"] == str(ROOT)
        and original_return["native_sha256"] == n.digest(n.canonical(obs))
        and original_return["native_pid"] == obs["pid"]
        and start <= (obs["epoch"] + 0.003) * 1000
        and (obs["epoch_end"] - 0.003) * 1000 <= end,
        "actual native payload/outer command differs",
    )
    log = n.read(root / "native" / "stdout")
    raw = n.read(root / "result.json", 128 * 1024**2)
    written = json.loads(log)
    n.require(
        n.digest(raw) == written["result_sha256"] == original_return["result_sha256"]
        and written["commit"] == commit
        and written["contract_sha256"] == FORMAL_CONTRACT_SHA
        and written["role"] == role,
        "native return bytes differ",
    )
    return obs, raw, start, end, n.digest(stdout)


def verified_b_prefix(c, commit):
    obs, raw, start, native_end, _ = observed_payload(c, commit, B)
    review, stdout, verify_start, end, checker = helper_return(c, commit, B, "verify")
    n.require(
        native_end <= verify_start
        and review["status"] == "PASS_PREFLIGHT_RSS_EXIT_EMPIRICAL"
        and review["result_sha256"] == n.digest(raw)
        and review["input_version"] == c["input_version_id"]
        and review["plan_sha256"] == c["acquisition"]["plan_sha256"]
        and review["native_observer_sha256"] == n.digest(n.canonical(obs))
        and 0 < review["verifier_self_rss"] <= n.LIMIT,
        "independently observed B terminal differs",
    )
    wall_ms = end - start
    peaks = b_cases(controlled_root(B))
    n.require(
        0 <= wall_ms <= 170000 and len(peaks) == 3,
        "B full caller clock or fixture failure",
    )
    return dict(
        status=review["status"],
        scientific_contract_sha256=FORMAL_CONTRACT_SHA,
        source_main=commit,
        input_version=c["input_version_id"],
        b_caller_start_ms=start,
        b_caller_end_ms=end,
        whole_wall_ms=wall_ms,
        known_complete_charge_ms=wall_ms + 10000,
        whole_wall_seconds=wall_ms / 1000,
        known_complete_charge_seconds=(wall_ms + 10000) / 1000,
        FULL_charged_seconds=180,
        raw_sha256=n.digest(stdout),
        actual_final_verifier_exit_observed=True,
        peak_rss_bytes=max(
            obs["peak_rss_bytes"],
            checker["peak_rss_bytes"],
            *(row["empirical_recorded_peak_bytes"] for row in peaks),
        ),
    )


def gate_packet(c, commit, role, prefix=None):
    """The independent CLI replays complete actual verifier returns before emitting a prefix."""
    if role == B:
        checked = prefix if prefix is not None else verified_b_prefix(c, commit)
        return dict(
            status="PASS_PREFLIGHT_RSS_EXIT_EMPIRICAL",
            bound_status="PENDING_NATIVE_GATE_RETURN_AND_CALLER_CLOCK",
            deadline_ms=checked["b_caller_start_ms"] + 170000,
            preceding_terminal_ms=checked["b_caller_end_ms"],
            preceding_original_sha256=checked["raw_sha256"],
            replay_sha256=n.digest(n.canonical(checked)),
            plan_sha256=c["acquisition"]["plan_sha256"],
            input_version=c["input_version_id"],
        )
    n.require(role == A, "only B and terminal C have a caller closure")
    checked = prefix if prefix is not None else verified_c_prefix(c, commit)
    shared = checked["shared"]
    # For a fixed set of closed roles, each further elapsed millisecond belongs to shared.
    paid_ms = sum(checked[k]["end_ms"] - checked[k]["start_ms"] for k in ("producer", "auditor"))
    return dict(
        status="COMPLETE_EXPOSED_C_NUMERICAL_REVIEW",
        bound_status="PENDING_NATIVE_GATE_RETURN_AND_CALLER_CLOCK",
        deadline_ms=shared["start_ms"] + paid_ms + 226000,
        preceding_terminal_ms=checked["terminal_returned_ms"],
        preceding_original_sha256=checked["final_original_sha256"],
        replay_sha256=n.digest(n.canonical(checked)),
        decision_sha256=n.digest(n.canonical(checked["decision"])),
        preceding_shared_native_ms=shared["shared_native_ms"],
        preceding_helper_charge_ms=shared["helper_charge_ms"],
    )


def actual_gate(c, commit, role, prefix):
    row, raw, start, returned, capture = helper_return(c, commit, role, "gate")
    expected = gate_packet(c, commit, role, prefix)
    n.require(
        all(row[k] == v for k, v in expected.items()) and start >= row["preceding_terminal_ms"],
        "original independent gate replay differs",
    )
    settlement = n.packet(OUTPUT / "journal" / (role + "-gate") / "decision.json")
    n.require(
        settlement["role"] == role
        and settlement["action"] == "gate"
        and settlement["author"] == c["e3"]["independent_caller"]
        and settlement["commit"] == commit
        and settlement["contract_sha256"] == FORMAL_CONTRACT_SHA
        and settlement["original"] == row
        and settlement["terminal_ms"] == returned
        and type(settlement["received_ms"]) is int
        and returned <= settlement["received_ms"] <= expected["deadline_ms"]
        and settlement["status"] == "ACCEPT"
        and (
            role == B
            or max(
                row["preceding_shared_native_ms"] + row["helper_native_ms"] + 14000,
                row["preceding_helper_charge_ms"] + 10000,
            )
            <= 240000
        ),
        "independent caller gate did not accept in time",
    )
    return settlement["received_ms"], n.digest(raw), capture


def b_admission(c, commit):
    prior = verified_b_prefix(c, commit)
    end, sha, gate = actual_gate(c, commit, B, prior)
    elapsed_ms = end - prior["b_caller_start_ms"]
    n.require(0 <= elapsed_ms and elapsed_ms + 10000 <= 180000, "B final caller FULL180 exceeded")
    return dict(
        prior,
        b_caller_end_ms=end,
        whole_wall_ms=elapsed_ms,
        known_complete_charge_ms=elapsed_ms + 10000,
        whole_wall_seconds=elapsed_ms / 1000,
        known_complete_charge_seconds=(elapsed_ms + 10000) / 1000,
        raw_sha256=sha,
        verified_predecessor_sha256=prior["raw_sha256"],
        peak_rss_bytes=max(prior["peak_rss_bytes"], gate["peak_rss_bytes"]),
    )


@dataclass(frozen=True)
class CheckedRoleReturn:
    contract_sha256: str
    commit: str
    role: str
    proof: dict
    command_log: bytes


def role_return(c, commit, role, *, ack=False):
    n.require(role in (P, A), "C role required")
    observation, raw, start, end, original_sha = observed_payload(c, commit, role)
    result = json.loads(raw)
    summary = result["result"]
    attempted = summary["attempted_rows"]
    internal = summary["internal_row_charge_seconds"]
    n.require(
        type(attempted) is int
        and attempted == 419
        and math.isfinite(internal)
        and internal >= 0
        and result["reader_pending"]["role"] == role
        and result["reader_pending"]["consumer_pid"] == observation["pid"],
        "incomplete C row or reader return",
    )
    elapsed_ms = max(end - start, native_duration_ms(observation["end"] - observation["start"]))
    charge_ms = max(elapsed_ms + attempted * 1000 + 10000, native_duration_ms(internal))
    n.require(charge_ms <= 1000 * c["roles"][role]["FULL_seconds"], "C role cap exceeded")
    from p17_exposed18_writer import check_inventory

    n.require(
        result["output_inventory"]
        == check_inventory(controlled_root(role), c["output_caps"][role]),
        "independent complete role output inventory differs",
    )
    proof = dict(
        observed_command_pids=[observation["pid"]],
        native_start_monotonic_seconds=observation["start"],
        native_end_monotonic_seconds=observation["end"],
        raw_sha256=original_sha,
        start_ms=start,
        end_ms=end,
        role_wall_ms=elapsed_ms,
        role_wall_seconds=elapsed_ms / 1000,
        internal_charge=internal,
        charge_ms=charge_ms,
        charge_seconds=charge_ms / 1000,
        peak_rss_bytes=observation["peak_rss_bytes"],
        attempted_rows=attempted,
    )
    if ack:
        returned, original_raw, _, _, _ = helper_return(c, commit, role, "ack")
        n.require(
            returned["lease_state"] == "RELEASED"
            and returned["raw_sha256"] == original_sha
            and returned["reader_sha256"] == n.digest(n.canonical(result["reader_pending"])),
            "pending reader original not acknowledged",
        )
        proof["ack_original_sha256"] = n.digest(original_raw)
    return CheckedRoleReturn(FORMAL_CONTRACT_SHA, commit, role, proof, raw)


def helper_return(c, commit, role, action):
    row, raw, start, end = original(role, action, c, commit)
    d = controlled_root(role) / action
    capture = n.audit_observation(d)
    inner = n.packet(d / "stdout")
    n.require(
        capture["argv"] == argv(role, action + "-child")
        and row["helper_native_sha256"] == n.digest(n.canonical(capture))
        and row["helper_native_seconds"] == capture["end"] - capture["start"]
        and type(row["helper_native_ms"]) is int
        and row["helper_native_ms"] == native_duration_ms(capture["end"] - capture["start"])
        and all(row[k] == v for k, v in inner.items())
        and start <= (capture["epoch"] + 0.003) * 1000
        and (capture["epoch_end"] - 0.003) * 1000 <= end,
        "shared helper actual return differs",
    )
    return row, raw, start, end, capture


def shared_account(c, commit, end_ms, *, closing=False, final_gate=False):
    first = n.packet(OUTPUT / "journal" / (P + "-reserve") / "start.json")["first_ms"]
    n.require(
        type(first) is int and type(end_ms) is int and first <= end_ms, "invalid shared clock"
    )
    elapsed_ms = end_ms - first
    paid_wall_ms = 0
    helper_charge_ms = 0
    helper_native_ms = 0
    for role in (P, A):
        d = OUTPUT / "journal" / (role + "-run")
        if (d / "terminal.json").exists():
            _, _, start, finish, _ = observed_payload(c, commit, role)
            paid_wall_ms += finish - start
        for action in ("reserve", "ack"):
            if (OUTPUT / "journal" / (role + "-" + action) / "terminal.json").exists():
                _, _, start, end, capture = helper_return(c, commit, role, action)
                native_ms = native_duration_ms(capture["end"] - capture["start"])
                helper_charge_ms += max(end - start, native_ms) + 1000
                helper_native_ms += native_ms
    nonrole_ms = elapsed_ms - paid_wall_ms
    n.require(nonrole_ms >= -3, "shared clock overlap")
    if closing:
        _, _, _, _, final = helper_return(c, commit, A, "verify")
        helper_native_ms += native_duration_ms(final["end"] - final["start"])
    if final_gate:
        _, _, _, _, last = helper_return(c, commit, A, "gate")
        helper_native_ms += native_duration_ms(last["end"] - last["start"])
    charge_ms = max(helper_charge_ms + 10000, max(nonrole_ms, helper_native_ms) + 14000)
    n.require(charge_ms <= 240000, "C shared control cap exhausted")
    return dict(
        start_ms=first,
        end_ms=end_ms,
        non_role_wall_ms=nonrole_ms,
        shared_native_ms=helper_native_ms,
        helper_charge_ms=helper_charge_ms,
        charge_ms=charge_ms,
        charge_seconds=charge_ms / 1000,
        FULL_charged_seconds=240,
    )


def verified_c_prefix(c, commit):
    audit = role_return(c, commit, A, ack=True)
    prod = role_return(c, commit, P, ack=True)
    row, final_raw, _, end, _ = helper_return(c, commit, A, "verify")
    summary = json.loads(audit.command_log)["result"]
    n.require(
        row["audit_original_sha256"] == audit.proof["raw_sha256"]
        and row["producer_original_sha256"] == prod.proof["raw_sha256"]
        and row["decision_sha256"] == n.digest(n.canonical(summary["decision"])),
        "terminal decision differs from complete independent return",
    )
    return dict(
        B=b_admission(c, commit),
        producer=prod.proof,
        auditor=audit.proof,
        shared=shared_account(c, commit, end, closing=True),
        decision=summary["decision"],
        terminal_returned_ms=end,
        final_original_sha256=n.digest(final_raw),
        commit=commit,
        contract_sha256=FORMAL_CONTRACT_SHA,
    )


def terminal(c, commit):
    prior = verified_c_prefix(c, commit)
    end, sha, _ = actual_gate(c, commit, A, prior)
    return dict(
        prior,
        shared=shared_account(c, commit, end, closing=True, final_gate=True),
        verified_predecessor_sha256=prior["final_original_sha256"],
        terminal_returned_ms=end,
        final_original_sha256=sha,
    )
