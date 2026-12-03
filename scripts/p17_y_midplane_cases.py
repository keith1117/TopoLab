"""One admission, three ordered exposed cases, and no retry after a first stop."""

import argparse
import ast
import contextlib
import hashlib
import json
import math
import os
import platform
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import p17_y_midplane_inputs as custody  # noqa: E402

REPO = SCRIPTS.parent
ROOT = custody.ROOT / "cases"
SCIENCE = SCRIPTS / "p17_y_midplane_science.py"
AUDIT = SCRIPTS / "p17_y_midplane_science_audit.py"
INPUTS = SCRIPTS / "p17_y_midplane_inputs.py"
R5_INDEX_SHA = "dc5c5acdf3373b187dda3894e99d2198f05534e00d99a42edfa9c7ab0632582c"
PYTHON = REPO / ".venv" / "bin" / "python"
WEIGHT = custody.VAULT / "P-17.safetensors"
RSS_LIMIT = 2**32
FEES = {"production": 600.0, "independent": 240.0}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def write(path, value):
    raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False) + "\n").encode()
    custody.private_write(path, raw)
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_read(path):
    return json.loads(path.read_bytes())


def checked_copy(path, expected, limit):
    require(path.resolve(strict=True) == path, "aliased R5 path")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(fd)
        require(
            stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= limit,
            "R5 source is not a bounded single-link file",
        )
        raw = stream.read(before.st_size + 1)
        ident = custody.physical(before)
        require(
            len(raw) == before.st_size
            and hashlib.sha256(raw).hexdigest() == expected
            and ident == custody.physical(os.fstat(fd)) == custody.physical(path.lstat()),
            "R5 original control bytes or identity differ",
        )
        return raw, ident


def r5_pair(name, expected, limit):
    first, i1 = checked_copy(custody.R5 / name, expected, limit)
    twin = custody.R5.with_name(custody.R5.name + "-backup")
    second, i2 = checked_copy(twin / name, expected, limit)
    require(
        first == second and (i1["st_dev"], i1["st_ino"]) != (i2["st_dev"], i2["st_ino"]),
        "R5 copies share their physical file or differ in bytes",
    )
    return first, [i1, i2]


def expose_controls(case_dir, ordinal):
    case_id, ref_ordinal, ref_sha = custody.case_row(ordinal)
    raw, _ = r5_pair("formal-BC-terminal-index.json", R5_INDEX_SHA, 8 * 1024**2)
    index = json.loads(raw)
    protocol = REPO / "docs/planning/p17_m2_scientific_execution_protocol.json"
    require(digest(protocol) == custody.R5_CONTRACT_SHA, "R5 control table drift")
    query_table = json_read(protocol)["call_plan"]["queries"]
    methods = {"ordinary": "plain-P/17", "keep": "P-keep/17", "h": "H/17", "uniform": "uniform"}
    controls = {"case_id": case_id, "paths": {}, "sha256": {}}
    source_facts = {}
    relative = {
        "reference": f"roles/scientific-auditor/rows/audited/reference-{ref_ordinal:03}.json"
    }
    for name, method in methods.items():
        rows = [i for i in query_table if i["case_id"] == case_id and i["method"] == method]
        require(len(rows) == 1, "ambiguous R5 control")
        number = rows[0]["ordinal"]
        relative[name] = (
            "roles/scientific-producer/rows/queries/"
            f"{number:03}-{case_id}-{method.replace('/', '-')}.json"
        )
    for key, path in relative.items():
        row = index[path]
        require(0 < row["bytes"] <= 32 * 1024**2, "R5 control over cap")
        require(key != "reference" or row["sha256"] == ref_sha, "R5 matched reference differs")
        stored_path = custody.R5_RUN / path
        data, physical = r5_pair(stored_path, row["sha256"], row["bytes"])
        require(len(data) == row["bytes"], "R5 indexed length differs")
        source_facts[key] = {"identities": physical, **row}
        controls["paths"][key] = str(custody.R5 / stored_path)
        controls["sha256"][key] = row["sha256"]
    write(case_dir / "r5-physical.json", source_facts)
    write(case_dir / "controls.json", controls)
    return [Path(p) for p in controls["paths"].values()]


def code_closure(entry, helpers):
    """Allow only Python implementation files reachable through frozen local imports."""
    src = REPO / "src" / "topolab"
    found = {entry, src / "__init__.py", *helpers}
    pending = list(found)
    while pending:
        path = pending.pop()
        for node in ast.walk(ast.parse(path.read_bytes())):
            names = []
            if isinstance(node, ast.ImportFrom):
                if node.module == "topolab" or (node.level == 1 and not node.module):
                    names = [f"topolab.{a.name}" for a in node.names]
                elif node.module:
                    names = [f"topolab.{node.module}" if node.level == 1 else node.module]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            for name in names:
                if not name.startswith("topolab."):
                    continue
                target = REPO / "src" / (name.replace(".", "/") + ".py")
                if target.is_file() and target not in found:
                    found.add(target)
                    pending.append(target)
    return sorted(found)


def sandbox_policy(entry, inputs, outputs):
    science = entry == SCIENCE
    helpers = (
        [
            SCRIPTS / "p17_m2_homotopy.py",
            SCRIPTS / "p17_m2_scientific_control.py",
            SCRIPTS / "p17_m2_input_export.py",
        ]
        if science
        else [SCRIPTS / "p17_m2_scientific_independent.py"]
    )
    code = code_closure(entry, helpers)
    if entry == AUDIT:
        # The frozen R5 auditor imports these three software files at module load.
        # None of their source-acquisition data views belongs to this role.
        code.extend(
            SCRIPTS / name
            for name in (
                "p17_m2_source_acquisition_independent.py",
                "p17_m2_content_verified_independent.py",
                "p17_m2_input_export_independent.py",
            )
        )
    src = REPO / "src"
    literal = [*inputs, *code, SCRIPTS, src, src / "topolab", REPO / ".venv" / "pyvenv.cfg"]
    if science:
        literal.append(REPO / "docs/planning/p17_m2_input_export_preparation_proposal.json")

    def path_rules(kind, paths):
        return "\n".join(f"({kind} {json.dumps(str(path))})" for path in paths)

    runtime = [
        "/Library/Frameworks/Python.framework/Versions/3.12",
        REPO / ".venv",
        "/System",
        "/usr/lib",
        "/usr/share",
        "/Library/Apple",
        "/private/var/db/dyld",
        "/private/var/db/timezone",
        "/dev",
    ]
    return (
        '(version 1)\n(deny default)\n(import "dyld-support.sb")\n'
        "(allow mach-bootstrap syscall*)\n(allow signal (target self))\n"
        "(allow sysctl-read)\n(allow process-exec)\n(allow file-read-metadata)\n"
        "(allow mach-lookup)\n(allow ipc-posix-shm-read* ipc-posix-shm-write*)\n"
        "(allow file-read* file-map-executable\n" + path_rules("subpath", runtime) + ")\n"
        "(allow file-read*\n" + path_rules("literal", literal) + ")\n"
        "(allow file-read* file-write*\n" + path_rules("subpath", outputs) + ")\n"
    )


class Accounts:
    def __init__(self):
        self.charges = dict.fromkeys(FEES, 0.0)
        self.events = []

    @contextlib.contextmanager
    def activity(self, account, label, *, row=False):
        before = time.monotonic()
        fee = 0
        cap = FEES[account]

        def charge_dispatch():
            nonlocal fee
            unit = 10 + int(row)
            remaining = cap - self.charges[account] - (time.monotonic() - before)
            require(remaining > unit + 1, f"{account} cannot admit another native command")
            self.charges[account] += unit
            fee += unit
            return before + cap - self.charges[account]

        try:
            require(cap - self.charges[account] > 1, f"{account} budget exhausted")
            yield charge_dispatch
        finally:
            elapsed = time.monotonic() - before
            self.charges[account] += elapsed
            self.events.append(
                dict(
                    account=account,
                    label=label,
                    wall=elapsed,
                    additional_fee=fee,
                    total=self.charges[account],
                )
            )
            require(self.charges[account] <= cap, f"{account} cap exceeded")


def invoke(directory, argv, deadline, *, entry=None, reads=(), writable=(), allowed=(0,)):
    directory.mkdir(mode=0o700)
    tmp = directory / "tmp"
    tmp.mkdir(mode=0o700)
    env = {
        "PATH": "/usr/bin:/bin",
        "TMPDIR": str(tmp),
        "HOME": str(tmp),
        **dict.fromkeys(
            (
                "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS",
                "OMP_NUM_THREADS",
                "OPENBLAS_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS",
            ),
            "1",
        ),
    }
    cmd = [str(PYTHON), "-I", "-B", *map(str, argv)]
    if entry:
        profile = directory / "role.sb"
        custody.private_write(profile, sandbox_policy(entry, reads, [*writable, tmp]).encode())
        cmd = ["/usr/bin/sandbox-exec", "-f", str(profile), *cmd]
    cwd = tmp if entry else REPO
    launch = {
        "argv": cmd,
        "cwd": str(cwd),
        "role_policy_sha256": digest(profile) if entry else None,
    }
    deadline = deadline()
    start = time.monotonic()
    write(directory / "dispatch.json", {**launch, "unix": time.time(), "start": start})
    output, error = directory / "stdout.json", directory / "stderr.txt"
    group_peak, interruption = 0, None
    with output.open("xb") as stdout, error.open("xb") as stderr:
        p = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            start_new_session=True,
        )
        while True:
            pid, status, usage = os.wait4(p.pid, os.WNOHANG)
            if pid:
                p.returncode = os.waitstatus_to_exitcode(status)
                break
            try:
                snap = subprocess.check_output(
                    ["/bin/ps", "-axo", "pgid=,rss="],
                    text=True,
                    timeout=1.0,
                )
                rss = sum(
                    int(a[1]) * 1024
                    for line in snap.splitlines()
                    if len(a := line.split()) == 2 and int(a[0]) == p.pid
                )
                group_peak = max(group_peak, rss)
                if group_peak > RSS_LIMIT:
                    interruption = "group RSS exceeded"
                if time.monotonic() >= deadline - 1.0:
                    interruption = "budget deadline"
            except Exception as exc:
                interruption = repr(exc)
            if interruption:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            time.sleep(0.075)
        for stream in (stdout, stderr):
            stream.flush()
            os.fsync(stream.fileno())
    peak = max(group_peak, usage.ru_maxrss)
    receipt = dict(
        **launch,
        pid=p.pid,
        exit=p.returncode,
        wait_status=status,
        start=start,
        end=time.monotonic(),
        interruption=interruption,
        peak_rss_bytes=peak,
        native_wait4_rss_bytes=usage.ru_maxrss,
        user_seconds=usage.ru_utime,
        system_seconds=usage.ru_stime,
        stdout_sha256=digest(output),
        stderr_sha256=digest(error),
    )
    write(directory / "exit.json", receipt)
    require(
        p.returncode in allowed and interruption is None and 0 < peak <= RSS_LIMIT,
        f"{directory.name} incomplete native return, see {directory / 'exit.json'}",
    )
    return p.returncode, json_read(output)


def check_producer(row, emitted, code, role):
    require(
        row.is_file() and emitted["row_sha256"] == digest(row) and emitted["role"] == role,
        "producer original final return differs",
    )
    if code or emitted["outcome"] != "TERMINAL_FOR_INDEPENDENT_REVIEW":
        require(
            role == "candidate" and code == 1 and emitted["outcome"] == "FALLBACK_TRIGGERED",
            "producer failed without a completed fallback-trigger witness",
        )


def audit_args(problem, ref, control, science_commit):
    return [
        AUDIT,
        "--problem",
        problem,
        "--reference",
        ref,
        "--controls",
        control,
        "--contract-sha256",
        custody.CONTRACT_SHA,
        "--science-commit",
        science_commit,
    ]


def reference_review(directory, problem, ref, control, science_commit, deadline, *, allowed=(0,)):
    # Only the matched reference is required by this invocation of the auditor.
    matched_ref = Path(json_read(control)["paths"]["reference"])
    return invoke(
        directory,
        [*audit_args(problem, ref, control, science_commit), "--reference-only"],
        deadline,
        entry=AUDIT,
        reads=[problem, ref, control, matched_ref],
        allowed=allowed,
    )


def check_classification(ratio, fallback, status, band):
    require(
        type(ratio) in (float, int)
        and math.isfinite(ratio)
        and ratio > 0
        and type(fallback) is bool,
        "invalid first-attempt conclusion",
    )
    if fallback:
        expected = ("REJECT_FALLBACK_TRIGGERED", "FALLBACK")
    elif ratio <= 1.001:
        expected = ("PASS_INDEPENDENT_CASE", "ORIGINAL_TARGET")
    elif ratio <= 1.0025:
        expected = ("PASS_INDEPENDENT_CASE", "ENGINEERING_BAND")
    else:
        expected = ("REJECT_FIRST_ATTEMPT_QUALITY", "ABOVE_LIMIT")
    require((status, band) == expected, "unrounded first-attempt classification differs")


def run_case(ordinal, accounts, science_commit):
    case_id, _, _ = custody.case_row(ordinal)
    directory = ROOT / f"case-{ordinal}"
    directory.mkdir(mode=0o700)
    problem = directory / "problem.json"
    ref_home, cand_home = directory / "reference", directory / "candidate"
    ref, cand = ref_home / "row.json", cand_home / "row.json"
    ref_home.mkdir(mode=0o700)
    cand_home.mkdir(mode=0o700)
    with accounts.activity("production", f"{ordinal}-reference", row=True) as deadline:
        write(problem, custody.case_problem(ordinal))
        rc, emitted = invoke(
            directory / "produce-reference",
            [
                SCIENCE,
                "reference",
                "--problem",
                problem,
                "--output",
                ref,
            ],
            deadline,
            entry=SCIENCE,
            reads=[problem],
            writable=[ref_home],
        )
        check_producer(ref, emitted, rc, "reference")
    control = directory / "controls.json"
    ref_review_dir = directory / "review-reference"
    ref_receipt = ref_review_dir / "stdout.json"
    with accounts.activity("independent", f"{ordinal}-reference", row=True) as deadline:
        r5_files = expose_controls(directory, ordinal)
        _, bound = reference_review(ref_review_dir, problem, ref, control, science_commit, deadline)
        require(
            bound["status"] == "PASS_INDEPENDENT_REFERENCE"
            and bound["science_commit"] == science_commit
            and bound["contract_sha256"] == custody.CONTRACT_SHA
            and bound["case_id"] == case_id
            and bound["reference_sha256"] == digest(ref)
            and bound["controls_sha256"] == digest(control)
            and bound["problem_sha256"] == digest(problem),
            "independent reference gate",
        )
    with accounts.activity("production", f"{ordinal}-candidate", row=True) as deadline:
        rc, emitted = invoke(
            directory / "produce-candidate",
            [
                SCIENCE,
                "candidate",
                "--problem",
                problem,
                "--weights",
                WEIGHT,
                "--output",
                cand,
            ],
            deadline,
            entry=SCIENCE,
            reads=[problem, WEIGHT],
            writable=[cand_home],
            allowed=(0, 1),
        )
        check_producer(cand, emitted, rc, "candidate")
    sidecar = cand.with_suffix(cand.suffix + ".density.f64le")
    cand_fields = [cand, *([sidecar] if sidecar.is_file() else [])]
    final = directory / "review-candidate"
    with accounts.activity("independent", f"{ordinal}-candidate", row=True) as deadline:
        code, reply = invoke(
            final,
            [
                *audit_args(problem, ref, control, science_commit),
                "--candidate",
                cand,
                "--reference-receipt",
                ref_receipt,
            ],
            deadline,
            entry=AUDIT,
            reads=[problem, control, *r5_files, ref, ref_receipt, *cand_fields],
            allowed=(0, 2),
        )
        require(
            reply["case_id"] == case_id
            and reply["science_commit"] == science_commit
            and reply["contract_sha256"] == custody.CONTRACT_SHA
            and reply["problem_sha256"] == digest(problem)
            and reply["candidate_sha256"] == digest(cand)
            and reply["controls_sha256"] == digest(control)
            and reply["reference_sha256"] == digest(ref)
            and reply["reference_receipt_sha256"] == digest(ref_receipt),
            "independent case binding differs",
        )
        ratio, fallback = reply["ratio"], reply["fallback_triggered"]
        status, band = reply["status"], reply["quality_band"]
        check_classification(ratio, fallback, status, band)
        require(
            ratio == reply["candidate_checked"]["compliance"] / bound["terminal"]["compliance"]
            and code == (0 if status == "PASS_INDEPENDENT_CASE" else 2),
            "mismatched original exit or independently evaluated compliance ratio",
        )
        result = dict(
            case_id=case_id,
            ordinal=ordinal,
            status=status,
            ratio=ratio,
            fallback=fallback,
            quality_band=band,
            evidence_source="A5_CURRENT_RUN",
            independent_stdout_sha256=digest(final / "stdout.json"),
            independent_exit_sha256=digest(final / "exit.json"),
        )
        write(directory / "decision.json", result)
        return result


def book_history_review(accounts, release_sha):
    release = custody.control_pair(custody.ROOT, "release.json", release_sha)
    fee_sha = release["history_fee_sha256"]
    fee = custody.control_pair(
        custody.ROOT, "independent-budget/history-review.return.json", fee_sha
    )
    wall, charge = fee["wall_seconds"], fee["charged_seconds"]
    require(
        fee["contract_sha256"] == custody.CONTRACT_SHA
        and fee["raw_exit"] in (0, 2)
        and type(wall) in (float, int)
        and math.isfinite(wall)
        and wall >= 0
        and math.isclose(charge, wall + 11, rel_tol=0, abs_tol=1e-9)
        and charge <= FEES["independent"]
        and not accounts.events
        and accounts.charges["independent"] == 0,
        "pre-controller historical review charge or account differs",
    )
    accounts.charges["independent"] = charge
    accounts.events.append(
        dict(
            account="independent",
            label="pre-controller-history-review",
            prior_to_controller=True,
            wall=wall,
            additional_fee=11,
            total=charge,
            return_sha256=fee_sha,
        )
    )


def admit_history(release_sha, head, result):
    prior = custody.first_case_history(release_sha, head)
    if prior is None:
        return
    require(
        prior["ordinal"] == 1
        and prior["case_id"] == custody.case_row(1)[0]
        and prior["evidence_source"] == "A4_HISTORICAL_REVIEW",
        "historical decision is not the registered first exposed case",
    )
    check_classification(prior["ratio"], prior["fallback"], prior["status"], prior["quality_band"])
    directory = ROOT / "case-1"
    directory.mkdir(mode=0o700)
    write(directory / "decision.json", prior)
    result["cases"].append(prior)
    result["status"] = (
        prior["status"] if prior["status"] != "PASS_INDEPENDENT_CASE" else "INDETERMINATE"
    )


def prior_case_passed(ordinal, release_sha, head, expected):
    folder = ROOT / f"case-{ordinal}"
    previous = json_read(folder / "decision.json")
    require(
        previous == expected
        and previous["ordinal"] == ordinal
        and previous["status"] == "PASS_INDEPENDENT_CASE",
        "previous case has no bound independent pass",
    )
    if previous["evidence_source"] == "A4_HISTORICAL_REVIEW":
        require(
            ordinal == 1 and previous == custody.first_case_history(release_sha, head),
            "historical pass differs from independent admission",
        )
    else:
        require(
            previous["evidence_source"] == "A5_CURRENT_RUN"
            and previous["independent_stdout_sha256"]
            == digest(folder / "review-candidate/stdout.json")
            and previous["independent_exit_sha256"]
            == digest(folder / "review-candidate/exit.json"),
            "missing original independent case pass",
        )


def run(release_sha, entry_sha):
    ROOT.mkdir(mode=0o700)
    accounts = Accounts()
    began = time.monotonic()
    result = dict(
        status="INDETERMINATE",
        contract_sha256=custody.CONTRACT_SHA,
        release_sha256=release_sha,
        entry_sha256=entry_sha,
        started_unix=time.time(),
        cases=[],
        weight_lease="NONE",
    )
    try:
        book_history_review(accounts, release_sha)
        require(
            platform.system() == "Darwin"
            and platform.machine() == "arm64"
            and subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"], text=True
            ).strip()
            == "Apple M2",
            "required native M2",
        )
        with accounts.activity("production", "input-and-publication-gate") as deadline:
            result["commit"] = custody.verify_release(release_sha, entry_sha)
            admit_history(release_sha, result["commit"], result)
            if not result["status"].startswith("REJECT_"):
                flags = ["--release-sha256", release_sha, "--entry-sha256", entry_sha]
                rc, staged = invoke(ROOT / "weight-custody", [INPUTS, "stage", *flags], deadline)
                require(
                    rc == 0
                    and staged["state"] == "STAGED_AWAITING_RECEIVER"
                    and staged["source_members_read"] == 1
                    and staged["member_sha256"] == custody.P17_SHA,
                    "weight transfer incomplete",
                )
                _, ack = invoke(
                    ROOT / "weight-receiver",
                    [INPUTS, "ack", *flags, "--lease-sha256", staged["lease_sha256"]],
                    deadline,
                )
                require(
                    ack["state"] == "RELEASED"
                    and ack["lease_sha256"] == staged["lease_sha256"]
                    and ack["recipient_verified_sha256"] == custody.P17_SHA,
                    "weight lease unacknowledged",
                )
                result["weight_lease"] = "RELEASED"
                custody.verify_release(release_sha, entry_sha)
        for ordinal in range(len(result["cases"]) + 1, 4):
            if result["status"].startswith("REJECT_"):
                break
            if ordinal > 1:
                prior_case_passed(ordinal - 1, release_sha, result["commit"], result["cases"][-1])
            decision = run_case(ordinal, accounts, result["commit"])
            result["cases"].append(decision)
            if decision["status"] != "PASS_INDEPENDENT_CASE":
                result["status"] = decision["status"]
                break
        else:
            result["status"] = "THREE_EXPOSED_QUALITY_HYPOTHESIS_RETAINED"
    except Exception:
        result["status"] = "INDETERMINATE"
        result["error"] = traceback.format_exc()
    if (custody.ROOT / "weight-read-lease.json").exists() and not (
        custody.ROOT / "weight-read-release.json"
    ).exists():
        result["weight_lease"] = "HELD"
    decisions = result["cases"]
    max_ratio = max((decision["ratio"] for decision in decisions), default=None)
    result.update(
        quality_summary={
            "original_target_count": sum(d["quality_band"] == "ORIGINAL_TARGET" for d in decisions),
            "engineering_band_count": sum(
                d["quality_band"] == "ENGINEERING_BAND" for d in decisions
            ),
            "worst_ratio": max_ratio,
            "worst_relative_increase": None if max_ratio is None else max_ratio - 1.0,
        },
        charge_seconds=accounts.charges,
        intervals=accounts.events,
        elapsed=time.monotonic() - began,
        controller_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    if result["controller_rss_bytes"] > RSS_LIMIT:
        result.update(status="INDETERMINATE", controller_resource_failure=True)
    write(ROOT / "terminal.json", result)
    print(json.dumps(result, allow_nan=False, sort_keys=True), flush=True)
    return {
        "THREE_EXPOSED_QUALITY_HYPOTHESIS_RETAINED": 0,
        "REJECT_FALLBACK_TRIGGERED": 2,
        "REJECT_FIRST_ATTEMPT_QUALITY": 2,
    }.get(result["status"], 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-sha256", required=True)
    parser.add_argument("--entry-sha256", required=True)
    args = parser.parse_args()
    sys.exit(run(args.release_sha256, args.entry_sha256))
